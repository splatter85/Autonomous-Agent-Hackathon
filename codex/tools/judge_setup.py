"""Prepare the local judge desk and optionally run its native ETHOS monitor."""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

from tools.guided_native import native_rows, project_matches
from ethos.codex import AppServer
from ethos.inbox import _lock, prepare
from ethos.owner import OwnerAuthority
from ethos.roles import FULL_ACCESS_PROFILE, ROUTES
from ethos.runtime import Desk, _monitor_lock, monitor_running
from ethos.state import ObjectiveStore, replace_state_file


ROOT = Path(__file__).resolve().parents[1]
JUDGE_HOME = ROOT / ".agentware" / "judge-sample"
RUNTIME = JUDGE_HOME / "desk"
MAIL_PIT_RECORD_FILE = "mailpit-process.json"
MAILPIT_DEFAULTS = {"http": 28025, "smtp": 21125}
MAILPIT_RECIPIENTS = r"@agentware\.test$"
BACKGROUND_MAILPIT = "guided-background"
OBJECTIVE = (
    "Complete the synthetic receiving email using the owner-approved records "
    "runtime/records/p3-judge-sample-email-purchase-order.json and "
    "runtime/records/p3-judge-sample-email-dock-count.json. Verify the saved JSON "
    "and reply in the original thread."
)


def judge_paths():
    key = JUDGE_HOME / "owner.key"
    verifier = RUNTIME / OwnerAuthority.VERIFIER
    paths = (ROOT / ".agentware", JUDGE_HOME, RUNTIME, key, verifier,
             JUDGE_HOME / "judge-prompt.txt", JUDGE_HOME / "mailpit.db", JUDGE_HOME / MAIL_PIT_RECORD_FILE,
             JUDGE_HOME / "mailpit.db-wal", JUDGE_HOME / "mailpit.db-shm", JUDGE_HOME / "mailpit.log",
             JUDGE_HOME / "guided-models.json",
             *(RUNTIME / name for name in ("desk-drop", "inbox", "originals", "no-work", "work-orders",
                                           "review-pile", "records", "records/inbox-replies",
                                           "records/judge-mailpit.lock", "records/inbox-watch.lock",
                                           "records/inbox.lock", "output", "notes",
                                           "owner-input", "monitor.owner", "monitor-status.json",
                                           "monitor-events.jsonl", "monitor.json", "native-roles.json",
                                           "current-objectives.json", "current-objectives.lock")))
    if any(path.is_symlink() or getattr(path, "is_junction", lambda: False)() or path.resolve() != path
           for path in paths):
        raise ValueError("judge workspace check. Use a local checkout with ordinary judge desk paths.")
    return key, verifier


def find_codex():
    from tools.guided_native import find_cli
    executable, version = find_cli()
    print(f"Python {sys.version.split()[0]} and native Codex CLI {version} detected.", flush=True)
    return executable


def setup(executable=None, *, quiet=False):
    executable = executable or find_codex()
    key, verifier = judge_paths()
    JUDGE_HOME.mkdir(parents=True, exist_ok=True)
    if key.exists() or verifier.exists():
        try:
            authority = OwnerAuthority(RUNTIME, key)
        except ValueError as error:
            raise ValueError("owner capability check. Restore the matching key and verifier or use a fresh checkout.") from error
    else:
        authority = OwnerAuthority.initialize(RUNTIME, key)
    prepare(RUNTIME)
    if not quiet:
        print(f"Judge desk prepared at {RUNTIME}", flush=True)
    return executable, authority


def check_project(executable, project_id):
    server = AppServer(executable, ROOT)
    try:
        server.start()
        result = server.request("project/read", {"projectId": project_id})
        project = result.get("project") if isinstance(result, dict) else None
        if not project_matches(project, ROOT) or project.get("id") != project_id:
            raise ValueError("Project ID and exact checkout root do not match.")
    finally:
        server.close()


