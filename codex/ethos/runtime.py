"""Compose the roles, native transport and model-free monitor."""

from __future__ import annotations

from contextlib import contextmanager
import errno
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
from uuid import uuid4

from .codex import DeliveryUnknown, NativeRefusal
from .file_scope import order_decision
from .inbox import inbox_items, oldest_unordered, prepare, work_orders
from .monitor import Monitor
from .native import NativeRoles, SubmissionHeld
from .roles import IDLE_RECOVERY_REMINDER, INTAKE_DELIVERY_GUIDANCE, ROUTES, RoleTools, enrollment
from .state import ObjectiveStore, intake_enabled, replace_state_file, rolling_order_ready, run_window_ended


PEERS = {
    "worker": {"director", "continuity", "intake"},
    "director": {"worker", "continuity"},
    "continuity": {"worker", "director", "intake"},
    "intake": {"worker"},
}

JUDGE_WORKER_SETUP = (
    "\n\n[Judge setup] Verify that you can read the Current Objectives board with ethos_task, "
    "then open repo/operator/LOAD.md, repo/operator/ROLE.md and repo/operator/SKILLS.md with ethos_read. "
    "Confirm the board's Run state and whether these reads succeeded, and report any missing access. "
    "This is orientation only. Leave the board, files, approvals and permissions unchanged. "
    "Starting work requires the owner's explicit signed Run."
)


class MonitorAlreadyRunning(RuntimeError):
    """A monitor already owns the runtime's OS lock."""


