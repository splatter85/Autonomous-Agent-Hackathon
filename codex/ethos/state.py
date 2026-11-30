"""Durable Current Objectives state. The caller authenticates owner and Worker actions.

One JSON record is committed with atomic replacement under a cross-process lock.
``read`` before initialization returns an off, unassigned record without creating
files. A successful mutation increments both record revision and run generation.
Task revisions increment whenever that task is changed. A wait must be resumed
with both its exact dependency and the generation returned when it was set.
"""

from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path
import tempfile
import time
from typing import Any, Iterable


class StateError(ValueError):
    """The requested transition or the persisted state is invalid."""


def replace_state_file(source, target):
    # Windows readers may briefly prevent rename despite atomic replacement.
    deadline = time.monotonic() + 1
    while True:
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if os.name != "nt" or time.monotonic() >= deadline:
                raise
            time.sleep(.03)


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise StateError(f"{name} must be nonempty text")
    return value


def _json_value(value: Any, name: str) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise StateError(f"{name} must be JSON-serializable") from exc


def _dependencies(value: Iterable[str]) -> list[str]:
    if isinstance(value, (str, bytes)):
        raise StateError("dependencies must be a sequence of text")
    try:
        result = [_text(item, "dependency") for item in value]
    except TypeError as exc:
        raise StateError("dependencies must be a sequence of text") from exc
    if len(set(result)) != len(result):
        raise StateError("dependencies must be unique")
    return result


def run_window_ended(run):
    deadline = run.get("expires_at_ns")
    return deadline is not None and ("expired_at_ns" in run or time.time_ns() >= deadline)


def intake_enabled(run):
    """Intake follows the last owner Run, even when the Worker waits or rests."""
    return (run.get("intake_on", run.get("on")) is True and run.get("owner_stop") is False
            and not run_window_ended(run))


def worker_enabled(state):
    run = state["run"]
    return (run["on"] and not run["owner_stop"]
            and (not run_window_ended(run) or (state["task"] or {}).get("state") == "active"))


def rolling_order_ready(state):
    """Only a Worker-set idle or dependency wait can yield to a new order."""
    run, task = state["run"], state["task"]
    return (state["mode"] == "rolling" and bool(run.get("owner_run_generation"))
            and intake_enabled(run) and run["on"] is False and run.get("by") == "worker"
            and (run.get("wait_for") is None if task is None
                 else task["state"] == "waiting" and bool(run.get("wait_for"))))


def _default() -> dict[str, Any]:
    return {"schema": "ethos.current-objectives.v1", "revision": 0,
            "objective": None, "mode": None,
            "run": {"on": False, "intake_on": False, "owner_stop": False, "wait_for": None,
                    "generation": 0, "by": None, "reason": None},
            "task": None, "closed": [], "owner_events": []}