def desktop_route(executable, project_id):
    from ethos.guided_routes import apply
    apply(ROOT, RUNTIME, ROUTES)
    server = AppServer(executable, ROOT)
    try:
        server.start()
        account = server.request("account/read", {}, timeout=8).get("account")
        if not isinstance(account, dict) or account.get("type") != "chatgpt":
            raise ValueError("Open Codex Desktop, sign in with ChatGPT, and keep the app running.")
        if not project_id:
            projects = [p for p in native_rows(server, "project/list", {}, max_pages=21, timeout=8) if project_matches(p, ROOT)]
            if len(projects) != 1:
                raise ValueError("Open the exact checkout folder as one local project in Codex Desktop.")
            project_id = projects[0].get("id")
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("Select the native project ID for the exact checkout in Codex Desktop.")
        project = server.request("project/read", {"projectId": project_id}, timeout=8).get("project")
        if not project_matches(project, ROOT) or project.get("id") != project_id:
            raise ValueError("Select the native project ID for the exact checkout in Codex Desktop.")
        wanted = {(route["model"], route["effort"]) for route in ROUTES.values()}
        for model in native_rows(server, "model/list", {"modelProvider": "openai", "limit": 100}, max_pages=21, timeout=8):
            wanted.difference_update((model.get("model"), effort.get("reasoningEffort"))
                                     for effort in model.get("supportedReasoningEfforts", []))
            if not wanted:
                return project_id
        raise ValueError("The signed-in Codex profile must offer the model and effort listed in AGENT.md.")
    finally:
        server.close()


def _guided_mailpit():
    module = ROOT.parent / "setup" / "guided_mailpit.py"
    if not module.is_file():
        raise ValueError("Open Start Agent Desk Setup.cmd in the top-level guided package to repair portable Mailpit.")
    spec = importlib.util.spec_from_file_location("agent_desk_verified_mailpit", module)
    helper = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = helper
    spec.loader.exec_module(helper)
    return helper


def _configured_guided():
    return (JUDGE_HOME / "guided-models.json").is_file()


def mailpit_executable():
    if _configured_guided():
        # Guided setup pins and caches the executable once. Startup never downloads.
        path = _guided_mailpit().cached_mailpit()
        if not path:
            raise ValueError("Verified Mailpit not found. Reopen the top-level Setup.cmd to repair it; no desk was started.")
        return str(path)
    configured = os.environ.get("AGENTWARE_MAILPIT_EXE")
    local = ROOT / "mailpit.exe"
    found = shutil.which(configured or (str(local) if local.is_file() else "mailpit.exe"))
    if not found or Path(found).suffix.casefold() != ".exe":
        raise ValueError("Mailpit discovery. Put Mailpit 1.34.0 mailpit.exe beside Setup.cmd or on PATH.")
    return found


def _desk_tag():
    info = RUNTIME.stat()
    identity = (f"{os.path.normcase(str(RUNTIME.resolve()))}|{info.st_dev}|{info.st_ino}|"
                f"{getattr(info, 'st_birthtime_ns', '')}")
    return hashlib.sha256(identity.encode()).hexdigest()


def note_mailpit(pid, http_port, smtp_port):
    from tools.guided_native import process_started
    started = process_started(pid)
    if started is None:
        raise ValueError("Could not establish the exact Mailpit process identity.")
    receipt = {"pid":pid, "started":started, "desk":_desk_tag(), "http":http_port, "smtp":smtp_port}
    _publish_mailpit(receipt)


def _publish_mailpit(receipt):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=JUDGE_HOME, delete=False) as out:
        staging = Path(out.name)
        try:
            json.dump(receipt, out)
            out.flush()
            os.fsync(out.fileno())
            out.close()
            replace_state_file(staging, JUDGE_HOME / MAIL_PIT_RECORD_FILE)
        finally:
            staging.unlink(missing_ok=True)