@contextmanager
def _monitor_lock(runtime: Path):
    # Keep this file in place. Removing it would let a contender lock a
    # different file while the previous owner still has its original handle.
    with (runtime / "monitor.owner").open("a+b") as owner:
        try:
            if os.name == "nt":
                import msvcrt

                owner.seek(0)
                msvcrt.locking(owner.fileno(), msvcrt.LK_NBLCK, 1)
                if owner.seek(0, os.SEEK_END) == 0:
                    owner.write(b"\0")
                    owner.flush()
            else:
                import fcntl

                # Shared status probes are brief, and never claim the desk.
                deadline = time.monotonic() + .2
                while True:
                    try:
                        fcntl.flock(owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        if time.monotonic() >= deadline:
                            raise
                        time.sleep(.01)
        except OSError as error:
            if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise
            raise MonitorAlreadyRunning("A monitor already owns this runtime") from None
        # Closing the non-inherited handle releases the lock, including on kill.
        yield


def monitor_running(runtime: Path) -> bool:
    """Probe current ownership without creating or deleting a marker."""
    try:
        with (runtime / "monitor.owner").open("rb", buffering=0) as owner:
            if os.name == "nt":
                try:
                    owner.read(1)
                except PermissionError:
                    # Windows enforces byte locks on access from another handle.
                    return True
            else:
                import fcntl

                try:
                    fcntl.flock(owner.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB)
                except BlockingIOError:
                    return True
    except FileNotFoundError:
        return False
    return False


def read_json(path: Path, default=None):
    deadline = time.monotonic() + 1
    while True:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return default
        except PermissionError:
            if os.name != "nt" or time.monotonic() >= deadline:
                raise
            time.sleep(.03)


def write_json(path: Path, value) -> None:
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(value, output, ensure_ascii=False, indent=2)
            output.write("\n")
        replace_state_file(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


class Desk:
    def __init__(self, repo: Path, runtime: Path, codex: str, project_id: str, smtp_port: int, authority, *,
                 operator=False, standby=False, permissions=None, judge_setup=False):
        if judge_setup and (not operator or standby or permissions is None):
            raise ValueError("Judge startup requires Operator mode and an explicit permission profile on a fresh desk")
        self.repo = repo
        self.runtime = runtime.resolve()
        self.authority = authority
        self.operator = operator
        self.standby = standby
        self.permissions = permissions
        self.judge_setup = judge_setup
        self.judge_ready = not judge_setup
        self.judge_problem = None
        self.codex = codex
        self.project_id = project_id
        self.smtp_port = smtp_port

    def _load(self):
        prepare(self.runtime)
        self.controls = self.runtime / "owner-input"
        self.controls.mkdir(exist_ok=True)
        self.state = ObjectiveStore(self.runtime)
        self.monitor = Monitor(self.runtime)
        self.tools = RoleTools(self.repo, self.runtime, self.state, self.peer, smtp_port=self.smtp_port,
                               intake_head=self.intake_head)
        if self.operator and not (self.repo / "operator" / "LOAD.md").is_file():
            raise ValueError("The Operator task loader is missing")
        self.native = NativeRoles(self.repo, self.runtime, self.codex, self.project_id,
                                  self.role_tool, operator=self.operator, permissions=self.permissions)
        self.finished = False
        self.rejected_controls = set()
        self.observed_native_requests = {}

    def log(self, event: str, **fields):
        with (self.runtime / "monitor-events.jsonl").open("a", encoding="utf-8") as output:
            output.write(json.dumps({"event": event, "at": time.time(), **fields}) + "\n")

    def owner_continued(self, run):
        return self.judge_ready and (not self.standby or (self.standby_generation is not None
                                   and run.get("owner_run_generation", -1) > self.standby_generation))

    def role_tool(self, role, tool, args):
        inspection = {"ethos_task", "ethos_read", "ethos_list", "ethos_hash", "ethos_calendar_check",
                      "ethos_peer_status", "ethos_peer_receipt"}
        if tool not in inspection:
            run = self.state.read()["run"]
            if run["owner_stop"] or not self.owner_continued(run):
                raise PermissionError("Owner controls hold role changes")
        return self.tools.invoke(role, tool, args)

    def submit(self, role, text, key, *, sender, queue_id=None, admit_check=None, require_idle=False):
        if self.operator and role == "worker" and sender in {"intake", "monitor"} and queue_id is None:
            text = ("[Operator task boundary] For a new or materially changed task, read "
                    "repo/operator/LOAD.md with ethos_read before starting substantive work.\n" + text)
        result = self.native.submit(role, text, key, sender=sender, queue_id=queue_id,
                                    admit_check=admit_check, require_idle=require_idle)
        self.log("submission", role=role, sender=sender, receipt=key, state=result["state"])
        return {**result, "id": key}

    def enroll(self):
        peers = {role: info["id"] for role, info in self.native.sessions.items()}

        def enrollment_allowed():
            run = self.state.read()["run"]
            return not run["owner_stop"] and not run_window_ended(run)

        for role, info in self.native.sessions.items():
            key = f"enrollment-{info['id']}"
            if key in self.native.receipts:
                continue
            if not enrollment_allowed():
                if self.judge_setup:
                    self.hold_judge_setup("Owner STOP held the enrollment turns")
                return
            note = enrollment(self.repo, self.runtime, role, peers, info)
            if role == "worker" and self.judge_setup:
                note += JUDGE_WORKER_SETUP
            elif role == "intake":
                note += (
                    "\n\nFor enrollment, read repo/setup/contracts/OWNER_LIST_V1.md, then try "
                    "ethos_hash on runtime/records/purchase-order.json, which must refuse. "
                    "Report the two observed outcomes."
                )
            note += (
                "\n\nBriefly acknowledge enrollment and end this turn. "
                "Stay idle so the monitor can wake you in a later turn. "
                "Do not call sleep, schedule a wait, or keep the enrollment turn active."
            )
            try:
                self.submit(role, note, key, sender="builder",
                            admit_check=enrollment_allowed, require_idle=self.judge_setup)
            except SubmissionHeld:
                if self.judge_setup:
                    self.hold_judge_setup(f"Native activity or approval held {role} enrollment")
                continue

    def hold_judge_setup(self, problem):
        if self.judge_problem is None:
            self.judge_problem = problem
            print(f"Judge setup held. {problem}. Inspect the judge desk status before taking action.", flush=True)

    def finish_judge_setup(self):
        complete = True
        for role, info in self.native.sessions.items():
            receipt = self.native.receipts.get(f"enrollment-{info['id']}", {})
            view = self.native.views[role]
            turn_status = self.native.turn_status(role, receipt.get("turn_id"))
            if receipt.get("state") in ("denied", "refused") or turn_status in ("failed", "interrupted"):
                self.hold_judge_setup(f"The {role} enrollment did not complete")
            complete &= (receipt.get("state") == "consumed" and turn_status == "completed"
                         and view["status"] == "idle" and view["approval_open"] is False)
        if not complete:
            return
        self.judge_ready = True
        self.judge_problem = None
        print("Judge setup ready. Verified all four native routes and completed enrollment. "
              "Use signed Run to start work. Keep this monitor open.", flush=True)

    def peer(self, role, operation, args):
        if operation == "status":
            target = args["role"]
            if target not in PEERS:
                raise ValueError("Only enrolled roles can be inspected")
            view = self.native.refresh(target)
            last = view.get("last_turn") or {}
            return {"role": target, "thread_id": view["thread_id"], "status": view["status"],
                    "approval_open": view["approval_open"], "pending_input": view["queue_id"] is not None,
                    "last_turn": {key: last[key] for key in ("id", "status") if key in last}}
        if operation == "receipt":
            identity = args["id"]
            receipt = self.native.receipts.get(identity)
            if receipt is None:
                match = next(((key, value) for key, value in self.native.receipts.items()
                              if value.get("submission_id") == identity), None)
                if match:
                    identity, receipt = match
            if not receipt or role not in (receipt["sender"], receipt["role"]):
                raise ValueError("No such receipt in this role's scope")
            return {**receipt, "id": identity}
        target = args.get("role")
        if operation != "send" or target not in PEERS[role]:
            raise ValueError("Peer operation or target is outside the enrolled route")
        current = self.state.read()
        run = current["run"]
        if (run["owner_stop"] or run_window_ended(run) or not self.owner_continued(run)
                or (role == "intake" and not intake_enabled(run))):
            raise ValueError("Run control holds peer delivery")
        order = args.get("order")
        if role == "intake":
            if not order or order not in work_orders(self.runtime):
                raise ValueError("Intake may hand off only a complete work order")
            # The completed order is the handoff. The monitor alone offers it
            # in an idle Worker turn and checks admission against task state.
            return {"state": "retained", "order": order}
        message = args["message"]
        task = current.get("task") or {}
        fingerprint = hashlib.sha256(message.encode()).hexdigest()[:24]
        key = f"peer-{role}-{target}-{task.get('id', 'objective')}-{fingerprint}"

        def still_allowed():
            controls = self.state.read()["run"]
            return (not controls["owner_stop"] and not run_window_ended(controls)
                    and self.owner_continued(controls))

        return self.submit(target, f"[ETHOS native peer: {role}]\n{message}", key, sender=role,
                           admit_check=still_allowed)

    def intake_head(self, run=None):
        if run is None:
            run = self.state.read()["run"]
        return oldest_unordered(self.runtime, is_held=lambda item: self.monitor.intake_hold(item, run))

    @staticmethod
    def objective_wait_for(current):
        run = current["run"]
        if (current["mode"] in ("rolling", "finite") and current["task"] is None
                and run.get("owner_run_generation") and intake_enabled(run)
                and run["on"] is False and run.get("by") == "worker"):
            return run.get("wait_for")
        return None

    def snapshot(self):
        current = self.state.read()
        tracked = self.tracked_orders(current)
        roles = {role: {**view, "hold": self.role_hold(role),
                        "owner_interrupted": self.native.owner_interrupted(
                            role, (view.get("last_turn") or {}).get("id"))}
                 for role, view in self.native.views.items()}
        run = current["run"]
        continued = self.owner_continued(run)
        if not continued:
            run = {**run, "on": False, "intake_on": False}
        now = time.time()
        objective_wait_for = self.objective_wait_for(current) if continued else None
        finite_objective_without_task = (current["mode"] == "finite" and current["task"] is None
                                         and bool(run.get("owner_run_generation")))
        timed_rolling_idle = (current["mode"] == "rolling" and "expires_at_ns" in run
                              and (current["task"] or {}).get("state") != "active")

        def needs_offer(order):
            return order not in tracked and self.monitor.order_offer_outcome(
                order, run, now, wait_evidence=bool(objective_wait_for),
                worker_turn=(roles.get("worker", {}).get("last_turn") or {}).get("id")) not in (
                    "started", "denied", "exhausted", "backoff")

        return {"run": run, "objective": current["objective"], "roles": roles, "tracked_orders": tracked,
                "rolling_order_ready": continued and rolling_order_ready(current),
                "objective_wait_for": objective_wait_for,
                "finite_objective_without_task": finite_objective_without_task,
                "timed_rolling_idle": timed_rolling_idle,
                "oldest_unordered": self.intake_head(run),
                "unadmitted_order": next((order for order in work_orders(self.runtime) if needs_offer(order)), None),
                "now": now}

    @staticmethod
    def tracked_orders(current):
        return {task.get("order_id") for task in [*current["closed"], *current.get("waiting", []), current["task"] or {}]}

    def tick(self):
        run = self.state.read()["run"]
        worker = self.native.views.get("worker", {})
        worker_idle = worker.get("status") == "idle" and worker.get("active_turn") is None
        if run_window_ended(run) and ("expired_at_ns" not in run or (run["on"] and worker_idle)):
            self.state.expire_owner_run(run["owner_run_generation"], worker_idle=worker_idle)
        snapshot = self.snapshot()
        settled_intake = self.monitor.settle_intake(
            snapshot["run"], self.native, lambda item: order_decision(self.runtime, item) is not None)
        settled_worker = self.monitor.settle_order_offers(snapshot["tracked_orders"], self.native)
        if settled_intake or settled_worker:
            snapshot = self.snapshot()
        self.monitor.settle_recovery(snapshot, self.native.receipts)
        action = self.monitor.decide(snapshot)
        if not action:
            return
        role, kind = action["role"], action["kind"]
        view = self.native.refresh(role)
        if self.monitor.decide(self.snapshot()) != action:
            return
        key = "monitor-" + str(uuid4())
        receipt_key = view.get("queue_receipt_key") if kind == "queue" else key
        self.monitor.record(action, "intent", receipt_key=receipt_key)

        def still_allowed():
            if ":unclaimed-reoffer:" in action["key"] and not self.monitor.confirm_reoffer(action, self.native):
                return False
            current = self.state.read()
            run = current["run"]
            subject = action.get("subject", role)
            eligible = intake_enabled(run) if subject == "intake" else run["on"]
            if action.get("order"):
                if "wait_dependency" in action:
                    eligible = self.objective_wait_for(current) == action["wait_dependency"]
                else:
                    eligible = eligible or rolling_order_ready(current)
                eligible = eligible and self.snapshot()["unadmitted_order"] == action["order"]
            elif kind == "wake" and role == "intake":
                eligible = eligible and self.intake_head(run) == snapshot["oldest_unordered"]
            elif kind == "queue" and role == "worker":
                eligible = eligible or rolling_order_ready(current)
            return (eligible and not run["owner_stop"] and not run_window_ended(run) and self.owner_continued(run)
                    and run["generation"] == action["generation"])

        reason = action.get("notice", "eligible turn or inbox progress")
        subject = action.get("subject") or role
        text = f"[ETHOS monitor] {reason} for {subject}. Check the current objective, role rules and eligible work."
        if action.get("order"):
            text += (f"\nNEW, UNCLAIMED order {action['order']}: "
                     f"read runtime/work-orders/{action['order']}/order.md with ethos_read now. "
                     "Intake finished the paperwork only. This order is not done, and prior turn outputs are not "
                     "proof for this order.")
            if "wait_dependency" in action:
                dependency = json.dumps(action["wait_dependency"], ensure_ascii=False)
                text += (f" Inspect this order as evidence for the current objective wait {dependency}."
                         " Call ethos_resume with the exact dependency and current generation only if the order"
                         " satisfies the wait. Otherwise preserve the wait and end the turn without admitting work.")
            elif snapshot.get("rolling_order_ready"):
                text += (" Use ethos_admit with this exact order_id to claim independent work and resume Run."
                         " A related wait still requires its exact resolved dependency.")
            else:
                text += " If it is eligible, use ethos_admit with this exact order_id to claim it before working."
            if "wait_dependency" not in action:
                text += (" After a successful claim, do the approved work and verify this order's exact output "
                         "and disposition before reporting completion. If you cannot claim it, report the specific blocker.")
        elif kind == "wake" and role == "intake":
            text += (f"\nIntake is enabled for eligible inbox item {snapshot['oldest_unordered']}. "
                     "Check `run.intake_on` from ethos_task. When it is true and owner STOP is clear, "
                     "process this item even if `run.on` is false. `run.on` is the Worker switch. "
                     "Earlier held items are outside this turn's scope. "
                     "Open and screen the message and every captured item file before approving anything. "
                     "If any cannot be opened, record which input failed and approve nothing from this item. "
                     "For receiving, name each approved deliverable in the order. "
                     "Leave verification of independently approved purchase orders and dock counts to the Worker. "
                     "A scope refusal on an owner record only establishes Intake's access limit. "
                     f"{INTAKE_DELIVERY_GUIDANCE}")
        if "recovery" in action:
            text += "\n" + IDLE_RECOVERY_REMINDER
            if snapshot["finite_objective_without_task"]:
                text += ("\nIf you have no current task and the signed finite receiving objective is still waiting"
                         " specifically for a completed Intake order, record that dependency with ethos_wait"
                         " and end the turn.")
        try:
            receipt = self.submit(role, text, key, sender="monitor", queue_id=action.get("queue_id"),
                                  admit_check=still_allowed, require_idle=kind == "wake")
        except SubmissionHeld as error:
            self.log("held", role=role, reason=str(error))
            self.monitor.record(action, "denied" if kind == "queue" else "refused")
            return
        outcome = receipt["state"]
        if outcome == "started":
            outcome = "accepted"
        elif outcome == "admitted-to-active-turn":
            outcome = "unknown"
        self.monitor.record(action, outcome, submission_id=receipt.get("submission_id"),
                            turn_id=receipt.get("turn_id"))

    def reconcile_monitor(self):
        """Advance a saved intent only with its original native receipt and readback."""
        for key, entry in list(self.monitor.state["actions"].items()):
            outcome = entry["outcome"]
            if outcome not in {"intent", "accepted", "unknown"}:
                continue
            role, kind = entry["role"], entry["kind"]
            action = {"key": key, "role": role, "kind": kind}
            receipt_key = entry.get("receipt_key")
            receipt = self.native.receipts.get(receipt_key) if receipt_key else None
            if not receipt_key and entry.get("submission_id"):
                matches = [candidate for candidate in self.native.receipts.values()
                           if candidate.get("role") == role and
                           candidate.get("submission_id") == entry["submission_id"]]
                if len(matches) == 1:
                    receipt = matches[0]
            if not receipt:
                if receipt_key and outcome == "intent" and kind != "queue":
                    # The native path cannot send before writing its own intent.
                    self.monitor.record(action, "refused")
                continue
            if receipt.get("role") != role or entry.get("submission_id") not in (None, receipt.get("submission_id")):
                continue
            if (outcome == "intent" and
                    ((kind == "queue" and receipt.get("queue_start_state") in (None, "refused")
                      and receipt["state"] != "consumed") or receipt["state"] == "refused")):
                self.monitor.record(action, "refused")
                continue
            turn_id = receipt.get("turn_id")
            if not turn_id or entry.get("turn_id") not in (None, turn_id):
                continue
            native_status = self.native.turn_status(role, turn_id)
            if kind == "notify":
                if native_status == "completed" and receipt["state"] == "consumed":
                    self.monitor.delivered(action, receipt["submission_id"])
                elif self.native.owner_interrupted(role, turn_id):
                    self.monitor.interrupt_notice(action)
            elif native_status and receipt["state"] in ("consumed", "started", "interrupted"):
                if outcome == "intent":
                    self.monitor.record(action, "accepted", submission_id=receipt["submission_id"], turn_id=turn_id)
                self.monitor.started(role, turn_id)

    def role_hold(self, role):
        view = self.native.views[role]
        problem = self.native.submission_hold(role, queue_receipt_key=view.get("queue_receipt_key"))
        if problem:
            return problem
        if any(entry["role"] == role and entry["outcome"] in ("intent", "accepted", "unknown")
               for entry in self.monitor.state["actions"].values()):
            return "A prior monitor action cannot yet be reconciled"
        last = view.get("last_turn") or {}
        if (last.get("status") not in (None, "completed", "failed", "inProgress")
                and not self.native.owner_interrupted(role, last.get("id"))):
            return "The last native turn ended without a classified result"
        return None

    def interrupt_stopped_turns(self):
        if not self.state.read()["run"]["owner_stop"]:
            return
        interrupts = self.monitor.state.setdefault("owner_interrupts", {})
        for role, view in self.native.views.items():
            thread, turn = view["thread_id"], view["active_turn"]
            if not thread or not turn:
                continue
            key = f"{role}:{thread}:{turn}"
            if key in interrupts:
                continue
            entry = {"role": role, "thread": thread, "turn": turn, "outcome": "intent"}
            interrupts[key] = entry
            self.monitor._save()
            self.native.note_owner_interrupt(role, thread, turn, acknowledged=False)
            entry["outcome"] = self.native.interrupt(
                role, thread, turn, lambda: self.state.read()["run"]["owner_stop"])
            self.monitor._save()
            self.log("owner-stop-interrupt", **entry)

    def owner_inputs(self, *, run_controls_only=False):
        pending = []
        for path in sorted(self.controls.glob("*.json")):
            try:
                envelope = read_json(path)
                value = self.authority.verify(path.stem, envelope)
            except (ValueError, OSError, TypeError):
                if path.stem not in self.rejected_controls:
                    self.rejected_controls.add(path.stem)
                    self.log("unauthenticated-control-refused", command=path.stem)
                continue
            pending.append((path, envelope, value))
        # Run controls commit before a tell can wait on the native transport.
        pending.sort(key=lambda item: 0 if item[2]["action"] in ("start", "stop") else 1)
        for path, envelope, value in pending:
            if value["action"] in ("start", "stop"):
                try:
                    state = self.authority.apply_run_control(self.state, path.stem, envelope)
                except ValueError as error:
                    self.log("owner-run-control-refused", command=path.stem, reason=str(error))
                else:
                    latest = state["owner_events"][-1]
                    event = "owner-run-control" if latest.get("command_id") == path.stem else "owner-control-replay"
                    self.log(event, command=path.stem, action=value["action"],
                             owner_stopped=state["run"]["owner_stop"])
                    self.interrupt_stopped_turns()
                path.unlink()
                continue
            if run_controls_only:
                continue
            if value["action"] == "shutdown":
                state = self.state.read()
                events = state.get("owner_events", [])
                latest = events[-1]["revision"] if events else 0
                if (value.get("monitor_instance") != self.monitor_instance or not state["run"]["owner_stop"]
                        or value.get("stop_revision", latest) != latest):
                    self.log("stale-shutdown-refused", command=path.stem)
                    path.unlink()
                    continue
                if all(view["status"] == "idle" for view in self.native.views.values()):
                    path.unlink()
                    self.finished = True
                return
            if value["action"] != "tell" or value["role"] not in PEERS:
                raise ValueError("Unknown owner control record")
            key = f"owner-{path.stem}"
            prior = self.native.receipts.get(key)
            if prior is not None:
                if prior["state"] == "consumed":
                    path.unlink()
                continue
            def controls_allow():
                run = self.state.read()["run"]
                return not run["owner_stop"] and not run_window_ended(run) and self.owner_continued(run)

            if not controls_allow():
                continue
            try:
                receipt = self.submit(value["role"], "[Local owner control]\n" + value["message"],
                                      key, sender="owner", admit_check=controls_allow)
            except SubmissionHeld:
                continue
            self.log("owner-input", command=path.stem, state=receipt["state"])

    def publish_status(self, phase, problem=None, *, previous=None):
        roles = {}
        requests = {role: self.native.approval_requests(role) for role in self.native.views}
        observed = {(role, req["id"]): req["summary"] for role, role_requests in requests.items()
                    for req in role_requests if not req.get("unverified_after_restart")}
        for (role, key), summary in observed.items():
            if (role, key) not in self.observed_native_requests:
                self.log("native-request-open", role=role, request=key, summary=summary)
        for role, key in self.observed_native_requests.keys() - observed.keys():
            self.log("native-request-resolved", role=role, request=key)
        self.observed_native_requests = observed
        for name, view in self.native.views.items():
            prior = (previous or {}).get("roles", {}).get(name)
            if not self.native_ready and prior and prior.get("thread_id") == self.native.sessions.get(name, {}).get("id"):
                roles[name] = prior
                continue
            record = {key: view.get(key) for key in ("thread_id", "status", "approval_open",
                      "queue_id", "active_turn", "last_substantive_at", "completed_tool_count", "failure_id")}
            last = view.get("last_turn") or {}
            record["last_turn"] = {key: last[key] for key in ("id", "status") if key in last}
            hold = self.role_hold(name)
            if hold:
                record["hold"] = hold
            unverified = self.native.unverified_turns(name)
            if unverified:
                record["unverified_turns"] = unverified
            record["open_requests"] = [{**request, "age_seconds": round(time.time() - request["opened_at"])}
                                       for request in requests[name]]
            roles[name] = record
        pending = [path.stem for path in sorted(self.controls.glob("*.json"))]
        current = self.state.read()
        tracked = self.tracked_orders(current)
        unclaimed = sorted({entry["order"] for entry in self.monitor.state["actions"].values()
                            if entry.get("order_result") in ("unclaimed", "unclaimed-read-only-once")
                            and entry["order"] not in tracked})
        held_intake = {item: reason for item in inbox_items(self.runtime)
                       if (reason := self.monitor.intake_hold(item, current["run"]))
                       and order_decision(self.runtime, item) is None}
        pending_interrupts = [entry for entry in self.monitor.state.get("owner_interrupts", {}).values()
                              if entry["turn"] in self.native.unverified_turns(entry["role"])]
        waiting_to_continue = (self.standby and not self.owner_continued(current["run"])
                               or self.judge_setup and not current["run"].get("owner_run_generation"))
        judge_status = {"judge_setup_ready": self.judge_ready,
                        "judge_setup_problem": self.judge_problem} if self.judge_setup else {}
        write_json(self.runtime / "monitor-status.json", {"phase": phase, "at": time.time(), "roles": roles,
                                                           "owner_controls_pending": pending, "problem": problem,
                                                            "orders_without_admission": unclaimed,
                                                            "intake_items_held": held_intake,
                                                            "owner_interrupts_pending": pending_interrupts,
                                                           "operator": self.operator, "standby": self.standby,
                                                           "explicit_run_required": waiting_to_continue,
                                                           "monitor_instance": self.monitor_instance,
                                                           "pid": os.getpid(), **judge_status})

    def serve(self):
        self.runtime.mkdir(parents=True, exist_ok=True)
        with _monitor_lock(self.runtime):
            self.monitor_instance = str(uuid4())
            self._serve_locked()

    def _serve_locked(self):
        self._load()
        previous = read_json(self.runtime / "monitor-status.json", {}) or {}
        self.native_ready = False
        self.standby_generation = None
        try:
            if self.judge_setup and (self.native.sessions or self.state.read()["revision"]):
                raise RuntimeError("Judge setup needs a fresh desk. Use the documented standby for saved roles")
            if self.standby:
                self.standby_generation = self.state.hold_for_restart()["run"]["generation"]
            self.publish_status("starting", previous=previous)
            self.native.start(existing_only=self.standby)
            if self.judge_setup:
                for role, route in ROUTES.items():
                    if self.native.sessions[role].get("reasoning_effort_readback") != route["effort"]:
                        raise RuntimeError(f"Native effort readback is missing for {role}")
                print("Four native role routes and permissions verified. Waiting for enrollment turns.", flush=True)
            for entry in self.monitor.state.get("owner_interrupts", {}).values():
                self.native.note_owner_interrupt(entry["role"], entry["thread"], entry["turn"],
                                                 acknowledged=entry["outcome"] == "acknowledged")
            for role in self.native.views:
                self.native.restore_observations(role, previous.get("roles", {}).get(role, {}))
            self.native_ready = True
            self.reconcile_monitor()
            if self.judge_setup:
                self.owner_inputs(run_controls_only=True)
            if not self.standby:
                self.enroll()
            while not self.finished and self.native.alive:
                self.owner_inputs(run_controls_only=True)
                self.interrupt_stopped_turns()
                self.native.events(timeout=0.35)
                self.interrupt_stopped_turns()
                self.reconcile_monitor()
                self.owner_inputs()
                if not self.finished:
                    if not self.judge_ready:
                        self.finish_judge_setup()
                    self.tick()
                    self.publish_status("running")
            if not self.finished:
                raise RuntimeError("Native connection exited. Automatic admission is held.")
        except (DeliveryUnknown, NativeRefusal) as error:
            if self.judge_setup:
                problem = f"Codex did not verify {error.method}. Check the signed-in profile, project and native holds"
                self.publish_status("held", problem, previous=previous)
                raise RuntimeError(problem) from None
            self.publish_status("held", str(error), previous=previous)
            raise
        except Exception as error:
            self.publish_status("held", str(error), previous=previous)
            raise
        finally:
            self.native.close()
        self.publish_status("stopped")
