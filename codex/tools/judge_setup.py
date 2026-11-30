"""Prepare the local judge desk and optionally run its native ETHOS monitor."""

from __future__ import annotations

import argparse
import hashlib
import http.client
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

from ethos.codex import AppServer
from ethos.inbox import _lock, prepare
from ethos.owner import OwnerAuthority
from ethos.roles import FULL_ACCESS_PROFILE, ROUTES
from ethos.runtime import Desk
from ethos.state import replace_state_file


ROOT = Path(__file__).resolve().parents[1]
JUDGE_HOME = ROOT / ".agentware" / "judge-sample"
RUNTIME = JUDGE_HOME / "desk"
MAIL_PIT_RECORD_FILE = "mailpit-process.json"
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
             JUDGE_HOME / "mailpit.db-wal", JUDGE_HOME / "mailpit.db-shm",
             *(RUNTIME / name for name in ("desk-drop", "inbox", "originals", "no-work", "work-orders",
                                           "review-pile", "records", "records/inbox-replies", "records/judge-mailpit.lock", "output", "notes",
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


def exact_root(project):
    roots = project.get("roots") if isinstance(project, dict) else None
    return isinstance(roots, list) and any(
        isinstance(root, dict) and isinstance(root.get("path"), str)
        and os.path.normcase(os.path.abspath(root["path"])) == os.path.normcase(os.path.abspath(ROOT))
        for root in roots
    )


def check_project(executable, project_id):
    server = AppServer(executable, ROOT)
    try:
        server.start()
        result = server.request("project/read", {"projectId": project_id})
        project = result.get("project") if isinstance(result, dict) else None
        if not exact_root(project) or project.get("id") != project_id:
            raise ValueError("Project ID and exact checkout root do not match.")
    finally:
        server.close()


def native_rows(server, method, params):
    seen = set()
    cursor = None
    while True:
        page = server.request(method, {**params, **({"cursor": cursor} if cursor else {})}, timeout=8)
        yield from page["data"]
        cursor = page.get("nextCursor")
        if not cursor:
            return
        if not isinstance(cursor, str) or cursor in seen or len(seen) >= 20:
            raise ValueError("Invalid native listing pagination.")
        seen.add(cursor)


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
            projects = [p for p in native_rows(server, "project/list", {}) if exact_root(p)]
            if len(projects) != 1:
                raise ValueError("Open the exact checkout folder as one local project in Codex Desktop.")
            project_id = projects[0].get("id")
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("Select the native project ID for the exact checkout in Codex Desktop.")
        project = server.request("project/read", {"projectId": project_id}, timeout=8).get("project")
        if not exact_root(project) or project.get("id") != project_id:
            raise ValueError("Select the native project ID for the exact checkout in Codex Desktop.")
        wanted = {(route["model"], route["effort"]) for route in ROUTES.values()}
        for model in native_rows(server, "model/list", {"modelProvider": "openai", "limit": 100}):
            wanted.difference_update((model.get("model"), effort.get("reasoningEffort"))
                                     for effort in model.get("supportedReasoningEfforts", []))
            if not wanted:
                return project_id
        raise ValueError("The signed-in Codex profile must offer the model and effort listed in AGENT.md.")
    finally:
        server.close()


def mailpit_executable():
    if (JUDGE_HOME / "guided-models.json").is_file():
        # Guided setup pins and caches the executable once. Startup never downloads.
        import importlib.util
        module = ROOT.parent / "setup" / "guided_mailpit.py"
        if not module.is_file():
            raise ValueError("Open Setup.cmd in the top-level guided package to repair portable Mailpit.")
        spec = importlib.util.spec_from_file_location("agent_desk_verified_mailpit", module)
        helper = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = helper
        spec.loader.exec_module(helper)
        path = helper.cached_mailpit()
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


def verify_mailpit_receipt(http_port, smtp_port):
    from tools.guided_native import owns_loopback_ports, process_started
    try:
        judge_paths()
        with (JUDGE_HOME / MAIL_PIT_RECORD_FILE).open("rb") as f:
            raw = f.read(1025)
        if len(raw) > 1024:
            raise ValueError("invalid Mailpit receipt")
        data = json.loads(raw)
        if http_port is None:
            http_port = data["http"]
        pid, since = data["pid"], data["started"]
        if (type(pid) is int and pid > 0 and type(since) is int and since > 0
                and type(http_port) is int and 1 <= http_port <= 65535 and http_port != smtp_port
                and data["http"] == http_port and data["smtp"] == smtp_port and data["desk"] == _desk_tag()
                and process_started(pid) == since and owns_loopback_ports(pid, (http_port, smtp_port))
                and process_started(pid) == since):
            return data
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise ValueError("Dedicated Mailpit not verified for this desk and both ports. Start this folder's Setup.cmd --mailpit in its own window, use its exact port numbers, and leave any other mailbox alone.")


def run_mailpit(executable, http_port, smtp_port):
    key, verifier = judge_paths()
    if not key.is_file() or not verifier.is_file():
        raise ValueError("Double-click Setup.cmd first to prepare this judge desk.")
    OwnerAuthority(RUNTIME, key)
    try:
        for port in (http_port, smtp_port):
            with socket.socket() as probe:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                probe.bind(("127.0.0.1", port))
    except OSError:
        raise ValueError("Mailpit port is busy. Use another pair of loopback ports or stop only your judge Mailpit.") from None
    env = {name: value for name, value in os.environ.items()
           if not name.upper().startswith(("MP_", "MAILPIT_"))}
    command = [
        executable, "--listen", f"127.0.0.1:{http_port}", "--smtp", f"127.0.0.1:{smtp_port}",
        "--database", str(JUDGE_HOME / "mailpit.db"), "--smtp-allowed-recipients", r"@agentware\.test$",
        "--disable-version-check", "--smtp-disable-rdns", "--max", "0",
    ]
    try:
        with _lock(RUNTIME, "judge-mailpit.lock"):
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
    parser.add_argument("--project", default=os.environ.get("AGENTWARE_PROJECT_ID"),
                        help="Exact native Codex project ID (default: AGENTWARE_PROJECT_ID)")
    parser.add_argument("--permissions", metavar="PROFILE", help="Owner-selected native profile for Worker and Director. Explicit :danger-full-access also gives Continuity normal native tools; Intake always stays isolated.")
    parser.add_argument("--smtp-port", type=int, default=21125, help="Loopback Mailpit SMTP port (default: %(default)s)")
    parser.add_argument("--mailpit-http-port", type=int, default=28025, help="Loopback Mailpit HTTP port for --check (default: %(default)s)")
    args = parser.parse_args(argv)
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