def _read_mailpit_receipt():
    judge_paths()
    path = JUDGE_HOME / MAIL_PIT_RECORD_FILE
    try:
        with path.open("rb") as f:
            raw = f.read(1025)
    except FileNotFoundError:
        return None
    try:
        data = json.loads(raw)
        if (len(raw) > 1024 or not isinstance(data, dict)
                or data.get("mode") not in (None, BACKGROUND_MAILPIT)
                or data["desk"] != _desk_tag()
                or any(type(data[k]) is not int or data[k] <= 0 for k in ("pid", "started"))
                or any(type(data[k]) is not int or not 1 <= data[k] <= 65535 for k in ("http", "smtp"))
                or data["http"] == data["smtp"]):
            raise ValueError("invalid Mailpit receipt")
        return data
    except (ValueError, KeyError, TypeError):
        raise ValueError("Dedicated Mailpit receipt does not match this exact desk. Preserve the receipt and use the recovery guide.") from None


def mailpit_ports():
    """Read the pinned endpoints, falling back to the original standalone defaults."""
    record = _read_mailpit_receipt()
    return {name: (record or MAILPIT_DEFAULTS)[name] for name in MAILPIT_DEFAULTS}


def has_guided_mailpit():
    record = _read_mailpit_receipt()
    return record is not None and record.get("mode") == BACKGROUND_MAILPIT


def _owns_mailpit(data):
    from tools.guided_native import owns_loopback_ports, process_started
    pid, since = data["pid"], data["started"]
    return (process_started(pid) == since and owns_loopback_ports(pid, (data["http"], data["smtp"]))
            and process_started(pid) == since)


def verify_mailpit_receipt(http_port=None, smtp_port=None):
    try:
        data = _read_mailpit_receipt()
        if (data and (http_port is None or data["http"] == http_port)
                and (smtp_port is None or data["smtp"] == smtp_port) and _owns_mailpit(data)):
            return data
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise ValueError("Dedicated Mailpit not verified for this desk and both ports. Reopen the guided desk or use the standalone Mailpit procedure for this exact folder.")


def _mailpit_owner():
    key, verifier = judge_paths()
    if not key.is_file() or not verifier.is_file():
        raise ValueError("Prepare this exact judge desk in Setup first.")
    OwnerAuthority(RUNTIME, key)


def _matching_ports(record, http_port, smtp_port):
    if ((http_port is not None and record["http"] != http_port)
            or (smtp_port is not None and record["smtp"] != smtp_port)):
        raise ValueError("This desk already has different Mailpit ports. Use its recorded ports or a fresh desk.")


def ensure_guided_mailpit(http_port=None, smtp_port=None, *, install=False, progress=None,
                         _verified=None):
    """Start or reopen only this desk's portable mailbox. Returns exact HTTP and SMTP ports."""
    from tools.guided_native import owns_loopback_ports, process_started

    if any(port is not None and (type(port) is not int or not 1 <= port <= 65535)
           for port in (http_port, smtp_port)):
        raise ValueError("Mailpit ports must be between 1 and 65535.")
    _mailpit_owner()
    if _verified is None:
        if not _configured_guided():
            raise ValueError("Use guided Setup before starting the background Mailpit.")
        helper = _guided_mailpit()
        executable = None
    else:
        helper, executable = _verified

    with ExitStack() as scope:
        try:
            scope.enter_context(_lock(RUNTIME, "judge-mailpit.lock"))
        except OSError:
            # An old foreground process holds this same lock for its lifetime.
            try:
                record = verify_mailpit_receipt(http_port, smtp_port)
            except ValueError:
                raise ValueError("This desk's Mailpit is busy or its runtime is not writable. Retry after it settles.") from None
            return {name: record[name] for name in MAILPIT_DEFAULTS}
        record = _read_mailpit_receipt()
        if record is not None:
            _matching_ports(record, http_port, smtp_port)
            if _owns_mailpit(record):
                return {name: record[name] for name in MAILPIT_DEFAULTS}
            if process_started(record["pid"]) == record["started"]:
                raise ValueError("This desk's Mailpit is still running without both verified loopback listeners.")
            http_port, smtp_port = record["http"], record["smtp"]
        http, smtp = http_port or MAILPIT_DEFAULTS["http"], smtp_port or MAILPIT_DEFAULTS["smtp"]
        if http == smtp:
            raise ValueError("Mailpit HTTP and SMTP ports must be distinct, between 1 and 65535.")
        try:
            try:
                ports = helper.reserve_ports(smtp, http)
            except OSError:
                if smtp_port is not None or http_port is not None:
                    raise
                ports = helper.reserve_ports(None, None)
        except OSError:
            raise ValueError("A requested Mailpit port is busy. Leave the other mailbox alone and use a fresh desk or free this desk's exact ports.") from None
        if executable is None:
            executable = helper.ensure_mailpit(progress=progress) if install else helper.cached_mailpit()
        if not executable:
            raise ValueError("Verified Mailpit not found. Reopen the top-level guided Setup to repair it.")
        published = None

        def publish(current):
            nonlocal published
            _publish_mailpit(current)
            published = current

        try:
            current = helper.start_portable(
                executable, JUDGE_HOME / "mailpit.db", JUDGE_HOME / "mailpit.log",
                dict(ports, desk=_desk_tag(), mode=BACKGROUND_MAILPIT),
                process_started=process_started, owns_loopback_ports=owns_loopback_ports,
                publish=publish, recipients=MAILPIT_RECIPIENTS,
            )
        except (helper.MailpitError, OSError, subprocess.SubprocessError) as error:
            # Before the first database exists, a confirmed failed spawn can retry with fresh ports.
            if (record is None and published is not None and isinstance(error, helper.MailpitError)
                    and process_started(published["pid"]) != published["started"]
                    and not any((JUDGE_HOME / name).exists()
                                for name in ("mailpit.db", "mailpit.db-wal", "mailpit.db-shm"))):
                (JUDGE_HOME / MAIL_PIT_RECORD_FILE).unlink(missing_ok=True)
            raise ValueError(str(error)) from error
        return {name: current[name] for name in MAILPIT_DEFAULTS}


