"""Model-free ETHOS wake decisions and restart-safe submission bookkeeping.

The caller owns native observation, authentication, transport and the final
control/queue/approval recheck. A single monitor process owns its runtime file.
No outside item contents or approval commands are stored here.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import time

from .file_scope import item_number, safe_path
from .state import intake_enabled, replace_state_file, run_window_ended


class Monitor:
    def __init__(self, runtime: Path):
        self.runtime = Path(runtime)
        self.runtime.mkdir(parents=True, exist_ok=True)
        self.path = self.runtime / "monitor.json"
        if self.path.exists():
            self.state = json.loads(self.path.read_text(encoding="utf-8"))
            if self.state.get("version") != 1:
                raise ValueError("Unsupported monitor ledger")
        else:
            self.state = {"version": 1, "actions": {}, "started_turns": {}}

    def _save(self):
        fd, name = tempfile.mkstemp(prefix=".monitor-", suffix=".tmp", dir=self.runtime)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
                json.dump(self.state, out, sort_keys=True, separators=(",", ":"))
                out.write("\n")
                out.flush()
                os.fsync(out.fileno())
            replace_state_file(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def _action(self, kind, role, key, generation, **extra):
        return {"kind": kind, "role": role, "key": key,
                "generation": generation, **extra}

    def _available(self, action):
        entry = self.state["actions"].get(action["key"])
        if not entry:
            return True
        return (entry["outcome"] == "refused"
                and (entry["kind"] != "wake" or entry["attempts"] < 10))

    def _pending(self, role):
        return any(e["role"] == role and e["kind"] in ("wake", "queue")
                   and e["outcome"] in ("intent", "accepted", "unknown")
                   for e in self.state["actions"].values())

    @staticmethod
    def _checkpoint(snapshot):
        # Both a new owner run and a durable task update advance the revision.
        run = snapshot["run"]
        worker = snapshot["roles"]["worker"]
        return {"thread_id": worker["thread_id"], "owner_run": run.get("owner_run_generation"),
                "revision": run["generation"]}

    def _recovery_turn(self, snapshot, status="completed"):
        worker = (snapshot.get("roles") or {}).get("worker") or {}
        turn = worker.get("last_turn") or {}
        if (not snapshot.get("objective") or not self._eligible(worker)
                or turn.get("status") != status or not turn.get("id")
                or (snapshot.get("run") or {}).get("generation") is None):
            return None
        checkpoint = self._checkpoint(snapshot)
        return next((entry for entry in self.state["actions"].values()
                     if entry["role"] == "worker" and entry["kind"] == "wake"
                     and entry.get("recovery") == checkpoint and entry.get("turn_id") == turn["id"]
                     and entry["outcome"] in ("started", "quiet")), None)

    def settle_recovery(self, snapshot, receipts):
        """Close a clean no-progress recovery only with exact native readback."""
        failed = (snapshot["roles"]["worker"].get("last_turn") or {}).get("status") == "failed"
        entry = self._recovery_turn(snapshot, "failed" if failed else "completed")
        if not entry:
            return
        worker = snapshot["roles"]["worker"]
        submission = entry["submission_id"]
        inputs = worker.get("last_turn_inputs")
        if entry["outcome"] == "quiet":
            if inputs and inputs != (submission,):
                # Positive late readback of a different input takes precedence.
                entry["outcome"] = "continued"
                self._save()
            return
        if snapshot.get("unadmitted_order"):
            return
        receipt = receipts.get(entry.get("receipt_key"), {})
        if (worker["queue_id"] is not None or not submission
                or receipt.get("role") != "worker" or receipt.get("sender") != "monitor"
                or receipt.get("method") != "turn/start" or receipt.get("state") != "consumed"
                or receipt.get("turn_id") != entry["turn_id"] or receipt.get("submission_id") != submission
                or inputs != (submission,)):
            return
        if failed:
            if "failed_at" in entry:
                return
            entry["failed_at"] = snapshot["now"]
        else:
            entry["outcome"] = "quiet"
        self._save()

    @staticmethod
    def order_key(order, run, *, wait_evidence=False):
        epoch = run.get("owner_run_generation")
        suffix = f":{epoch}" if epoch is not None else ""
        route = "wait-evidence" if wait_evidence else "order"
        return f"wake:worker:{route}:{order}{suffix}"

    def _reply_receipt_absent(self, order):
        try:
            path = safe_path(self.runtime, ("records", "inbox-replies", f"{item_number(order)}.json"))
            path.lstat()
        except FileNotFoundError:
            return True
        except (OSError, ValueError):
            return False
        return False

    def _order_offer(self, order, run, now, *, wait_evidence=False, worker_turn=None):
        base = key = self.order_key(order, run, wait_evidence=wait_evidence)
        actions = self.state["actions"]
        attempt = 0
        while key in actions:
            entry = actions[key]
            if entry.get("order_result") == "unclaimed-read-only-once":
                same_owner = run.get("owner_run_generation")
                if (not wait_evidence and attempt == 0 and type(same_owner) is int
                        and run.get("owner_stop") is False and run.get("on") is True
                        and not run_window_ended(run) and not run.get("wait_for")
                        and worker_turn == entry.get("turn_id")
                        and self._reply_receipt_absent(order)
                        and entry.get("order_owner_epoch") == same_owner
                        and entry.get("order_revision") == run.get("generation")
                        and now >= entry["retry_at"]):
                    key = f"{base}:unclaimed-reoffer:{entry['turn_id']}"
                    attempt += 1
                    continue
                return key, entry, attempt
            if ":unclaimed-reoffer:" in key:
                return key, entry, attempt   # exactly one fresh offer, regardless of result
            if entry.get("order_result") != "failed" or now < entry["retry_at"]:
                return key, entry, attempt
            key = f"{base}:retry:{entry['turn_id']}"
            attempt += 1
        return key, {}, attempt

    def order_offer_outcome(self, order, run, now, *, wait_evidence=False, worker_turn=None):
        key, entry, _ = self._order_offer(order, run, now, wait_evidence=wait_evidence, worker_turn=worker_turn)
        # The caller's final safety recheck happens after persisting intent.
        # An intent must still match this job until native submission settles.
        if entry and ":unclaimed-reoffer:" in key and entry.get("outcome") != "intent":
            return "exhausted"
        if entry.get("order_result") == "failed":
            return "backoff"
        if entry.get("outcome") == "refused" and entry["attempts"] >= 10:
            return "exhausted"
        return entry.get("outcome")

    def _awaiting_read_only_reoffer(self, run, now, turn, tracked):
        if not turn:
            return False
        for entry in self.state["actions"].values():
            order = entry.get("order")
            if (order and order not in tracked and entry.get("order_result") == "unclaimed-read-only-once"
                    and entry.get("turn_id") == turn and now < entry["retry_at"]):
                key, previous, _ = self._order_offer(order, run, entry["retry_at"], worker_turn=turn)
                if not previous and ":unclaimed-reoffer:" in key:
                    return True
        return False

    def _native_read_only_offer(self, entry, native):
        """Require the original consumed fresh Worker submission, not a steer or queue."""
        receipt = native.receipts.get(entry.get("receipt_key"), {})
        verify = getattr(native, "completed_read_only_turn", None)
        return (entry.get("kind") == "wake" and entry.get("role") == "worker"
                and receipt.get("method") == "turn/start"
                and receipt.get("identity_source") == "native-client-submit"
                and receipt.get("queue_id") is None
                and self._wake_result(entry, native) == "completed"
                and callable(verify) and verify("worker", entry["turn_id"], entry["submission_id"]))

    def confirm_reoffer(self, action, native):
        """Re-read exact native evidence after persisting intent, before delivery."""
        key = action["key"]
        if ":unclaimed-reoffer:" not in key:
            return True
        found = self.state["actions"]
        order, epoch = action.get("order"), action.get("order_owner_epoch")
        prior_turn, revision = action.get("covered_turn"), action.get("generation")
        if (not order or type(epoch) is not int or not prior_turn
                or action.get("kind") != "wake" or action.get("role") != "worker"
                or action.get("order_attempt") != 1):
            return False
        first = self.order_key(order, {"owner_run_generation": epoch})
        if key != f"{first}:unclaimed-reoffer:{prior_turn}":
            return False
        original, intent = found.get(first, {}), found.get(key, {})
        if (original.get("outcome") != "started" or original.get("order") != order
                or original.get("order_result") != "unclaimed-read-only-once"
                or original.get("order_attempt") != 0 or original.get("order_owner_epoch") != epoch
                or original.get("order_revision") != revision or original.get("turn_id") != prior_turn
                or intent.get("outcome") != "intent" or intent.get("order") != order
                or intent.get("covered_turn") != prior_turn or intent.get("order_owner_epoch") != epoch
                or intent.get("order_attempt") != 1 or intent.get("order_revision") != revision):
            return False
        return self._native_read_only_offer(original, native) and self._reply_receipt_absent(order)

    def intake_key(self, item, run):
        base = f"wake:intake:inbox:{item}"
        epoch = run.get("owner_run_generation")
        legacy = self.state["actions"].get(base)
        # Keep an existing unversioned attempt until its exact native result is known.
        if epoch is None or legacy and legacy.get("intake_epoch", epoch) == epoch:
            return base
        return f"{base}:{epoch}"

    def intake_hold(self, item, run):
        entry = self.state["actions"].get(self.intake_key(item, run), {})
        if entry.get("intake_result") == "unfinished":
            return "Turn ended without a complete Intake decision. An explicit owner start retries it."
        if entry.get("outcome") == "denied":
            return "Native Intake delivery was denied."
        if entry.get("outcome") == "refused" and entry["attempts"] >= 10:
            return "Native Intake delivery exhausted its retry limit."
        return None

    @staticmethod
    def _wake_result(entry, native):
        role, turn_id, submission = entry["role"], entry.get("turn_id"), entry.get("submission_id")
        result = native.turn_status(role, turn_id)
        if not submission or result not in ("completed", "failed"):
            return None
        receipt = native.receipts.get(entry.get("receipt_key"), {})
        if (receipt.get("state") == "consumed" and receipt.get("sender") == "monitor"
                and receipt.get("role") == role and receipt.get("turn_id") == turn_id
                and receipt.get("submission_id") == submission):
            return result
        return None

    def settle_intake(self, run, native, has_decision):
        """Set aside only a correlated terminal attempt whose item is undecided."""
        changed = False
        prefix = "wake:intake:inbox:"
        for key, entry in self.state["actions"].items():
            if not key.startswith(prefix) or entry.get("intake_result"):
                continue
            if entry.get("outcome") != "started" or not self._wake_result(entry, native):
                continue
            item = key[len(prefix):].split(":", 1)[0]
            entry["intake_result"] = "decided" if has_decision(item) else "unfinished"
            entry.setdefault("intake_epoch", run.get("owner_run_generation"))
            changed = True
        if changed:
            self._save()
        return changed

    def settle_order_offers(self, tracked, native):
        """Correlate native completion; no unclaimed wake is replayed without read-only proof."""
        changed = False
        for entry in self.state["actions"].values():
            order = entry.get("order")
            if not order or entry["outcome"] != "started" or entry.get("order_result"):
                continue
            result = self._wake_result(entry, native)
            if not result:
                continue
            entry["order_result"] = ("admitted" if order in tracked else
                                     "evidence_failed" if result == "failed" and entry.get("wait_evidence") else
                                     "failed" if result == "failed" else "unclaimed")
            if (entry["order_result"] == "unclaimed" and not entry.get("wait_evidence")
                    and entry.get("order_attempt") == 0 and type(entry.get("order_owner_epoch")) is int
                    and not any(other is not entry and other.get("order") == order
                                for other in self.state["actions"].values())
                    and self._native_read_only_offer(entry, native)):
                entry["order_result"] = "unclaimed-read-only-once"
                entry["retry_at"] = time.time() + 8
            if entry["order_result"] == "failed":
                entry["retry_at"] = time.time() + min(300, 15 * 2 ** min(entry["order_attempt"], 5))
            changed = True
        if changed:
            self._save()
        return changed

    @staticmethod
    def _eligible(role):
        return (isinstance(role, dict) and bool(role.get("thread_id"))
                and role.get("status") == "idle"
                and role.get("approval_open") is False
                and not role.get("hold")
                and "queue_id" in role)

    def _notice(self, roles, generation, subject, notice, observation, targets=("director", "continuity")):
        for target in targets:
            if target == subject:
                continue
            peer = roles.get(target, {})
            if (not peer.get("thread_id") or peer.get("status") not in ("idle", "active")
                    or peer.get("approval_open") is not False
                    or peer.get("hold")
                    or "queue_id" not in peer or peer.get("queue_id") is not None):
                continue
            if any(e["kind"] == "notify" and e["role"] == target
                   and e["outcome"] in ("intent", "accepted", "unknown")
                   for e in self.state["actions"].values()):
                continue
            key = f"notice:{notice}:{subject}:{observation}:{target}"
            action = self._action("notify", target, key, generation,
                                  notice=notice, subject=subject)
            if self._available(action):
                return action
        return None

    def decide(self, snapshot: dict) -> dict | None:
        """Return one proposed action; never perform native effects.

        `failure_id` is optional and must signify a confirmed companion failure.
        Counts supplied by the observer must count distinct completed tool items.
        Missing or unknown controls, approvals and thread states fail closed.
        """
        run = snapshot.get("run") or {}
        if (run.get("owner_stop") is not False or run_window_ended(run)
                or (run.get("on") is not True and not intake_enabled(run))):
            return None
        generation = run.get("generation")
        if generation is None:
            return None
        roles = snapshot.get("roles") or {}
        now = snapshot.get("now")
        wait = run.get("wait_for")
        recovery = self._recovery_turn(snapshot)
        failed = self._recovery_turn(snapshot, "failed")
        quiet = not snapshot.get("unadmitted_order") and recovery and recovery["outcome"] == "quiet"
        timed_rolling_idle = snapshot.get("timed_rolling_idle") and not snapshot.get("unadmitted_order")

        for name in ("worker", "intake"):
            role = roles.get(name) or {}
            wait_evidence = name == "worker" and bool(snapshot.get("objective_wait_for"))
            rolling_order = (name == "worker" and snapshot.get("rolling_order_ready")
                             and snapshot.get("unadmitted_order"))
            rolling_queue = name == "worker" and snapshot.get("rolling_order_ready") and role.get("queue_id")
            if not (intake_enabled(run) if name == "intake" else
                    run.get("on") or rolling_order or rolling_queue or
                    (wait_evidence and snapshot.get("unadmitted_order"))):
                continue
            # Pending native work always precedes fresh monitor submissions.
            if not self._eligible(role) or self._pending(name):
                continue
            last = role.get("last_turn") or {}
            if last and last.get("status") not in ("completed", "failed") and not role.get("owner_interrupted"):
                continue
            queued = role.get("queue_id")
            if queued is not None:
                if not wait_evidence and role.get("queue_supported") is True:
                    action = self._action("queue", name, f"queue:{name}:{queued}", generation,
                                          queue_id=queued)
                    if self._available(action):
                        return action
                continue
            if name == "worker" and (wait or quiet) and not (rolling_order or wait_evidence):
                continue
            if name == "worker" and not snapshot.get("objective"):
                continue
            turn_id = last.get("id")
            if last and not turn_id:
                continue
            trigger = None
            order = None
            if name == "worker" and snapshot.get("unadmitted_order"):
                order = str(snapshot["unadmitted_order"])
                trigger = "order:" + order
            elif name == "intake" and snapshot.get("oldest_unordered"):
                trigger = "inbox:" + str(snapshot["oldest_unordered"])
            elif name == "worker" and turn_id and not timed_rolling_idle:
                # An unrelated post-turn wake would change native turn identity
                # during the backoff and strand this exact safe reoffer.
                if self._awaiting_read_only_reoffer(run, now, turn_id, snapshot.get("tracked_orders") or set()):
                    continue
                trigger = "turn:" + str(turn_id)
            if not trigger:
                continue
            if order:
                key, _, order_attempt = self._order_offer(order, run, now, wait_evidence=wait_evidence,
                                                         worker_turn=turn_id)
            elif name == "intake":
                key = self.intake_key(snapshot["oldest_unordered"], run)
            else:
                key = f"wake:{name}:{trigger}"
            action = self._action("wake", name, key, generation,
                                  trigger=trigger, covered_turn=turn_id)
            if order:
                action["order"] = order
                action["order_attempt"] = order_attempt
                if type(run.get("owner_run_generation")) is int:
                    action["order_owner_epoch"] = run["owner_run_generation"]
                if wait_evidence:
                    action["wait_dependency"] = snapshot["objective_wait_for"]
            if name == "intake":
                action["intake_epoch"] = run.get("owner_run_generation")
            if name == "worker" and trigger.startswith("turn:"):
                action["recovery"] = self._checkpoint(snapshot)
                if failed and "failed_at" in failed:
                    streak = failed.get("prior_failures", 0) + 1
                    if now < failed["failed_at"] + min(300, 15 * 2 ** min(streak - 1, 5)):
                        continue
                    action["prior_failures"] = streak
            entry = self.state["actions"].get(key)
            if entry and ":unclaimed-reoffer:" in key:
                continue
            if entry and entry["outcome"] == "refused" and entry["attempts"] >= 10:
                if wait_evidence:
                    continue
                notice = self._notice(roles, generation, name, "wake_exhausted", key)
                if notice:
                    return notice
                continue
            if self._available(action):
                return action

        # Advisory work yields to eligible receiving and uses the Worker Run gate.
        if run.get("on") is True:
            for subject in ("director", "continuity"):
                failure = (roles.get(subject) or {}).get("failure_id")
                if failure:
                    action = self._notice(roles, generation, subject, "companion_failure", failure)
                    if action:
                        return action

        # Attention thresholds prompt assessment; they are not automatic recovery.
        for name in ("worker", "intake"):
            if not (intake_enabled(run) if name == "intake" else run.get("on")):
                continue
            role = roles.get(name) or {}
            if name == "worker" and (wait or quiet or (timed_rolling_idle and role.get("status") == "idle")):
                continue
            if name == "intake" and not snapshot.get("oldest_unordered"):
                continue
            if name == "worker" and not snapshot.get("objective"):
                continue
            if (role.get("status") not in ("idle", "active") or role.get("approval_open") is not False
                    or role.get("hold")):
                continue
            last_at = role.get("last_substantive_at")
            if isinstance(now, (int, float)) and isinstance(last_at, (int, float)) and now - last_at >= 600:
                action = self._notice(roles, generation, name, "inactivity", str(last_at), ("continuity",))
                if action:
                    return action
            count = role.get("completed_tool_count")
            if isinstance(count, int) and not isinstance(count, bool) and count >= 300:
                action = self._notice(roles, generation, name, "drift", str(count // 300), ("continuity",))
                if action:
                    return action
        return None

    def record(self, action: dict, outcome: str, *, submission_id=None, turn_id=None, receipt_key=None):
        """Persist an intent before transport, then its observed outcome.

        `refused` means known pre-admission and retryable; use `denied` for a
        policy/permission denial. Accepted or unknown delivery is never resent.
        The caller must not report a start without native correlation.
        """
        if outcome not in {"intent", "accepted", "unknown", "refused", "denied"}:
            raise ValueError("Unknown monitor outcome")
        key = action["key"]
        if action.get("kind") not in {"wake", "queue", "notify"} or not action.get("role"):
            raise ValueError("Invalid monitor action")
        entry = self.state["actions"].get(key)
        if outcome == "intent":
            if not self._available(action) or (action["kind"] in ("wake", "queue") and self._pending(action["role"])):
                raise ValueError("Action is pending, completed or exhausted")
            attempts = (entry or {}).get("attempts", 0) + 1
            entry = {"kind": action["kind"], "role": action["role"], "attempts": attempts,
                     "outcome": outcome, "submission_id": None, "turn_id": None,
                     "covered_turn": action.get("covered_turn")}
            if receipt_key:
                entry["receipt_key"] = receipt_key
            if "recovery" in action:
                entry["recovery"] = action["recovery"]
                if "prior_failures" in action:
                    entry["prior_failures"] = action["prior_failures"]
            if "order" in action:
                entry.update(order=action["order"], order_attempt=action["order_attempt"])
                if "order_owner_epoch" in action:
                    entry.update(order_owner_epoch=action["order_owner_epoch"], order_revision=action["generation"])
                if "wait_dependency" in action:
                    entry["wait_evidence"] = True
            if "intake_epoch" in action:
                entry["intake_epoch"] = action["intake_epoch"]
            self.state["actions"][key] = entry
        else:
            if not entry or entry["outcome"] not in ("intent", "unknown"):
                raise ValueError("No matching outstanding intent")
            if entry["kind"] != action["kind"] or entry["role"] != action["role"]:
                raise ValueError("Action identity changed")
            if (entry["submission_id"] is not None and submission_id is not None
                    and entry["submission_id"] != submission_id):
                raise ValueError("Native submission identity changed")
            if entry["turn_id"] is not None and turn_id is not None and entry["turn_id"] != turn_id:
                raise ValueError("Native turn identity changed")
            entry.update(outcome=outcome,
                         submission_id=submission_id if submission_id is not None else entry["submission_id"],
                         turn_id=turn_id if turn_id is not None else entry["turn_id"])
        self._save()

    def started(self, role, turn_id):
        """Record a caller-correlated native turn start for one pending action."""
        if not turn_id:
            raise ValueError("Native turn ID required")
        pending = [(key, e) for key, e in self.state["actions"].items()
                   if e["role"] == role and e["kind"] in ("wake", "queue")
                   and e["outcome"] in ("intent", "accepted", "unknown")]
        if len(pending) != 1:
            raise ValueError("No unique pending wake for role")
        key, entry = pending[0]
        if entry["turn_id"] is not None and entry["turn_id"] != turn_id:
            raise ValueError("Native turn does not match pending submission")
        entry.update(outcome="started", turn_id=turn_id)
        covered = entry.get("covered_turn")
        if covered:
            covered_key = f"wake:{role}:turn:{covered}"
            self.state["actions"].setdefault(covered_key, {
                "kind": "wake", "role": role, "attempts": 0,
                "outcome": "started", "submission_id": entry.get("submission_id"),
                "turn_id": turn_id, "covered_turn": covered,
            })
        self.state["started_turns"][role] = turn_id
        self._save()

    def delivered(self, action, submission_id):
        """Release a notice only after the caller proves native consumption."""
        entry = self.state["actions"].get(action["key"])
        if (not entry or entry["kind"] != "notify" or entry["role"] != action.get("role")
                or entry["outcome"] not in ("intent", "accepted", "unknown")):
            raise ValueError("No matching outstanding notice")
        if not submission_id or (entry["submission_id"] is not None
                                 and entry["submission_id"] != submission_id):
            raise ValueError("Native submission does not match notice")
        entry.update(outcome="delivered", submission_id=submission_id)
        self._save()

    def interrupt_notice(self, action):
        entry = self.state["actions"][action["key"]]
        entry["outcome"] = "interrupted"
        self._save()