def _check(state: Any) -> None:
    """Refuse corrupt or incompatible records rather than clearing a stop."""
    if not isinstance(state, dict) or state.get("schema") != "ethos.current-objectives.v1":
        raise StateError("unknown or invalid Current Objectives record")
    run = state.get("run")
    if (not isinstance(run, dict) or type(run.get("on")) is not bool
            or type(run.get("owner_stop")) is not bool
            or type(run.get("generation")) is not int or run["generation"] < 0
            or type(state.get("revision")) is not int or state["revision"] < 0
            or run["generation"] != state["revision"]
            or ("owner_run_generation" in run and
                (type(run["owner_run_generation"]) is not int
                 or not 0 < run["owner_run_generation"] <= run["generation"]))
            or ("intake_on" in run and type(run["intake_on"]) is not bool)
            or ("expires_at_ns" in run and (type(run["expires_at_ns"]) is not int
                                           or run["expires_at_ns"] <= 0 or "owner_run_generation" not in run))
            or ("expired_at_ns" in run and (type(run["expired_at_ns"]) is not int
                                           or run["expired_at_ns"] < run.get("expires_at_ns", float("inf"))))
            or (run["owner_stop"] and (run["on"] or run.get("intake_on")))
            or (run.get("wait_for") is not None and (not isinstance(run["wait_for"], str) or not run["wait_for"].strip()))
            or (run.get("wait_for") is not None and run["on"])
            or not isinstance(state.get("closed"), list)
            or state.get("mode") not in (None, "rolling", "finite")
            or (state.get("objective") is not None and (not isinstance(state["objective"], str) or not state["objective"].strip()))
            or (run["on"] and (state.get("objective") is None or state.get("mode") is None))
            or (state.get("task") is not None and not isinstance(state["task"], dict))):
        raise StateError("invalid Current Objectives record")
    events = state.get("owner_events", [])
    if not isinstance(events, list):
        raise StateError("invalid owner control audit")
    previous = 0
    for event in events:
        if (not isinstance(event, dict) or event.get("action") not in ("run", "stop")
                or type(event.get("revision")) is not int
                or not previous < event["revision"] <= state["revision"]
                or type(event.get("at_ns")) is not int or event["at_ns"] <= 0
                or not isinstance(event.get("reason"), str) or not event["reason"].strip()):
            raise StateError("invalid owner control audit")
        previous = event["revision"]
    waiting = state.get("waiting", [])
    if not isinstance(waiting, list):
        raise StateError("invalid parked task record")
    tasks = ([state["task"]] if state["task"] is not None else []) + state["closed"] + waiting
    for task in tasks:
        if (not isinstance(task, dict) or not isinstance(task.get("id"), str) or not task["id"].strip()
                or type(task.get("revision")) is not int or task["revision"] < 1
                or task.get("state") not in ("active", "waiting", "closed")
                or (task.get("order_id") is not None and
                    (not isinstance(task["order_id"], str) or not task["order_id"].strip()))
                or "scope" not in task or not isinstance(task.get("dependencies"), list)
                or any(not isinstance(item, str) or not item.strip() for item in task["dependencies"])
                or len(set(task["dependencies"])) != len(task["dependencies"])
                or not isinstance(task.get("evidence"), list)):
            raise StateError("invalid task record")
    if ((state["task"] is not None and state["task"]["state"] == "closed")
            or any(item["state"] != "closed" for item in state["closed"])
            or any(item["state"] != "waiting" or not isinstance(item.get("wait_for"), str)
                   or not item["wait_for"].strip() for item in waiting)):
        raise StateError("invalid task state")