def stop_guided_mailpit():
    """After monitor and collector shutdown, park this mailbox without removing its state."""
    from tools.guided_native import owns_loopback_ports, process_started

    _mailpit_owner()
    with ExitStack() as scope:
        try:
            scope.enter_context(_lock(RUNTIME, "judge-mailpit.lock"))
        except OSError:
            raise ValueError("This desk's Mailpit is busy. If using standalone Mailpit, close its foreground window.") from None
        record = _read_mailpit_receipt()
        if record is None:
            return False
        if record.get("mode") != BACKGROUND_MAILPIT:
            raise ValueError("This mailbox was started in the standalone window. Use that window to shut it down.")
        if monitor_running(RUNTIME):
            raise ValueError("Request signed monitor shutdown and wait for the monitor and collector to close.")
        if (RUNTIME / "monitor.owner").exists():
            scope.enter_context(_monitor_lock(RUNTIME))
        if ((RUNTIME / "current-objectives.json").exists()
                and not ObjectiveStore(RUNTIME).read()["run"]["owner_stop"]):
            raise ValueError("Record owner STOP before shutting down this desk's Mailpit.")
        try:
            scope.enter_context(_lock(RUNTIME, "inbox-watch.lock"))
            scope.enter_context(_lock(RUNTIME))
        except OSError:
            raise ValueError("Stop the collector and wait for any in-progress mailbox work to finish.") from None
        helper = _guided_mailpit()
        if process_started(record["pid"]) != record["started"]:
            try:
                helper.reserve_ports(record["smtp"], record["http"])
            except OSError:
                raise ValueError("The recorded Mailpit process changed and a pinned port is occupied. Leave that process alone.") from None
            return False
        try:
            helper.stop_portable(record, process_started, owns_loopback_ports)
        except helper.MailpitError as error:
            raise ValueError(str(error)) from error
        return True


