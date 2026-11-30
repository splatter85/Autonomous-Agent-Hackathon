"""Persistent native Codex role identities and conservative delivery receipts.

The hosting process owns admission policy and the single runtime instance. An
unknown result is never retried here. Native request errors are not assumed to
prove non-admission. Runtime files contain metadata, not messages or commands.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import tempfile
import threading
import time
import tomllib
from uuid import uuid4

from .codex import AppServer, DeliveryUnknown, NativeRefusal, dynamic_result, text_input
from .roles import (
    FULL_ACCESS_PROFILE, FULL_CONTINUITY_GUIDANCE, HARNESS_MANAGED_ROLES, REPAIR_GUIDANCE,
    ROUTES, WORKER_RUNTIME_GUIDANCE, tool_specs,
)
from .state import replace_state_file


LEGACY_ROUTES = {
    "worker": ("gpt-6.2-sol", "xhigh"),
    "director": ("gpt-6.2-astra", "high"),
    "continuity": ("gpt-6.1-terra", "high"),
    "intake": ("gpt-6.1-terra", "high"),
}


class SubmissionHeld(RuntimeError):
    """A local check held the operation before any native submission."""


class NativeRoles:
    def __init__(self, repo, runtime, codex, project_id, tools, *, operator=False, permissions=None):
        if permissions is not None and (not isinstance(permissions, str) or not permissions or permissions != permissions.strip()):
            raise ValueError("A native permission profile ID must be nonempty and have no surrounding whitespace")
        self.repo = Path(repo).absolute()
        self.runtime = Path(runtime).absolute()
        from .guided_routes import apply
        self.guided = apply(self.repo, self.runtime, ROUTES)
        self.project_id = project_id
        self.tools = tools
        self.operator = operator
        self.permissions = permissions
        self.full_mode = permissions == FULL_ACCESS_PROFILE
        self.permission_selection = {
            "profile": permissions,
            "native_roles": [*HARNESS_MANAGED_ROLES, *(("continuity",) if self.full_mode else ())],
        }
        self.server = AppServer(codex, self.repo)
        self.path = self.runtime / "native-roles.json"
        self._lock = threading.RLock()
        self._role_locks = {role: threading.RLock() for role in ROUTES}
        self._tool_items = {role: set() for role in ROUTES}
        self._mcp_names = set()
        self._turn_status = {role: {} for role in ROUTES}
        self._reattached_turns = {role: set() for role in ROUTES}
        self._owner_interrupts = {role: set() for role in ROUTES}
        self._completion_refresh = set()
        self._next_completion_refresh = 0.0
        self.open_requests = {role: {} for role in ROUTES}
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("version") != 1 or data.get("project_id") != project_id or not self._same_path(data.get("repo"), self.repo):
                raise ValueError("Native role ledger belongs to a different project or repository")
        else:
            data = {"version": 1, "project_id": project_id, "repo": str(self.repo),
                    "sessions": {}, "receipts": {}, "creating": None}
        self._check_saved_permissions(data)
        data["permission_selection"] = self.permission_selection
        self.data = data
        self.sessions = data["sessions"]
        self.receipts = data["receipts"]
        self.recovered_requests = {role: data.get("pending_requests", {}).get(role, {})
                                   for role in ROUTES}
        self._approval_flags = {role: None for role in ROUTES}
        self._connection = str(uuid4())
        self.views = {role: {"thread_id": None, "status": "unknown", "approval_open": None,
                             "queue_id": "unknown", "queue_supported": False, "last_turn": None,
                             "active_turn": None, "last_substantive_at": None,
                             "completed_tool_count": 0, "failure_id": None} for role in ROUTES}

    @staticmethod
    def _same_path(left, right):
        return isinstance(left, (str, os.PathLike)) and os.path.normcase(os.path.abspath(left)) == os.path.normcase(os.path.abspath(right))

    @staticmethod
    def _environment_selection(thread):
        environments = thread.get("environments")
        if not isinstance(environments, list):
            return None
        if not environments:
            return "none"
        if all(isinstance(item, dict) and isinstance(item.get("environmentId"), str)
               and item["environmentId"].strip() for item in environments):
            return "selected"
        return None

    def _save(self):
        self.runtime.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=".native-", suffix=".tmp", dir=self.runtime)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
                json.dump(self.data, out, ensure_ascii=False, sort_keys=True)
                out.write("\n")
                out.flush()
                os.fsync(out.fileno())
            replace_state_file(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    @property
    def alive(self):
        return self.server.alive

    def _uses_native_tools(self, role):
        # Keep the broker role list separate: Full does not change Continuity tool scopes.
        return role in self.permission_selection["native_roles"]

    def _check_saved_permissions(self, data):
        if "permission_selection" in data and data["permission_selection"] != self.permission_selection:
            raise ValueError("The desk's saved native permission selection differs. Preserve its roles and use the original selection or a fresh desk.")
        sessions = data["sessions"]
        if not isinstance(sessions, dict):
            raise ValueError("Saved native permissions cannot be verified.")
        if self.full_mode and "permission_selection" not in data and (sessions or data.get("creating")):
            raise ValueError("This older desk has not enrolled three native Full roles. Use its original build or a fresh dedicated desk; no saved roles were changed.")
        for role, row in sessions.items():
            access = row.get("access") if isinstance(row, dict) else None
            if role not in ROUTES or not isinstance(access, dict):
                raise ValueError("Saved native permissions cannot be verified; no native role was changed.")
            try:
                self._verify_permission_access(role, access.get("sandbox"), access.get("approval_policy"),
                                               access.get("approvals_reviewer"), access.get("permission_profile"),
                                               access.get("environment_selection"))
            except RuntimeError as exc:
                raise ValueError(f"Saved permission readback differs for {role}; preserve its sessions and use the original build or a fresh desk.") from exc

    def _check_native_permission_profile(self):
        # This newer optional RPC is mandatory for Full, not for compatible standard resumes.
        if not self.full_mode:
            return
        params = {"cwd": str(self.repo)}
        seen = set()
        matches = []
        for _ in range(20):
            try:
                page = self.server.request("permissionProfile/list", params, timeout=10)
                rows, cursor = page["data"], page.get("nextCursor")
            except (RuntimeError, OSError, KeyError, AttributeError, TypeError):
                break
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                break
            matches.extend(row.get("allowed") for row in rows if row.get("id") == self.permissions)
            if cursor is None:
                if len(matches) == 1 and matches[0] is True:
                    return
                break
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                break
            seen.add(cursor)
            params["cursor"] = cursor
        raise RuntimeError("The installed Codex host did not confirm the selected native permission profile. No native roles were started.")

    def _verify_permission_access(self, role, sandbox, policy, reviewer, profile, environment):
        granular = policy["granular"] if isinstance(policy, dict) and set(policy) == {"granular"} else None
        if (sandbox not in ("readOnly", "workspaceWrite", "externalSandbox", "dangerFullAccess")
                or reviewer not in ("user", "auto_review", "guardian_subagent")
                or (policy not in ("untrusted", "on-request", "never") and not (
                    isinstance(granular, dict) and {"mcp_elicitations", "rules", "sandbox_approval"} <= granular.keys()
                    and all(isinstance(value, bool) for value in granular.values())))):
            raise RuntimeError(f"Native permission readback is missing or unrecognized for {role}")
        if not self._uses_native_tools(role):
            if (sandbox, policy, reviewer) != ("readOnly", "on-request", "user") or profile == FULL_ACCESS_PROFILE:
                raise RuntimeError(f"Native permission readback mismatch for {role}")
            if self.full_mode and environment != "none":
                raise RuntimeError("Intake did not confirm no native environment in Full mode")
            return
        if self.permissions is not None and profile != self.permissions:
            raise RuntimeError(f"Selected native permission profile readback mismatch for {role}")
        if self.full_mode:
            if sandbox != "dangerFullAccess":
                raise RuntimeError(f"Full local filesystem access was not confirmed for {role}")
        elif sandbox == "dangerFullAccess" or profile == FULL_ACCESS_PROFILE:
            raise RuntimeError(f"Full local filesystem access was not selected for {role}")
        elif self.permissions in {":workspace", ":read-only"} and sandbox != {
            ":workspace": "workspaceWrite", ":read-only": "readOnly",
        }[self.permissions]:
            raise RuntimeError(f"Scoped native sandbox readback mismatch for {role}")

    def _config(self, role):
        effort = ROUTES[role]["effort"]
        if self._uses_native_tools(role):
            return {"model_reasoning_effort": effort}
        return {"model_reasoning_effort": effort, "web_search": "disabled",
                "features": {"shell_tool": False, "apps": False, "browser_use": False,
                             "computer_use": False, "hooks": False},
                "mcp_servers": {name: {"enabled": False} for name in sorted(self._mcp_names)}}

    def _configured_mcp_names(self):
        """Read server key names only; never persist or expose config values.

        Managed or other injected sources may add servers; this enumeration is
        not proof of the effective model-facing tool list.
        """
        home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
        names = set()
        for path in (home / "config.toml", self.repo / ".codex" / "config.toml"):
            if path.exists():
                with path.open("rb") as source:
                    servers = tomllib.load(source).get("mcp_servers", {})
                if not isinstance(servers, dict):
                    raise ValueError("Invalid MCP server configuration")
                names.update(servers.keys())
        return names

    def start(self, *, existing_only=False):
        if existing_only and set(self.sessions) != set(ROUTES):
            raise RuntimeError("Standby requires all four saved, distinct P1 role identities")
        if self.data.get("creating"):
            raise RuntimeError("An earlier thread creation is uncertain; reconcile before creating another")
        ids = set()
        legacy_roles = set()
        for role, saved in self.sessions.items():
            route = ROUTES.get(role, {})
            thread_id = saved.get("id") if isinstance(saved, dict) else None
            if not isinstance(thread_id, str) or not thread_id.strip() or thread_id in ids:
                raise RuntimeError("Saved native role IDs must be nonempty and distinct")
            ids.add(thread_id)
            saved_route = (saved.get("model"), saved.get("effort"))
            if (not route or saved.get("provider") != "openai"
                    or not self._same_path(saved.get("cwd"), self.repo)):
                raise RuntimeError(f"Saved native route differs from required route for {role}")
            if saved_route != (route["model"], route["effort"]):
                if self.guided:
                    raise RuntimeError(f"Existing {role} has a different route; refusing to repurpose native roles.")
                if saved_route == LEGACY_ROUTES[role]:
                    legacy_roles.add(role)
                elif saved_route != (route["model"], "xhigh"):
                    raise RuntimeError(f"Saved native route differs from required route for {role}")
        if legacy_roles and set(self.sessions) != set(ROUTES):
            raise RuntimeError("Legacy role migration requires all four saved identities")
        self._mcp_names = self._configured_mcp_names()
        flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
        version = subprocess.run([self.server.command, "--version"], cwd=str(self.repo),
                                 capture_output=True, text=True, encoding="utf-8", errors="replace",
                                 check=True, timeout=10, **flags).stdout.strip()
        if not re.fullmatch(r"codex-cli\s+\S+", version):
            raise RuntimeError("Could not identify the installed Codex version")
        self.server.start()
        project = self.server.request("project/read", {"projectId": self.project_id})["project"]
        if project.get("id") != self.project_id or not any(self._same_path(r.get("path"), self.repo) for r in project.get("roots", [])):
            raise RuntimeError("Codex project does not contain the exact repository root")
        if self.guided or self.full_mode:
            self._check_guided_host(project)
        self._check_native_permission_profile()
        available = {}
        cursor = None
        while True:
            page = self.server.request("model/list", {"modelProvider": "openai", "limit": 100, "cursor": cursor})
            for model in page.get("data", []):
                available[model.get("model")] = {v.get("reasoningEffort") for v in model.get("supportedReasoningEfforts", [])}
            cursor = page.get("nextCursor")
            if not cursor:
                break
        for role, route in ROUTES.items():
            if route["effort"] not in available.get(route["model"], set()):
                raise RuntimeError(f"Required model/effort unavailable for {role}")
        for role, route in ROUTES.items():
            params = {"cwd": str(self.repo), "model": route["model"], "modelProvider": "openai",
                      "config": self._config(role)}
            if self._uses_native_tools(role):
                if self.permissions is not None:
                    params["permissions"] = self.permissions
                if role == "continuity":
                    guidance = FULL_CONTINUITY_GUIDANCE
                elif role == "worker":
                    guidance = f"{WORKER_RUNTIME_GUIDANCE} {REPAIR_GUIDANCE}"
                    if self.operator:
                        guidance += (
                            " At each new or materially changed task, use ethos_read to read "
                            "repo/operator/LOAD.md and complete its orientation before acting."
                        )
                else:
                    guidance = (REPAIR_GUIDANCE + " When the Worker is unavailable, take on authorized repair work "
                                "and record the result for the Worker.")
                params["developerInstructions"] = guidance
            else:
                params.update(approvalPolicy="on-request", approvalsReviewer="user", sandbox="read-only")
            resume = role in self.sessions
            view = None
            if resume:
                params["threadId"] = self.sessions[role]["id"]
                response = self.server.request("thread/resume", params)
                access = self._validate(role, response)
                if role in legacy_roles and self._uses_native_tools(role):
                    self.views[role]["thread_id"] = params["threadId"]
                    view = self._restore_legacy_environment(role)
                    access["environment_selection"] = view["environment_selection"]
                elif not self._uses_native_tools(role):
                    self.views[role]["thread_id"] = params["threadId"]
                    if self.full_mode:
                        view = self.refresh(role)
                        if view["environment_selection"] != "none":
                            raise RuntimeError("Intake no-environment isolation changed during resume; no turns were submitted")
                    else:
                        view = self._restore_scoped_environment(role)
                    if view["environment_selection"] is not None:
                        access["environment_selection"] = view["environment_selection"]
            else:
                with self._lock:
                    self.data["creating"] = role
                    self._save()
                params.update(projectId=self.project_id, ephemeral=False,
                              allowProviderModelFallback=False, dynamicTools=tool_specs(role))
                if not self._uses_native_tools(role):
                    params["environments"] = []
                response = self.server.request("thread/start", params)
                thread = response.get("thread") or {}
                thread_id = thread.get("id")
                if not isinstance(thread_id, str) or not thread_id.strip() or thread_id in ids:
                    raise RuntimeError("Thread creation returned no distinct native ID; reconcile before retry")
                access = self._validate(role, response, thread_id=thread_id)
                ids.add(thread_id)
                self.sessions[role] = {"id": thread_id, "model": route["model"],
                                       "effort": route["effort"], "provider": "openai", "cwd": str(self.repo)}
                self.data["creating"] = None
            with self._lock:
                if view is not None and self.sessions[role].get("legacy_environment_reset") == "intent":
                    self.sessions[role]["legacy_environment_reset"] = "observed"
                self.sessions[role].update(model=response["model"], effort=route["effort"],
                                           reasoning_effort_readback=response.get("reasoningEffort"),
                                           codex_version=version, access=access)
                self._save()
            self.views[role]["thread_id"] = self.sessions[role]["id"]
            if not resume:
                self.server.request("thread/name/set", {"threadId": self.sessions[role]["id"], "name": "ETHOS " + role.title()})
            if view is None:
                view = self.refresh(role)
            if resume and view["active_turn"]:
                self._reattached_turns[role].add(view["active_turn"])
        return self.sessions

    def _restore_scoped_environment(self, role):
        """Remove a host-selected environment only with idle native readback."""
        view = self.refresh(role)
        saved = self.sessions[role]
        selection = view["environment_selection"]
        if selection == "none":
            if saved.pop("scoped_environment_reset", None) is not None:
                self._save()
            return view
        # Older host stubs may not expose environment data. Preserve their
        # existing behavior, but never claim that the selection was checked.
        if selection is None and saved.get("scoped_environment_reset") is None:
            return view
        if selection != "selected" or saved.get("scoped_environment_reset") is not None:
            raise RuntimeError(f"Restricted native environment selection is unverified for {role}; reconcile before resuming")
        if (view["status"] != "idle" or view["active_turn"] or view["approval_open"] is not False
                or self.recovered_requests[role] or self.open_requests[role]):
            raise SubmissionHeld(f"Native activity or approval holds the scoped environment update for {role}")
        saved["scoped_environment_reset"] = "intent"
        self._save()
        self.server.request("thread/settings/update", {"threadId": saved["id"], "environments": []})
        view = self.refresh(role)
        if view["environment_selection"] != "none":
            raise RuntimeError(f"Restricted native environment selection is unverified for {role}; reconcile before resuming")
        saved.pop("scoped_environment_reset")
        self._save()
        return view

    def _restore_legacy_environment(self, role):
        view = self.refresh(role)
        selection = view["environment_selection"]
        saved = self.sessions[role]
        reset = saved.get("legacy_environment_reset")
        if selection == "selected" or (reset == "acknowledged" and selection == "none"):
            return view
        if reset is not None or selection != "none":
            raise RuntimeError(f"Native environment selection is unverified for {role}; reconcile before resuming")
        if view["status"] != "idle" or view["active_turn"] or view["approval_open"] is not False:
            raise SubmissionHeld(f"Native activity or approval holds the legacy environment update for {role}")
        with self._lock:
            saved["legacy_environment_reset"] = "intent"
            self._save()
        self.server.request("thread/settings/update", {"threadId": saved["id"], "cwd": str(self.repo)})
        with self._lock:
            saved["legacy_environment_reset"] = "acknowledged"
            self._save()
        view = self.refresh(role)
        if view["environment_selection"] is None:
            raise RuntimeError(f"Native environment selection is unverified for {role}; reconcile before resuming")
        return view

    def _check_guided_host(self, project):
        # A profile or project may have changed since the model picker was opened.
        roots = project.get("roots")
        if (not isinstance(roots, list) or len(roots) != 1 or not isinstance(roots[0], dict)
                or not self._same_path(roots[0].get("path"), self.repo) or project.get("id") != self.project_id):
            raise RuntimeError("Guided enrollment needs the same single-folder Codex project.")
        account = self.server.request("account/read", {"refreshToken": False}, timeout=10).get("account")
        if not isinstance(account, dict) or account.get("type") != "chatgpt":
            raise RuntimeError("Guided enrollment requires the existing ChatGPT sign-in; no roles were created.")

    def _validate(self, role, response, *, thread_id=None):
        thread = response.get("thread") or {}
        route = ROUTES[role]
        expected_id = thread_id if thread_id is not None else self.sessions[role]["id"]
        reported_effort = response.get("reasoningEffort")
        if (thread.get("id") != expected_id or thread.get("projectId") != self.project_id
                or not self._same_path(response.get("cwd"), self.repo)
                or response.get("model") != route["model"] or response.get("modelProvider") != "openai"
                or reported_effort not in (None, route["effort"])):
            raise RuntimeError(f"Native route or project readback mismatch for {role}")
        sandbox = response.get("sandbox")
        sandbox_kind = sandbox.get("type") if isinstance(sandbox, dict) else None
        policy = response.get("approvalPolicy")
        reviewer = response.get("approvalsReviewer")
        profile = response.get("activePermissionProfile")
        profile_id = profile.get("id") if isinstance(profile, dict) else None
        selection = self._environment_selection(thread)
        if self.full_mode and role == "intake" and selection is None:
            # Some builds omit environments in the startup response but expose
            # them on a native read. The actual observation, not omission, proves isolation.
            read = self.server.request("thread/read", {"threadId": expected_id, "includeTurns": False}, timeout=10)
            observed = read.get("thread")
            if (not isinstance(observed, dict) or observed.get("id") != expected_id
                    or observed.get("projectId") != self.project_id
                    or not self._same_path(observed.get("cwd"), self.repo)):
                raise RuntimeError("Intake environment readback did not match its exact thread, project and desk")
            selection = self._environment_selection(observed)
        self._verify_permission_access(role, sandbox_kind, policy, reviewer, profile_id, selection)
        access = {"sandbox": sandbox_kind, "approval_policy": policy, "approvals_reviewer": reviewer}
        if isinstance(profile_id, str) and profile_id.strip():
            access["permission_profile"] = profile_id
        if selection is not None:
            access["environment_selection"] = selection
        return access

    def _consumed(self, role, item, turn_id):
        if item.get("type") != "userMessage" or not item.get("clientId") or not turn_id:
            return
        with self._lock:
            for receipt in self.receipts.values():
                if (receipt["role"] == role and receipt.get("submission_id") == item["clientId"]
                        and receipt["state"] != "refused" and receipt.get("turn_id") in (None, turn_id)):
                    if receipt["state"] == "consumed":
                        return
                    receipt.update(state="consumed", turn_id=turn_id)
                    self._save()
                    break

    def _save_requests(self, role):
        pending = dict(self.recovered_requests[role])
        pending.update({f"{self._connection}:{json.dumps(key)}": value
                        for key, value in self.open_requests[role].items()})
        if self._approval_flags[role] is not None:
            pending[f"{self._connection}:flags"] = self._approval_flags[role]
        with self._lock:
            requests = self.data.setdefault("pending_requests", {})
            if requests.get(role, {}) != pending:
                requests[role] = pending
                self._save()

    def approval_requests(self, role):
        requests = [{"id": key, **value, "unverified_after_restart": True}
                    for key, value in self.recovered_requests[role].items()]
        requests.extend({"id": f"{self._connection}:{json.dumps(key)}", **value}
                        for key, value in self.open_requests[role].items())
        flags = self._approval_flags[role]
        if flags is not None and not self.open_requests[role]:
            requests.append({"id": f"{self._connection}:flags", **flags})
        return requests

    def _observe_status(self, role, status):
        view = self.views[role]
        state = status.get("type", "unknown")
        flags = status.get("activeFlags", [] if state == "idle" else None)
        known_flags = isinstance(flags, list) and all(isinstance(flag, str) for flag in flags)
        blocked = known_flags and bool(set(flags) & {"waitingOnApproval", "waitingOnUserInput"})
        if blocked and self._approval_flags[role] is None:
            self._approval_flags[role] = {"opened_at": time.time(), "summary": "Native approval or user input pending"}
            self._save_requests(role)
        elif known_flags and state in ("idle", "active") and not blocked and self._approval_flags[role] is not None:
            self._approval_flags[role] = None
            self._save_requests(role)
        view["status"] = state
        if blocked or self.open_requests[role]:
            view["approval_open"] = True
        elif self.recovered_requests[role] or not known_flags or state not in ("idle", "active"):
            view["approval_open"] = None
        else:
            view["approval_open"] = False

    def turn_status(self, role, turn_id):
        return self._turn_status[role].get(turn_id)

    def completed_read_only_turn(self, role, turn_id, submission_id):
        """Affirmative native readback, not the model's summary or absence of a task."""
        if role != "worker" or role not in self.sessions or not turn_id or not submission_id:
            return False
        with self._role_locks[role]:
            thread_id = self.sessions[role]["id"]
            try:
                response = self.server.request(
                    "thread/read", {"threadId": thread_id, "includeTurns": True}, timeout=10)
                thread = response["thread"]
                if (thread.get("id") != thread_id or thread.get("projectId") != self.project_id
                        or not self._same_path(thread.get("cwd"), self.repo)):
                    return False
                turns = thread["turns"]
                if not turns or turns[-1].get("id") != turn_id or turns[-1].get("status") != "completed":
                    return False
                items = turns[-1].get("items")
                if (not isinstance(items, list) or not 1 <= len(items) <= 512
                        or not all(isinstance(item, dict) for item in items)
                        or any(value.get("nextCursor") is not None or value.get("truncated") is True
                               for value in (response, thread, turns[-1]))):
                    return False
                inputs = [item.get("clientId") for item in items if item.get("type") == "userMessage"]
                if inputs != [submission_id]:
                    return False
                read_tools = {"ethos_task", "ethos_read", "ethos_list", "ethos_hash",
                              "ethos_calendar_check", "ethos_peer_status", "ethos_peer_receipt"}
                return all(item.get("type") in ("userMessage", "agentMessage", "reasoning", "plan")
                           or (item.get("type") == "dynamicToolCall" and item.get("tool") in read_tools
                               and item.get("namespace") in (None, "")
                               and item.get("status") in ("completed", "failed"))
                           for item in items)
            except (AttributeError, KeyError, TypeError, ValueError, OSError, RuntimeError):
                return False

    def unverified_turns(self, role):
        return sorted(turn_id for turn_id in self._reattached_turns[role]
                      if self.turn_status(role, turn_id) not in ("completed", "failed")
                      and not self.owner_interrupted(role, turn_id))

    def note_owner_interrupt(self, role, thread_id, turn_id, *, acknowledged=True):
        if self.sessions.get(role, {}).get("id") == thread_id:
            self._reattached_turns[role].add(turn_id)
            if acknowledged:
                self._owner_interrupts[role].add(turn_id)
                self._settle_owner_interrupt(role, turn_id)

    def owner_interrupted(self, role, turn_id):
        return turn_id in self._owner_interrupts[role] and self.turn_status(role, turn_id) == "interrupted"

    def _settle_owner_interrupt(self, role, turn_id):
        if not self.owner_interrupted(role, turn_id):
            return
        with self._lock:
            pending = [receipt for receipt in self.receipts.values()
                       if receipt.get("role") == role and receipt.get("turn_id") == turn_id
                       and receipt.get("state") in ("started", "admitted-to-active-turn")]
            for receipt in pending:
                receipt["state"] = "interrupted"
            if pending:
                self._save()

    def interrupt(self, role, thread_id, turn_id, still_stopped):
        """Interrupt only the already observed turn in the enrolled thread."""
        with self._role_locks[role]:
            view = self.views[role]
            if (self.sessions[role]["id"] != thread_id or view["thread_id"] != thread_id
                    or view["active_turn"] != turn_id or not still_stopped()):
                return "skipped"
            try:
                self.server.request("turn/interrupt", {"threadId": thread_id, "turnId": turn_id}, timeout=2)
            except NativeRefusal:
                return "refused"
            except DeliveryUnknown:
                return "unknown"
            self.note_owner_interrupt(role, thread_id, turn_id)
            return "acknowledged"

    def restore_observations(self, role, prior):
        view = self.views[role]
        if prior.get("thread_id") != view["thread_id"]:
            return
        for turn_id in [prior.get("active_turn"), *prior.get("unverified_turns", [])]:
            if isinstance(turn_id, str) and turn_id:
                self._reattached_turns[role].add(turn_id)
        if prior.get("last_turn") == (view.get("last_turn") or {}):
            view["last_substantive_at"] = prior.get("last_substantive_at")

    def refresh(self, role):
        if role not in self.sessions:
            raise ValueError("Role has not been enrolled")
        with self._role_locks[role]:
            thread_id = self.sessions[role]["id"]
            thread = self.server.request("thread/read", {"threadId": thread_id, "includeTurns": True})["thread"]
            if thread.get("id") != thread_id or thread.get("projectId") != self.project_id or not self._same_path(thread.get("cwd"), self.repo):
                raise RuntimeError("Thread identity or location changed")
            view = self.views[role]
            view["environment_selection"] = self._environment_selection(thread)
            self._observe_status(role, thread.get("status") or {})
            turns = thread.get("turns")
            if not isinstance(turns, list):
                view.update(status="unknown", approval_open=None, active_turn=None, queue_id="unknown",
                            queue_supported=False, queue_receipt_key=None, last_turn_inputs=None)
                return dict(view)
            view["last_turn"] = {k: turns[-1].get(k) for k in ("id", "status")} if turns else None
            items = turns[-1].get("items") if turns else None
            view["last_turn_inputs"] = (tuple(item.get("clientId") for item in items if item.get("type") == "userMessage")
                                        if isinstance(items, list) else None)
            last = view["last_turn"] or {}
            view["failure_id"] = last.get("id") if last.get("status") == "failed" else None
            active = [turn for turn in turns if turn.get("status") == "inProgress"]
            view["active_turn"] = active[-1].get("id") if active else None
            for turn in turns:
                if turn.get("id"):
                    self._turn_status[role][turn["id"]] = turn.get("status")
                    self._settle_owner_interrupt(role, turn["id"])
                for item in turn.get("items", []):
                    self._consumed(role, item, turn.get("id"))
                    self._observe_tool_item(role, item)
            try:
                page = self.server.request("thread/queue/list", {"threadId": thread_id, "limit": 1})
            except NativeRefusal as exc:
                if isinstance(exc.error, dict) and exc.error.get("code") == -32601:
                    view.update(queue_id="unknown", queue_supported=False, queue_receipt_key=None)
                else:
                    raise
            else:
                queued = page.get("data")
                if not isinstance(queued, list):
                    view.update(queue_id="unknown", queue_supported=False, queue_receipt_key=None)
                    return dict(view)
                head = queued[0] if queued else None
                match = self._queue_receipt(role, head) if head else None
                view.update(queue_id=head["id"] if head else None,
                            queue_supported=not head or match is not None,
                            queue_receipt_key=match)
            return dict(view)

    def _queue_receipt(self, role, head):
        """Find only a receipt originally issued by this controller as input.

        Legacy queue-start records described the monitor's wake text rather
        than the queued input; they do not authenticate a queue head.
        """
        if not head:
            return None
        with self._lock:
            matches = [key for key, value in self.receipts.items()
                       if value.get("role") == role and value.get("identity_source") == "native-client-submit"
                       and value.get("queue_id") is None and value.get("submission_id") == head.get("clientUserMessageId")
                       and value.get("state") in ("intent", "accepted", "started", "unknown", "admitted-to-active-turn")
                       and value.get("queue_start_state") not in ("intent", "unknown", "started")]
        return matches[0] if len(matches) == 1 else None

    def submission_hold(self, role, *, queue_receipt_key=None):
        view = self.views[role]
        if self.full_mode and role == "intake" and view.get("environment_selection") != "none":
            return "Intake's no-environment isolation is unverified; no native turn was submitted"
        if self.recovered_requests[role]:
            return "An approval or user-input request from the previous monitor cannot be verified"
        if self.unverified_turns(role):
            return "An in-flight turn from the previous monitor has no verified outcome"
        if view["approval_open"] is not False or view["status"] not in ("idle", "active"):
            return "Native state or an approval/input request holds submission"
        if not view["queue_supported"]:
            return "Native queue head is unavailable or its provenance is unverified"
        if view["status"] == "active" and not view["active_turn"]:
            return "Active native turn ID is unavailable"
        if view["status"] == "idle" and view["active_turn"]:
            return "Native idle status conflicts with the active turn readback"
        with self._lock:
            if any(key != queue_receipt_key and receipt["role"] == role
                   and receipt["state"] in ("intent", "accepted", "started", "unknown", "admitted-to-active-turn")
                   for key, receipt in self.receipts.items()):
                return "A prior submission is unresolved"
        return None

    def submit(self, role, text, key, *, sender, queue_id=None, admit_check=None, require_idle=False):
        if role not in self.sessions or not all(isinstance(v, str) and v for v in (text, key, sender)):
            raise ValueError("Enrolled role, text, sender and stable key are required")
        fingerprint = hashlib.sha256(text.encode("utf-8")).hexdigest()
        with self._role_locks[role]:
            with self._lock:
                prior = self.receipts.get(key)
                if prior:
                    if (prior["role"], prior["sender"], prior["digest"], prior.get("queue_id")) != (role, sender, fingerprint, queue_id):
                        raise ValueError("Stable key already names a different submission")
                    return dict(prior)
            view = self.refresh(role)
            if require_idle and view["status"] != "idle":
                raise SubmissionHeld("Fresh monitor input requires a positively idle native role")
            tracked_key = view.get("queue_receipt_key") if queue_id is not None else None
            hold = self.submission_hold(role, queue_receipt_key=tracked_key)
            if hold:
                raise SubmissionHeld(hold)
            if queue_id is None and view["queue_id"] is not None:
                raise SubmissionHeld("Native queue head must be reconciled first")
            if queue_id is not None and (view["queue_id"] != queue_id or view["status"] != "idle"):
                raise SubmissionHeld("Queue head or idle status changed")
            submission_id = str(uuid4())
            if queue_id is not None:
                head = self.server.request("thread/queue/list", {"threadId": view["thread_id"], "limit": 1})["data"]
                if not head or head[0]["id"] != queue_id or self._queue_receipt(role, head[0]) != tracked_key or not tracked_key:
                    raise SubmissionHeld("Native queue head changed or lacks an authenticated original receipt")
                submission_id = head[0]["clientUserMessageId"]
                with self._lock:
                    receipt = self.receipts[tracked_key]
                    if receipt.get("queue_start_state") in ("intent", "unknown", "started"):
                        raise SubmissionHeld("The original queue start is already pending or uncertain")
                    receipt["queue_start_state"] = "intent"
                    receipt["native_queue_id"] = queue_id
                    self._save()
            else:
                receipt = {"role": role, "sender": sender, "digest": fingerprint, "queue_id": None,
                           "submission_id": submission_id, "turn_id": None, "state": "intent",
                           "method": "turn/steer" if view["status"] == "active" else "turn/start",
                           "identity_source": "native-client-submit"}
                with self._lock:
                    self.receipts[key] = receipt
                    self._save()
            if admit_check is not None and not admit_check():
                with self._lock:
                    if queue_id is not None:
                        receipt["queue_start_state"] = "refused"
                    else:
                        receipt["state"] = "refused"
                    self._save()
                return {**receipt, "state": "refused"}
            if queue_id is not None:
                method = "thread/queue/start"
                params = {"threadId": view["thread_id"], "queuedSubmissionId": queue_id}
            elif receipt["method"] == "turn/steer":
                method = "turn/steer"
                params = {"threadId": view["thread_id"], "expectedTurnId": view["active_turn"],
                          "clientUserMessageId": submission_id, "input": [text_input(text)]}
            else:
                method = "turn/start"
                params = {"threadId": view["thread_id"], "clientUserMessageId": submission_id,
                          "input": [text_input(text)], "model": self.sessions[role]["model"],
                           "effort": self.sessions[role]["effort"]}
                if not self._uses_native_tools(role):
                    params["environments"] = []
            try:
                result = self.server.request(method, params)
            except (DeliveryUnknown, NativeRefusal) as exc:
                # A protocol-level request rejection precedes method execution.
                # An application error or lost response can still be ambiguous.
                definite = (isinstance(exc, NativeRefusal) and isinstance(exc.error, dict)
                            and exc.error.get("code") in (-32600, -32601, -32602))
                outcome = "denied" if definite else "unknown"
                with self._lock:
                    if queue_id is None or not definite:
                        receipt["state"] = outcome
                    if queue_id is not None:
                        receipt["queue_start_state"] = outcome
                    self._save()
                return {**receipt, "state": outcome}
            if method == "turn/steer":
                turn_id = result.get("turnId")
                state = "admitted-to-active-turn" if turn_id == view["active_turn"] else "unknown"
            else:
                turn = result.get("turn") or {}
                turn_id = turn.get("id")
                state = "started" if turn_id and turn.get("status") == "inProgress" else "unknown"
            with self._lock:
                receipt.update(state=state, turn_id=turn_id)
                if queue_id is not None:
                    receipt["queue_start_state"] = state
                self._save()
            return dict(receipt)

    def events(self, timeout=.3):
        try:
            first = self.server.events.get(timeout=timeout)
        except queue.Empty:
            self._refresh_completed()
            return []
        pending = [first]
        while True:
            try:
                pending.append(self.server.events.get_nowait())
            except queue.Empty:
                break
        emitted = []
        for event in pending:
            method = event.get("method")
            params = event.get("params") or {}
            role = next((name for name, session in self.sessions.items() if session["id"] == params.get("threadId")), None)
            if not role:
                continue
            view = self.views[role]
            turn = params.get("turn") or {}
            turn_id = params.get("turnId") or turn.get("id")
            if method == "item/tool/call":
                try:
                    if self.recovered_requests[role] or self.unverified_turns(role):
                        raise SubmissionHeld("A previous native request or turn is unresolved")
                    if self.open_requests[role] or self._approval_flags[role] is not None:
                        raise SubmissionHeld("A native approval or user-input request is pending")
                    if self.turn_status(role, turn_id) in ("completed", "failed", "interrupted"):
                        raise SubmissionHeld("The native turn for this tool request has already ended")
                    value = self.tools(role, params["tool"], params.get("arguments"))
                    result = dynamic_result(json.dumps(value, ensure_ascii=False))
                except Exception as exc:
                    result = dynamic_result(f"{type(exc).__name__}: {exc}", success=False)
                self.server.respond(event["id"], result)
            elif "id" in event and method:
                if event["id"] not in self.open_requests[role]:
                    self.open_requests[role][event["id"]] = {"opened_at": time.time(), "summary": method}
                    self._save_requests(role)
                view["approval_open"] = True
            elif method == "serverRequest/resolved":
                if self.open_requests[role].pop(params.get("requestId"), None) is not None:
                    self._save_requests(role)
                # Re-read flags before admitting further input.
                view["approval_open"] = None
                self._completion_refresh.add(role)
            elif method == "thread/status/changed":
                self._observe_status(role, params.get("status") or {})
            elif method == "turn/started":
                if turn_id:
                    self._turn_status[role][turn_id] = "inProgress"
                view.update(status="active", active_turn=turn_id, last_turn_inputs=None,
                            last_turn={"id": turn_id, "status": "inProgress"})
            elif method == "turn/completed":
                completed_status = turn.get("status")
                if turn_id:
                    self._turn_status[role][turn_id] = completed_status
                    self._settle_owner_interrupt(role, turn_id)
                view.update(status="unknown", active_turn=None, approval_open=None, last_turn_inputs=None,
                            last_turn={"id": turn_id, "status": completed_status})
                if completed_status == "failed":
                    view["failure_id"] = turn_id
                elif completed_status == "completed":
                    view["failure_id"] = None
                self._completion_refresh.add(role)
            elif method == "item/completed":
                item = params.get("item") or {}
                self._consumed(role, item, turn_id)
                if item.get("type") not in ("reasoning", "hookPrompt"):
                    view["last_substantive_at"] = time.time()
                self._observe_tool_item(role, item)
            emitted.append((method, role, turn_id))
        self._refresh_completed()
        return emitted

    def _observe_tool_item(self, role, item):
        if (item.get("type") in ("dynamicToolCall", "mcpToolCall", "commandExecution", "fileChange")
                and item.get("id") and item.get("status") in (None, "completed", "failed", "declined")):
            self._tool_items[role].add(item["id"])
            self.views[role]["completed_tool_count"] = len(self._tool_items[role])

    def _refresh_completed(self):
        if not self._completion_refresh or time.monotonic() < self._next_completion_refresh:
            return
        self._next_completion_refresh = time.monotonic() + 1.0
        for role in tuple(self._completion_refresh):
            view = self.refresh(role)
            if view["status"] == "idle" or (view["status"] == "active" and view["active_turn"]):
                self._completion_refresh.discard(role)

    def close(self):
        self.server.close()