@contextmanager
def _lock(path: Path):
    """An OS-released lock on a separate, stable file; no stale lock ownership."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            if handle.seek(0, os.SEEK_END) == 0:
                handle.write(b"\0")
                handle.flush()
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    time.sleep(0.02)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class ObjectiveStore:
    def __init__(self, runtime: Path):
        self.runtime = Path(runtime)
        self.path = self.runtime / "current-objectives.json"
        self.lock_path = self.runtime / "current-objectives.lock"

    def read(self) -> dict[str, Any]:
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                state = json.load(handle)
        except FileNotFoundError:
            return _default()
        except (json.JSONDecodeError, UnicodeError) as exc:
            raise StateError("invalid Current Objectives JSON") from exc
        _check(state)
        return state

    def _mutate(self, action):
        with _lock(self.lock_path):
            state = self.read()
            if action(state) is False:
                return state
            state["revision"] += 1
            state["run"]["generation"] = state["revision"]
            _check(state)
            data = json.dumps(state, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
            name = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                                 dir=self.runtime, prefix=".objectives-",
                                                 suffix=".tmp", delete=False) as handle:
                    name = handle.name
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
                replace_state_file(name, self.path)
                name = None
            finally:
                if name is not None:
                    try:
                        os.unlink(name)
                    except FileNotFoundError:
                        pass
            return deepcopy(state)

    @staticmethod
    def _audit_owner(state, action, reason, owner_revision, command_id):
        events = state.setdefault("owner_events", [])
        if command_id is not None and any(event.get("command_id") == command_id for event in events):
            if action == "run":
                raise StateError("owner start command was already used")
            return False
        latest = events[-1]["revision"] if events else 0
        if owner_revision is not None and (owner_revision > latest or
                                           (action == "run" and owner_revision != latest)):
            raise StateError("owner control revision changed")
        event = {"action": action, "revision": state["revision"] + 1,
                 "at_ns": time.time_ns(), "reason": reason}
        if command_id is not None:
            event["command_id"] = command_id
        if owner_revision is not None:
            event["based_on_owner_revision"] = owner_revision
        events.append(event)
        return True

    def owner_run(self, objective: str, mode: str, reason: str, *,
                  owner_revision=None, command_id=None, duration_minutes=None) -> dict[str, Any]:
        _text(objective, "objective")
        _text(reason, "reason")
        if mode not in ("rolling", "finite"):
            raise StateError("mode must be rolling or finite")
        if duration_minutes is not None and (type(duration_minutes) is not int or duration_minutes <= 0):
            raise StateError("duration_minutes must be a positive integer")

        def apply(state):
            if not self._audit_owner(state, "run", reason, owner_revision, command_id):
                return False
            state["objective"], state["mode"] = objective, mode
            state["run"].update(on=True, intake_on=True, owner_stop=False, wait_for=None, by="owner", reason=reason,
                                owner_run_generation=state["revision"] + 1)
            state["run"].pop("expires_at_ns", None)
            state["run"].pop("expired_at_ns", None)
            if duration_minutes is not None:
                event = state["owner_events"][-1]
                deadline = event["at_ns"] + duration_minutes * 60_000_000_000
                event["expires_at_ns"] = state["run"]["expires_at_ns"] = deadline
            if state["task"] is not None and state["task"]["state"] == "waiting":
                state["task"]["state"] = "active"
                state["task"].pop("wait_for", None)
                state["task"]["revision"] += 1
        return self._mutate(apply)

    def owner_stop(self, reason: str, *, owner_revision=None, command_id=None) -> dict[str, Any]:
        _text(reason, "reason")

        def apply(state):
            if not self._audit_owner(state, "stop", reason, owner_revision, command_id):
                return False
            state["run"].update(on=False, intake_on=False, owner_stop=True, wait_for=None, by="owner", reason=reason)
            state["run"].pop("expires_at_ns", None)
            state["run"].pop("expired_at_ns", None)
        return self._mutate(apply)

    def expire_owner_run(self, expected_owner_run, *, worker_idle=False):
        """Close the admission window and retain the task while its turn settles."""
        def apply(state):
            run = state["run"]
            if (run.get("owner_run_generation") != expected_owner_run or run["owner_stop"]
                    or not run_window_ended(run)):
                return False
            changed = "expired_at_ns" not in run
            if changed:
                expired_at = max(time.time_ns(), run["expires_at_ns"])
                run.update(intake_on=False, expired_at_ns=expired_at)
                state["owner_events"][-1]["expired_at_ns"] = expired_at
            if run["on"] and (worker_idle or not worker_enabled(state)):
                run.update(on=False, by="monitor", reason="The owner Run timer expired.")
                return True
            return changed
        return self._mutate(apply)

    def hold_for_restart(self) -> dict[str, Any]:
        """Enter standby without replacing an owner hold or a Worker wait."""
        def apply(state):
            if not state["run"]["on"] and not intake_enabled(state["run"]):
                return False
            state["run"].update(on=False, intake_on=False, by="monitor",
                                reason="Restarted in standby. An explicit owner run is required.")
        return self._mutate(apply)

    def worker_wait(self, dependency: str, reason: str) -> dict[str, Any]:
        _text(dependency, "dependency")
        _text(reason, "reason")

        def apply(state):
            self._require_running(state)
            state["run"].update(on=False, intake_on=intake_enabled(state["run"]), wait_for=dependency, by="worker", reason=reason)
            if state["task"] is not None:
                state["task"]["state"] = "waiting"
                state["task"]["wait_for"] = dependency
                state["task"]["revision"] += 1
        return self._mutate(apply)

    def worker_resume(self, dependency: str, reason: str, *, expected_generation: int) -> dict[str, Any]:
        _text(dependency, "dependency")
        _text(reason, "reason")

        def apply(state):
            run = state["run"]
            if (type(expected_generation) is not int or run["generation"] != expected_generation
                    or not intake_enabled(run)):
                raise StateError("wait is stale, unmatched, or held by owner STOP")
            if run["on"] or run["wait_for"] != dependency:
                matches = [item for item in state.get("waiting", []) if item["wait_for"] == dependency]
                if state["task"] is not None or run["wait_for"] is not None or len(matches) != 1:
                    raise StateError("wait is stale, unmatched, or held by owner STOP")
                state["task"] = matches[0]
                state["waiting"].remove(matches[0])
            run.update(on=True, intake_on=True, wait_for=None, by="worker", reason=reason)
            if state["task"] is not None:
                state["task"]["state"] = "active"
                state["task"].pop("wait_for", None)
                state["task"]["revision"] += 1
        return self._mutate(apply)

    def worker_off(self, reason: str) -> dict[str, Any]:
        _text(reason, "reason")

        def apply(state):
            if state["run"]["owner_stop"]:
                raise StateError("owner STOP is held")
            if state["run"]["wait_for"] is not None:
                return False
            state["run"].update(on=False, intake_on=intake_enabled(state["run"]), wait_for=None, by="worker", reason=reason)
        return self._mutate(apply)

    @staticmethod
    def _require_running(state):
        if not worker_enabled(state):
            raise StateError("run is not on")

    def admit(self, task_id: str, scope: Any, *, order_id: str | None = None,
              dependencies: Iterable[str] = ()) -> dict[str, Any]:
        _text(task_id, "task_id")
        if order_id is not None:
            _text(order_id, "order_id")
        scope = _json_value(scope, "scope")
        if scope is None or scope == "" or scope == [] or scope == {}:
            raise StateError("scope must not be empty")
        dependencies = _dependencies(dependencies)

        def apply(state):
            run = state["run"]
            if run_window_ended(run):
                raise StateError("the owner Run timer has expired")
            prior = state["task"]
            if not run["on"] and order_id is not None and rolling_order_ready(state):
                if prior is not None:
                    if prior["id"] == task_id or prior.get("order_id") == order_id:
                        raise StateError("resolve the existing dependency before resuming the same task")
                    prior["wait_for"] = run["wait_for"]
                    state.setdefault("waiting", []).append(prior)
                    state["task"] = None
                run.update(on=True, wait_for=None, by="worker", reason="Admitted an eligible rolling order.")
            self._require_running(state)
            if state["task"] is not None:
                raise StateError("a task is already active")
            if any(item["id"] == task_id or (order_id is not None and item.get("order_id") == order_id)
                   for item in state["closed"] + state.get("waiting", [])):
                raise StateError("task or order already closed or waiting")
            state["task"] = {"id": task_id, "revision": 1, "order_id": order_id,
                             "scope": scope, "state": "active", "dependencies": dependencies,
                             "evidence": []}
        return self._mutate(apply)

    @staticmethod
    def _task(state, task_id, revision):
        task = state["task"]
        if task is None or task.get("id") != task_id or type(revision) is not int or task.get("revision") != revision:
            raise StateError("current task or revision differs")
        return task

    def update_task(self, task_id: str, revision: int, *, scope: Any = None,
                    dependencies: Iterable[str] | None = None, evidence: Any = None) -> dict[str, Any]:
        if scope is None and dependencies is None and evidence is None:
            raise StateError("no task update supplied")
        if scope is not None:
            scope = _json_value(scope, "scope")
            if scope == "" or scope == [] or scope == {}:
                raise StateError("scope must not be empty")
        if dependencies is not None:
            dependencies = _dependencies(dependencies)
        if evidence is not None:
            evidence = _json_value(evidence, "evidence")

        def apply(state):
            self._require_running(state)
            task = self._task(state, task_id, revision)
            if scope is not None:
                task["scope"] = scope
            if dependencies is not None:
                task["dependencies"] = dependencies
            if evidence is not None:
                task["evidence"].append(evidence)
            task["revision"] += 1
        return self._mutate(apply)

    def close(self, task_id: str, revision: int, evidence: Any) -> dict[str, Any]:
        evidence = _json_value(evidence, "evidence")
        if evidence is None or evidence == "" or evidence == [] or evidence == {}:
            raise StateError("closing requires evidence")

        def apply(state):
            self._require_running(state)
            task = self._task(state, task_id, revision)
            task["evidence"].append(evidence)
            task["revision"] += 1
            task["state"] = "closed"
            task["closed_utc"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            state["closed"].append(task)
            state["task"] = None
            if run_window_ended(state["run"]):
                state["run"].update(on=False, intake_on=False, by="monitor",
                                    reason="The task finished after the owner Run timer expired.")
        return self._mutate(apply)