def run_mailpit(executable, http_port, smtp_port):
    _mailpit_owner()
    env = {name: value for name, value in os.environ.items()
           if not name.upper().startswith(("MP_", "MAILPIT_"))}
    command = [
        executable, "--listen", f"127.0.0.1:{http_port}", "--smtp", f"127.0.0.1:{smtp_port}",
        "--database", str(JUDGE_HOME / "mailpit.db"), "--smtp-allowed-recipients", MAILPIT_RECIPIENTS,
        "--disable-version-check", "--smtp-disable-rdns", "--max", "0",
    ]
    try:
        with _lock(RUNTIME, "judge-mailpit.lock"):
            prior = _read_mailpit_receipt()
            if prior is not None:
                _matching_ports(prior, http_port, smtp_port)
                if prior.get("mode") == BACKGROUND_MAILPIT:
                    raise ValueError("Use --start-mailpit to reopen this guided desk's background Mailpit.")
            try:
                for port in (http_port, smtp_port):
                    with socket.socket() as probe:
                        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                        probe.bind(("127.0.0.1", port))
            except OSError:
                raise ValueError("Mailpit port is busy. Use another pair of loopback ports or stop only your judge Mailpit.") from None
            print(f"Starting the dedicated judge Mailpit at http://127.0.0.1:{http_port}. Keep this window open.", flush=True)
            child = subprocess.Popen(command, cwd=JUDGE_HOME, env=env)
            try:
                note_mailpit(child.pid, http_port, smtp_port)
                return child.wait()
            finally:
                # This handle owns only the child just launched here. Never stop an existing port owner.
                if child.poll() is None:
                    child.terminate()
                    child.wait()
                (JUDGE_HOME / MAIL_PIT_RECORD_FILE).unlink(missing_ok=True)
    except PermissionError:
        raise ValueError("This desk's Mailpit is already running or its runtime is not writable.") from None


def handoff_prompt(project_id, http_port, smtp_port):
    project = (f"Use the verified native project ID {project_id!r}."
               if project_id else
               "Read the exact local project's ID from Codex's native project list. If it is missing, "
               "ask me to add this exact checkout as a local project in this signed-in Desktop profile.")
    return f"""Help me run one Agentware judge sample in Codex Desktop. Keep this app running.
Use only this checkout: "{ROOT}"
Use only this judge desk: "{RUNTIME}"
{project} Keep the same signed-in ChatGPT profile throughout. Do not ask for keys or read stored credentials.

Work from the checkout. Open README.md and follow its guided sample commands using HTTP port {http_port}
and SMTP port {smtp_port}. Use Setup.cmd --mailpit for this desk's dedicated localhost Mailpit.
Do not use an existing mailbox, another desk, real addresses, or outside services.
Before starting the monitor, show me the required permission profile and get my approval.
Wait for the actual "Judge setup ready." enrollment readback and keep the monitor and collector running.
Ask me to authorize signed Run and seed exactly once, using this finite objective:
"{OBJECTIVE}"
If the desk already has a run, saved roles, or a sample receipt, preserve its evidence and stop for
my direction. Never seed again after an uncertain submission. Do not simulate or steer the roles.
When the task closes, run the sample checker, show the real report and threaded reply result,
then use documented signed shutdown and stop only this desk's collector and Mailpit.
Report elapsed time, measured results, and any hold. Preserve local artifacts.
"""


def guided_setup(executable, args, started):
    if any(path.exists() for path in (JUDGE_HOME / "evaluation", RUNTIME / "native-roles.json",
                                     RUNTIME / "current-objectives.json", RUNTIME / "monitor.owner",
                                     RUNTIME / "monitor-status.json")):
        print("EXISTING JUDGE DESK - any saved work is preserved. Use the README's existing-desk guidance.")
        return 2
    problems = []
    project_id = None
    try:
        project_id = desktop_route(executable, args.project)
    except ValueError as error:
        problems.append(str(error))
    except (OSError, RuntimeError, KeyError, TypeError, AttributeError):
        problems.append("Native route readback did not complete. Open this checkout in signed-in Codex Desktop and follow the prompt.")
    try:
        mailpit_executable()
    except ValueError as error:
        problems.append(str(error))

    prompt = handoff_prompt(project_id, args.mailpit_http_port, args.smtp_port)
    prompt_path = JUDGE_HOME / "judge-prompt.txt"
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=JUDGE_HOME, delete=False) as output:
        scratch_path = Path(output.name)
        try:
            output.write(prompt)
            output.close()
            replace_state_file(scratch_path, prompt_path)
        finally:
            scratch_path.unlink(missing_ok=True)
    if problems:
        print("DESK PREPARED - finish the listed prerequisites in Codex Desktop.")
        for problem in problems:
            print(f"- {problem}")
    else:
        print("READY TO HAND OFF - local App Server verified sign-in, checkout and model. Mailpit executable located.")
    print("No Mailpit, monitor, collector or work was started. Enrollment prints its own readiness result.")
    print(f"Setup elapsed: {time.monotonic() - started:.2f} seconds.")
    print(f"Copy the one prompt below, or open {prompt_path} to copy it.")
    print()
    print(prompt, end="", flush=True)
    return 2 if problems else 0


