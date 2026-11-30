"""Operator commands for a local, isolated Agentware ETHOS desk."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from time import time_ns

from .inbox import reconcile_reply
from .owner import OwnerAuthority
from .runtime import Desk, PEERS, monitor_running, read_json, write_json
from .state import ObjectiveStore


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path, help="Project-owned disposable desk folder")
    parser.add_argument("--owner-key", type=Path, help="Local operator capability file outside the desk")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("init-owner", help="Initialize the local operator capability once")
    serve = commands.add_parser("serve", help="Start the desk's native roles and monitor")
    serve.add_argument("--project", required=True, help="The native Codex project ID for this repository")
    serve.add_argument("--codex", help="Optional path to the installed native Codex executable")
    serve.add_argument("--smtp-port", type=int, default=11025, help="Local synthetic Mailpit SMTP port")
    serve.add_argument("--operator", action="store_true", help="Load the Operator suit on the saved ETHOS Worker")
    serve.add_argument("--standby", action="store_true", help="Restore saved roles and require explicit owner continuation")
    serve.add_argument("--permissions", metavar="PROFILE", required=True,
                       help="Owner-selected native profile for Worker and Director. Explicit :danger-full-access also covers Continuity on a compatible desk; Intake stays isolated.")
    run = commands.add_parser("run", help="Start or explicitly continue the objective")
    run.add_argument("--objective", required=True)
    run.add_argument("--mode", choices=("rolling", "finite"), default="finite")
    run.add_argument("--reason", required=True)
    run.add_argument("--duration-minutes", type=int, metavar="N",
                     help="Stop admitting new work after N minutes (default: indefinite)")
    stop = commands.add_parser("stop", help="Hold the run until explicit owner continuation")
    stop.add_argument("--reason", required=True)
    commands.add_parser("status", help="Read controls, actual native role state and safe open-request summaries")
    commands.add_parser("shutdown", help="Hold the run and close its monitor after active native turns settle")
    tell = commands.add_parser("tell", help="Submit a local owner's instruction to one enrolled role")
    tell.add_argument("role", choices=tuple(PEERS))
    tell.add_argument("message")
    reconcile = commands.add_parser("reconcile-reply", help="Check a saved reply against the local Mailpit inbox")
    reconcile.add_argument("order", help="Exact work-order number, including leading zeroes")
    reconcile.add_argument("--mailpit-url", required=True, help="HTTP origin used by the local Mailpit collector")
    args = parser.parse_args(argv)
    if args.action == "run" and args.duration_minutes is not None and args.duration_minutes <= 0:
        parser.error("--duration-minutes must be a positive integer")
    repo = Path(__file__).resolve().parent.parent
    runtime = args.runtime.resolve()
    safe = (repo / ".agentware").resolve()
    if not runtime.is_relative_to(safe) or runtime == safe:
        parser.error("The runtime must be a dedicated directory under this backup's .agentware folder")
    authority = None
    if args.action != "status":
        if args.owner_key is None:
            parser.error("This action requires the local operator capability")
        key = args.owner_key.resolve()
        if not key.is_relative_to(safe) or key.is_relative_to(runtime):
            parser.error("The operator key must be outside the desk under this backup's .agentware folder")
        if args.action == "init-owner":
            OwnerAuthority.initialize(runtime, key)
            print(json.dumps({"authority": "initialized"}))
            return 0
        authority = OwnerAuthority(runtime, key)
    if args.action == "serve":
        runtime.mkdir(parents=True, exist_ok=True)
        from .guided_routes import COORD, read as guided_plan
        if runtime == repo / COORD / "desk" and guided_plan(repo) is not None:
            from tools.judge_setup import verify_mailpit_receipt
            try:
                verify_mailpit_receipt(None, args.smtp_port)
            except ValueError as exc:
                parser.error(str(exc))
        from tools.guided_native import find_cli
        executable = args.codex if args.codex else find_cli()[0]
        Desk(
            repo, runtime, executable, args.project, args.smtp_port, authority,
            operator=args.operator, standby=args.standby, permissions=args.permissions,
        ).serve()
        return 0
    state = ObjectiveStore(runtime)
    if args.action == "status":
        running = monitor_running(runtime)
        observed = read_json(runtime / "monitor-status.json")
        if observed and observed["phase"] in {"starting", "running"} and not running:
            observed = {**observed, "phase": "held", "problem": "The monitor is no longer running"}
        value = {"objectives": state.read(), "monitor": observed, "monitor_running": running,
                 "sessions": (read_json(runtime / "native-roles.json", {}) or {}).get("sessions", {})}
    elif args.action in ("run", "stop"):
        events = state.read().get("owner_events", [])
        payload = {"action": "start" if args.action == "run" else "stop",
                   "owner_revision": events[-1]["revision"] if events else 0, "reason": args.reason}
        if args.action == "run":
            payload.update(objective=args.objective, mode=args.mode)
            if args.duration_minutes is not None:
                payload["duration_minutes"] = args.duration_minutes
        stamp = str(time_ns())
        value = authority.apply_run_control(state, stamp, authority.sign(stamp, payload))
    elif args.action == "reconcile-reply":
        value = reconcile_reply(runtime, args.order, mailpit_url=args.mailpit_url)
    else:
        controls = runtime / "owner-input"
        if not monitor_running(runtime) or not controls.is_dir():
            parser.error("A local desk monitor must be running")
        if args.action == "shutdown":
            observed = read_json(runtime / "monitor-status.json", {}) or {}
            instance = observed.get("monitor_instance")
            if observed.get("phase") not in {"starting", "running"} or not instance:
                parser.error("The running monitor has not published its current instance")
            events = state.read().get("owner_events", [])
            stop_id = str(time_ns())
            stop = {"action": "stop", "reason": "Owner requested monitor shutdown",
                    "owner_revision": events[-1]["revision"] if events else 0}
            stopped = authority.apply_run_control(state, stop_id, authority.sign(stop_id, stop))
            command = {"action": "shutdown", "monitor_instance": instance,
                       "stop_revision": stopped["owner_events"][-1]["revision"]}
        else:
            command = {"action": "tell", "role": args.role, "message": args.message}
        stamp = str(time_ns())
        write_json(controls / f"{stamp}.json", authority.sign(stamp, command))
        value = {"control": stamp, "state": "queued", "action": args.action}
    print(json.dumps(value, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError, ValueError) as error:
        print(f"ETHOS: {error}", file=sys.stderr)
        sys.exit(2)
