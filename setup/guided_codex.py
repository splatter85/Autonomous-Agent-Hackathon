"""Guided Codex adapter. Discovery is read-only; preparation never creates native sessions or signs Run."""
from __future__ import annotations
import argparse
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import uuid

BUNDLE = Path(__file__).resolve().parents[1]
PROJECT = BUNDLE / "codex"
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))
# Resolve the vendored module by filename: the Hermes root has a different 'tools' tree.
def _sibling(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # required by postponed annotations used by dataclasses
    spec.loader.exec_module(mod)
    return mod

from ethos.codex import AppServer
from ethos import guided_routes
judge = _sibling("agent_desk_codex_judge_setup", PROJECT/"tools/judge_setup.py")
native = _sibling("agent_desk_guided_native", PROJECT/"tools/guided_native.py")


def existing_activity(*, allow_managed_mailbox=False):
    # Do not browse messages or personal desk content. Only file existence in this dedicated bundle.
    home, desk = judge.JUDGE_HOME, judge.RUNTIME
    judge.judge_paths()
    if (home / "evaluation").exists() or ((home / "mailpit.db").exists()
            and not (allow_managed_mailbox and judge.has_guided_mailpit())):
        return True
    if any((desk / name).exists() for name in
           ("native-roles.json", "current-objectives.json", "monitor.owner", "monitor-status.json", "monitor-events.jsonl")):
        return True
    for name in ("inbox", "desk-drop", "originals", "no-work", "output", "work-orders", "review-pile", "owner-input"):
        path = guided_routes.ordinary(desk/name)
        if path.is_dir() and next(path.iterdir(), None) is not None:
            return True
    return False


def discover():
    data = {"executable": None, "version": None, "signed_in": None, "models": {}, "project_id": None,
            "project_root": str(PROJECT), "issues": [], "saved_choices": None}
    issues = data["issues"]
    try:
        data["saved_choices"] = guided_routes.read(PROJECT)
        exe, version = native.find_cli()
    except (OSError, ValueError) as exc:
        issues.append(str(exc) if isinstance(exc, ValueError) else "Could not read this Codex setup folder.")
        return data
    data.update(executable=exe, version=version)
    server = AppServer(exe, PROJECT)
    try:
        server.start()
        account = server.request("account/read", {"refreshToken": False}, timeout=10).get("account")
        data["signed_in"] = isinstance(account, dict) and account.get("type") == "chatgpt"
        if not data["signed_in"]:
            issues.append("Open Codex Desktop and sign in there with ChatGPT, then retry. The installer never asks for a key.")
            return data
        rows = native.native_rows(server, "model/list", {"modelProvider": "openai", "limit": 100})
        catalog = {}
        for row in rows:
            mid = row.get("model")
            if row.get("hidden") is True or not isinstance(mid, str) or not mid:
                continue
            efforts = row.get("supportedReasoningEfforts")
            if not isinstance(efforts, list):
                continue
            values = [v["reasoningEffort"] for v in efforts if isinstance(v, dict) and isinstance(v.get("reasoningEffort"), str)]
            if values:
                catalog[mid] = list(dict.fromkeys(values))
        data["models"] = catalog
        if not catalog:
            issues.append("No selectable model/thinking pairs were returned by the signed-in Codex app. Refresh after checking its model access.")
        projects = [p for p in native.native_rows(server, "project/list", {}) if native.project_matches(p, PROJECT)]
        if len(projects) == 1 and len(projects[0]["roots"]) == 1 and isinstance(projects[0].get("id"), str) and projects[0]["id"].strip():
            pid = projects[0]["id"]
            row = server.request("project/read", {"projectId": pid}, timeout=10).get("project")
            if native.project_matches(row, PROJECT) and len(row["roots"]) == 1 and row.get("id") == pid:
                data["project_id"] = pid
        if not data["project_id"]:
            issues.append(f"Open this exact folder as one local project in Codex Desktop, then retry: {PROJECT}")
    except (ValueError, RuntimeError, OSError, KeyError, TypeError, AttributeError):
        # Raw RPC errors can contain local paths/account context. Never export them into UI/logs.
        issues.append("Codex Desktop did not confirm its native data. Open the exact project in the signed-in app and retry. No session or job was started.")
    finally:
        server.close()
    return data


def register_project_folder():
    """Register just this local folder via native project/create. No private files, role sessions or auth writes."""
    if not PROJECT.is_dir() or PROJECT.resolve() != PROJECT:
        raise ValueError("Extract to a normal local folder before registering a Codex project.")
    exe, _ = native.find_cli()
    server = AppServer(exe, PROJECT)
    def matches():
        return [row for row in native.native_rows(server, "project/list", {}) if native.project_matches(row, PROJECT)]
    try:
        server.start()
        account = server.request("account/read", {"refreshToken": False}, timeout=10).get("account")
        if not isinstance(account, dict) or account.get("type") != "chatgpt":
            raise ValueError("Sign in to Codex Desktop before registering this project.")
        rows = matches()
        if len(rows) > 1 or any(len(row["roots"]) != 1 for row in rows):
            raise ValueError("Multiple or shared projects contain this path. Select one dedicated single-folder project in Codex Desktop.")
        if rows:
            candidate = rows[0]
        else:
            key = uuid.uuid5(uuid.NAMESPACE_URL, "agent-desk:codex:" + os.path.normcase(os.path.normpath(str(PROJECT))))
            try:
                candidate = server.request("project/create", {"idempotencyKey": str(key), "name": "Agent Desk (Codex)",
                                           "roots":[{"path": str(PROJECT)}]}, timeout=10).get("project")
            except (RuntimeError, OSError):
                recovered = discover()  # Lost acknowledgment (or unsupported API): look up, never resend here.
                if recovered["project_id"]:
                    return recovered["project_id"]
                raise ValueError(f"Native registration was not confirmed. Open {PROJECT} in Codex Desktop then choose Check again.") from None
        if not native.project_matches(candidate, PROJECT) or len(candidate["roots"]) != 1 or not isinstance(candidate.get("id"), str) or not candidate["id"].strip():
            raise ValueError("Codex did not confirm project registration. Check again in Desktop.")
        pid = candidate["id"]
        rows = matches()
        read = server.request("project/read", {"projectId":pid}, timeout=10).get("project")
        if (len(rows) != 1 or rows[0].get("id") != pid or len(rows[0]["roots"]) != 1
                or not native.project_matches(read, PROJECT) or len(read["roots"]) != 1 or read.get("id") != pid):
            raise ValueError("Codex has not confirmed one exact registered project. Check again in Desktop.")
        return pid
    except (OSError, RuntimeError, KeyError, TypeError, AttributeError):
        raise ValueError(f"Native project registration was not confirmed. Open {PROJECT} in Codex Desktop and check again.") from None
    finally:
        server.close()


def open_project_folder(*, register=True):
    """Explicit user action. Official CLI opens a path; read access might still need Desktop confirmation."""
    exe, _ = native.find_cli()
    if not PROJECT.is_dir():
        raise ValueError("The extracted Codex folder is missing. Extract the whole package first.")
    help_result = subprocess.run([exe, "app", "--help"], cwd=PROJECT, capture_output=True, encoding="utf8",
                                 errors="replace", timeout=10, **native.hidden())
    if help_result.returncode or "[PATH]" not in help_result.stdout:
        raise ValueError(f"This CLI cannot open a project automatically. In Codex Desktop choose Open Folder: {PROJECT}")
    # CLI documents opening its installer if Desktop is missing; here require an installed Desktop.
    if os.name == "nt" and not native.appx_executables():
        raise ValueError(f"Codex Desktop registration wasn't confirmed. Open Codex yourself and choose Open Folder: {PROJECT}")
    notice = ""
    if register:
        try:
            register_project_folder()
            notice = "Native project registration confirmed. "
        except ValueError as exc:
            notice = str(exc) + " "
    subprocess.Popen([exe, "app", str(PROJECT)], cwd=PROJECT, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **native.hidden())
    return notice + f"Asked Codex Desktop to open {PROJECT}. Keep it open, accept any local project confirmation, then retry."


def _write_prompt(text):
    path = guided_routes.ordinary(judge.JUDGE_HOME / "guided-prompt.txt")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    return str(path)


def _note(probe, choices, ready, permission=None, ports=None):
    if not ready:
        return ("Help me finish the Agent Desk guided setup. Open " + str(PROJECT) +
            " as the exact local project in my existing signed-in Codex Desktop. "
            "Use the top-level Setup.cmd, refresh Codex, and keep my selected routes only if confirmed by model/list. "
            "Do not invent a project ID, copy credentials, install a substitute CLI, use my existing desks or "
            "start any real work. Fix this prerequisite first:\n" + "\n".join(probe["issues"]))
    route_text = "\n".join(f'  {r}: {choices[r]["model"]}, {choices[r]["reasoning"]}' for r in guided_routes.ROLES)
    from guided_runtime import powershell_python

    interpreter = powershell_python()
    permission_note = f"The owner mentioned {permission!r}; confirm it and its scope before use." if permission else (
        "If I explicitly choose Full, Worker, Director and Continuity use the native Full profile and Intake stays scoped. Never grant Full as an unapproved fallback.")
    return (f"Run the synthetic Agent Desk sample in the native Codex project for this folder only:\n{PROJECT}\n"
            f"Verified project ID: {probe['project_id']!r}. The existing sign-in belongs to this Windows user. "
            "Never request/copy credentials or change CODEX_HOME/desktop settings.\n"
            f"Use GUIDED.md and README.md in this folder. The saved model plan used by native enrollment is:\n{route_text}\n"
            f"For Python module and script commands, use the verified PowerShell interpreter expression {interpreter}.\n"
            "Setup alone has NOT started any session, Desk work, or Viewer. "
            f"Keep Codex Desktop open. This desk's isolated background Mailpit (@agentware.test) is already running "
            f"at http://127.0.0.1:{ports['http']} with SMTP port {ports['smtp']}. "
            "Pass these exact ports to the sample and collector commands. Show each role's effective native permissions and get my approval. "
            f"{permission_note} Invoke {interpreter} -B -m tools.judge_setup with --check or --start and the exact project ID, then verify all four distinct sessions, "
            "selected route and permission readbacks from this monitor. If reasoning readback is missing, report it as unconfirmed. "
            "Stop on any safety or route mismatch. Never reuse another desk. Wait for my separate signed Run authorization "
            "before seeding one finite synthetic receiving task. If any run, roles, fixture or receipt already exists, preserve it and stop. "
            "Verify the saved receiving report and exactly one threaded sandbox reply, then use the documented signed shutdown. "
            "Wait for the monitor and collector to close before using Setup.cmd --stop-mailpit. "
            "Report what actually worked; do not simulate or resend after uncertainty.\n")


def prepare(choices, permissions_profile=None, progress=None):
    """Verify the native project and choices, then prepare one idle desk and its mailbox."""
    result = {"ready": False, "stage": "prerequisite", "issues": [], "message": "", "prompt_path": None,
              "project_root": str(PROJECT), "project_id": None, "enrolled": False, "started": False, "prompt": ""}
    def finish(msg, issues, prompt=None):
        result.update(message=msg, issues=list(issues))
        if prompt is not None:
            result.update(prompt=prompt, prompt_path=_write_prompt(prompt))
        return result
    try:
        if existing_activity(allow_managed_mailbox=True):
            result["stage"] = "existing_desk"
            return finish("Existing Codex work or state found. Nothing was changed. Use its standby/recovery guide, or extract a fresh package.", [])
        if permissions_profile is not None and (not isinstance(permissions_profile, str)
                or not re.fullmatch(r"[:a-zA-Z0-9][a-zA-Z0-9:_-]{0,63}", permissions_profile)):
            raise ValueError("Invalid permissions profile. Choose it later in Codex Desktop.")
        prior = guided_routes.read(PROJECT)
        if prior is not None and prior != choices:
            raise ValueError("This desk already has a saved model plan. Use its choices or a fresh folder.")
        probe = discover()
        result["project_id"] = probe["project_id"]
        if probe["issues"]:
            return finish(probe["issues"][0], probe["issues"], _note(probe, choices, False))
        guided_routes.validate(choices, probe["models"])
        mailpit = _sibling("agent_desk_guided_mailpit", BUNDLE/"setup/guided_mailpit.py")
        try:
            executable = mailpit.ensure_mailpit(progress=progress)
        except mailpit.MailpitError as exc:
            why = str(exc)
            return finish(why, [why], _note({"issues":[why]}, choices, False))
        if existing_activity(allow_managed_mailbox=True):
            result["stage"] = "existing_desk"
            return finish("The desk changed during setup. Its work was preserved; do not rerun enrollment.", [])
        judge.setup(executable=probe["executable"], quiet=True)
        ports = judge.ensure_guided_mailpit(_verified=(mailpit, executable))
        try:
            judge.check_mailpit(ports["http"], ports["smtp"])
        except (OSError, ValueError, http.client.HTTPException) as exc:
            raise ValueError(f"Could not verify this desk's empty local Mailpit. {exc}") from exc
        guided_routes.save(PROJECT, choices)
        prompt = _note(probe, choices, True, permissions_profile, ports)
        path = _write_prompt(prompt)
        result.update(ready=True, stage="ready_to_hand_off",
                      message="Codex and its local mailbox are ready. Open the handoff in this project to enroll the four roles.",
                      prompt=prompt, prompt_path=path, mailpit_http=f"http://127.0.0.1:{ports['http']}",
                      mailpit_http_port=ports["http"], smtp_port=ports["smtp"])
        return result
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        msg = str(exc) if isinstance(exc, ValueError) else "Could not prepare the local Codex desk. Check folder write access and try again; no work was started."
        result.update(message=msg, issues=[msg])
        return result


def saved_enrollment(project_id):
    """Read the enrolled identity before offering a standby restart."""
    judge.judge_paths()
    path = guided_routes.ordinary(judge.RUNTIME / "native-roles.json")
    if not path.is_file():
        return None
    data = json.loads(path.read_bytes())
    if (not isinstance(data, dict) or data.get("version") != 1 or not project_id
            or data.get("project_id") != project_id or data.get("repo") is None
            or Path(data["repo"]) != PROJECT or guided_routes.read(PROJECT) is None):
        raise ValueError("The saved enrollment does not match this guided Codex project.")
    sessions = data.get("sessions") or {}
    if (set(sessions) != set(guided_routes.ROLES) or data.get("creating")
            or not all(isinstance(row, dict) and isinstance(row.get("id"), str) and row["id"].strip()
                       for row in sessions.values()) or len({row["id"] for row in sessions.values()}) != 4):
        raise ValueError("This desk has an incomplete enrollment. Inspect its native receipts before recovery.")
    profile = (data.get("permission_selection") or {}).get("profile")
    if not isinstance(profile, str) or not profile.strip():
        raise ValueError("This earlier desk needs its original explicit permission profile and standby guide.")
    return profile


def reopen(project_id, permissions):
    """Reattach the existing monitor in standby and restore its local collector."""
    from ethos.runtime import monitor_running, read_json
    from guided_runtime import console_python

    if not permissions or saved_enrollment(project_id) != permissions:
        raise ValueError("Confirm the permission profile saved with these roles.")
    key, _ = judge.judge_paths()
    judge.OwnerAuthority(judge.RUNTIME, key)
    executable, _ = native.find_cli()
    judge.check_project(executable, project_id)
    def spawn(module, args, logname):
        logpath = guided_routes.ordinary(judge.JUDGE_HOME / logname)
        with logpath.open("ab") as log:
            return subprocess.Popen([str(console_python()), "-B", "-m", module, *args],
                                    cwd=PROJECT, stdin=subprocess.DEVNULL, stdout=log,
                                    stderr=subprocess.STDOUT, **native.hidden())

    # Concurrent wizard and CLI clicks must not start competing child processes.
    with judge._lock(judge.RUNTIME, "guided-reopen.lock"):
        if monitor_running(judge.RUNTIME):
            observed = read_json(judge.RUNTIME / "monitor-status.json", {}) or {}
            if observed.get("phase") != "running":
                raise ValueError("A monitor owns this desk and has not reported ready. Check its status.")
            if not observed.get("standby") or not observed.get("explicit_run_required"):
                return "A monitor is already running. Its current work and collector state were preserved."
        ports = judge.ensure_guided_mailpit()
        common = ["--runtime", str(judge.RUNTIME)]
        if not monitor_running(judge.RUNTIME):
            status_path = judge.RUNTIME / "monitor-status.json"
            previous = (read_json(status_path, {}) or {}).get("monitor_instance")
            child = spawn("ethos", [*common, "--owner-key", str(key), "serve",
                          "--codex", executable, "--permissions", permissions, "--project", project_id,
                          "--smtp-port", str(ports["smtp"]), "--operator", "--standby"], "standby.log")
            deadline = time.monotonic() + 45
            while child.poll() is None and time.monotonic() < deadline:
                state = read_json(status_path, {}) or {}
                if (state.get("monitor_instance") and state["monitor_instance"] != previous
                        and state.get("pid") == child.pid and state.get("standby") is True and state.get("phase") == "running"
                        and monitor_running(judge.RUNTIME)):
                    break
                time.sleep(0.2)
            else:
                raise ValueError("Standby has not confirmed a new running monitor. Check standby.log and status.")
        def collector_running():
            try:
                with judge._lock(judge.RUNTIME, "inbox-watch.lock"):
                    return False
            except (PermissionError, BlockingIOError):
                return True
        if not collector_running():
            child = spawn("ethos.inbox", ["watch", *common, "--mailpit-url",
                          f"http://127.0.0.1:{ports['http']}"], "collector.log")
            deadline = time.monotonic() + 8
            while child.poll() is None and time.monotonic() < deadline:
                if collector_running():
                    break
                time.sleep(0.1)
            else:
                raise ValueError("Check collector.log. The collector has not confirmed ownership of this desk.")
    return "The dedicated mailbox, monitor and collector are running. Existing owner controls apply."


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("discover"); sub.add_parser("open")
    form = sub.add_parser("prepare"); form.add_argument("--choices", type=Path, required=True)
    standby = sub.add_parser("reopen"); standby.add_argument("--permissions", required=True)
    args = p.parse_args(argv)
    if args.command == "discover":
        res = discover()
    elif args.command == "reopen":
        try:
            print(reopen(discover()["project_id"], args.permissions)); return 0
        except (OSError, RuntimeError, ValueError) as exc:
            p.exit(2, f"Codex standby: {exc}\\n")
    elif args.command == "open":
        print(open_project_folder()); return 0
    else:
        with args.choices.open("rb") as f:
            raw = f.read(8193)
        if len(raw)>8192:
            p.error("choices file exceeds 8 KiB")
        res = prepare(json.loads(raw))
    print(json.dumps(res, indent=2))
    return 2 if res["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