def check_mailpit(http_port, smtp_port):
    before = verify_mailpit_receipt(http_port, smtp_port)
    http_port, smtp_port = before["http"], before["smtp"]
    # Numeric loopback, direct HTTP connection, no proxy or outbound message.
    connection = http.client.HTTPConnection("127.0.0.1", http_port, timeout=5)
    try:
        connection.request("GET", "/api/v1/messages?start=0&limit=1")
        response = connection.getresponse()
        raw = response.read(65537)
        if response.status != 200 or len(raw) > 65536:
            raise ValueError("Mailpit HTTP API did not return a valid response.")
        listing = json.loads(raw)
        if not isinstance(listing, dict) or type(listing.get("total")) is not int or listing["total"] != 0 or listing.get("messages") not in (None, []):
            raise ValueError("Mailpit mailbox is not empty or the listing is invalid.")
    finally:
        connection.close()
    with socket.create_connection(("127.0.0.1", smtp_port), timeout=5) as sock:
        with sock.makefile("rb") as stream:
            greeting = stream.readline(1025)
            if not greeting.startswith(b"220 ") or not greeting.endswith(b"\n"):
                raise ValueError("The SMTP port did not return a valid SMTP greeting.")
    if verify_mailpit_receipt(http_port, smtp_port) != before:
        raise ValueError("Mailpit changed during verification. Check this exact desk again.")


def preflight(args):
    errors = []
    try:
        executable = find_codex()
    except ValueError as error:
        errors.append(str(error))
        executable = None
    print(f"Codex home: {os.environ.get('CODEX_HOME') or '<default for this Windows account>'}")
    targets = "Worker, Director, Continuity" if args.permissions == FULL_ACCESS_PROFILE else "Worker, Director"
    print(f"Owner-selected native profile for {targets}: {args.permissions} (selection only; not verified).")
    if args.permissions == FULL_ACCESS_PROFILE:
        print("Intake stays isolated and read-only at the native sandbox, with scoped broker writes.")
    else:
        print("Intake and Continuity stay read-only at the native sandbox.")
    print("Sign-in, model and effective permissions are checked at native enrollment, not by this preflight.")
    if executable:
        try:
            check_project(executable, args.project)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError):
            errors.append("Codex project readback. Sign in to the intended profile and select the project ID for this exact checkout.")
        else:
            print(f"Codex project {args.project} contains the exact checkout root {ROOT}.")
    try:
        check_mailpit(args.mailpit_http_port, args.smtp_port)
    except (OSError, ValueError, http.client.HTTPException):
        errors.append("Mailpit check. Start an empty dedicated loopback Mailpit and pass its HTTP and SMTP ports.")
    else:
        print(f"Loopback Mailpit API is empty on port {args.mailpit_http_port}; SMTP greeting received on port {args.smtp_port}.")
        print("Windows verified both listening ports belong to this desk's dedicated Mailpit process.")
    if errors:
        for error in errors:
            print(f"Preflight failed at {error}", file=sys.stderr)
        return 2
    print("Preflight checks passed. Native enrollment still verifies the selected route and permissions.")
    return 0

def main(argv=None):
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--start", action="store_true", help="Start the single foreground monitor on a fresh desk")
    mode.add_argument("--check", action="store_true", help="Check prerequisites without preparing or enrolling a desk")
    mode.add_argument("--mailpit", action="store_true", help="Start this judge desk's dedicated foreground Mailpit")
    mode.add_argument("--start-mailpit", action="store_true", help="Start or reopen this guided desk's background Mailpit")
    mode.add_argument("--stop-mailpit", action="store_true", help="Stop this guided desk's background Mailpit after monitor and collector shutdown")
    parser.add_argument("--project", default=os.environ.get("AGENTWARE_PROJECT_ID"),
                        help="Exact native Codex project ID (default: AGENTWARE_PROJECT_ID)")
    parser.add_argument("--permissions", metavar="PROFILE", help="Owner-selected native profile for Worker and Director. Explicit :danger-full-access also gives Continuity normal native tools; Intake always stays isolated.")
    parser.add_argument("--smtp-port", type=int, help="Loopback Mailpit SMTP port (recorded port or 21125)")
    parser.add_argument("--mailpit-http-port", type=int, help="Loopback Mailpit HTTP port (recorded port or 28025)")
    args = parser.parse_args(argv)
    if args.start_mailpit or args.stop_mailpit:
        if args.stop_mailpit and (args.smtp_port is not None or args.mailpit_http_port is not None):
            parser.error("--stop-mailpit uses this desk's recorded ports")
        try:
            if args.start_mailpit:
                ports = ensure_guided_mailpit(args.mailpit_http_port, args.smtp_port)
                print(f"Dedicated Mailpit is ready at http://127.0.0.1:{ports['http']} (SMTP {ports['smtp']}).")
            elif stop_guided_mailpit():
                print("Dedicated Mailpit stopped. Its mailbox and recorded ports are available for reopening.")
            else:
                print("This desk's dedicated Mailpit is already stopped.")
            return 0
        except (OSError, ValueError, RuntimeError) as error:
            print(f"Dedicated Mailpit: {error}", file=sys.stderr)
            return 2
    try:
        ports = mailpit_ports()
    except (OSError, ValueError) as error:
        print(f"Dedicated Mailpit: {error}", file=sys.stderr)
        return 2
    if args.smtp_port is None:
        args.smtp_port = ports["smtp"]
    if args.mailpit_http_port is None:
        args.mailpit_http_port = ports["http"]
    if (not 1 <= args.mailpit_http_port <= 65535 or not 1 <= args.smtp_port <= 65535
            or args.mailpit_http_port == args.smtp_port):
        parser.error("Mailpit HTTP and SMTP ports must be distinct, between 1 and 65535")
    if args.mailpit:
        try:
            return run_mailpit(mailpit_executable(), args.mailpit_http_port, args.smtp_port)
        except (OSError, ValueError, RuntimeError) as error:
            print(f"Setup failed at dedicated Mailpit. {error}", file=sys.stderr)
            return 2
        except KeyboardInterrupt:
            return 130
    if args.start or args.check:
        if not args.project or args.project != args.project.strip():
            parser.error("--start and --check require --project or AGENTWARE_PROJECT_ID for the exact local checkout")
        if not args.permissions or args.permissions != args.permissions.strip():
            parser.error("--start and --check require an explicit --permissions profile selected by the owner")
    if args.check:
        return preflight(args)
    if not args.start:
        print("Start Codex Desktop, sign in with ChatGPT, and keep it running.", flush=True)
    if args.start:
        try:
            check_mailpit(args.mailpit_http_port, args.smtp_port)
        except (OSError, ValueError, http.client.HTTPException) as error:
            print(f"Setup held at dedicated Mailpit before starting any native role: {error}", file=sys.stderr)
            return 2
    try:
        executable, authority = setup()
        if not args.start:
            return guided_setup(executable, args, started)
    except ValueError as error:
        print(f"Setup failed at {error}", file=sys.stderr)
        return 2
    except (OSError, RuntimeError):
        print("Setup failed at judge workspace preparation. Check write access to .agentware/judge-sample.",
              file=sys.stderr)
        return 2
    try:
        desk = Desk(ROOT, RUNTIME, executable, args.project, args.smtp_port, authority,
                    operator=True, permissions=args.permissions, judge_setup=True)
        desk.serve()
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Setup stopped at the native monitor. {error}. Check the judge desk status and README.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Setup monitor interrupted. Check the judge desk status before restarting.", file=sys.stderr)
        return 130
    if desk.judge_ready:
        return 0
    print("Setup monitor closed before enrollment completed. Check the judge desk status.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
