"""Optional desktop catalog registration after one-profile Hermes enrollment."""
import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

ROLES = {"worker", "director", "continuity", "intake"}
BINDINGS = "role-bindings.json"
MISSING = re.compile(r"^project: no such project:", re.MULTILINE)
REPAIR = (
    "Help me group the four existing Agent Desk role sessions in Hermes Desktop under one "
    "local Agent Desk project. Verify their profile, session IDs, workspace paths and the loaded "
    "Intake guard first. Hermes projects are per profile. If Intake is intentionally isolated, "
    "leave that isolation in place and explain the limitation. Do not move or recreate sessions, "
    "alter the active project, change credentials or disable guards. Show me the exact native "
    "project registration action and verify Desktop grouping afterward."
)


def read_profile(desk: Path) -> str:
    data = json.loads((desk / BINDINGS).read_text(encoding="utf-8"))
    rows = data["roles"]
    if data["schema"] != "ethos.role-bindings.v1" or set(rows) != ROLES:
        raise ValueError("This desk has no verified four-role enrollment.")
    sessions = set()
    profiles = set()
    for row in rows.values():
        sid, profile = row.get("session_id"), row.get("profile")
        cwd = Path(row["cwd"]).resolve(strict=True)
        if not isinstance(sid, str) or not re.fullmatch(r"local-[a-f0-9]{64}", sid) or sid in sessions:
            raise ValueError("Unexpected or duplicate role session identity.")
        if not isinstance(profile, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", profile):
            raise ValueError("Unexpected Hermes profile.")
        if not cwd.is_dir() or not cwd.is_relative_to(desk):
            raise ValueError("A role workspace is outside this desk.")
        sessions.add(sid)
        profiles.add(profile)
    if len(profiles) != 1:
        raise ValueError("Roles span separate Hermes profiles; one project cannot group them safely.")
    return next(iter(profiles))


def register(desk: Path, hermes: str, run=subprocess.run) -> str:
    desk = desk.resolve(strict=True)
    profile = read_profile(desk)
    slug = "agent-desk-" + hashlib.sha256(os.path.normcase(str(desk)).encode()).hexdigest()[:16]
    prefix = [hermes, *(["-p", profile] if profile != "default" else []), "project"]

    def call(*args):
        return run([*prefix, *args], cwd=desk, capture_output=True,
                   encoding="utf-8", errors="replace", timeout=25)

    def show():
        result = call("show", slug)
        if result.returncode == 1 and MISSING.search(result.stderr):
            return None
        if result.returncode:
            raise ValueError("The native Hermes project lookup failed.")
        row = re.search(rf"^{re.escape(slug)} +\[([^\]]+)\] *$", result.stdout, re.MULTILINE)
        primary = re.search(r"^  primary:\s+(.+)$", result.stdout, re.MULTILINE)
        if not row or not primary or Path(primary[1]).resolve() != desk:
            raise ValueError("The existing project is archived or belongs to a different folder.")
        return row[1]

    observed = show()
    if observed is not None:
        return observed
    try:
        call("create", "Agent Desk", str(desk), "--slug", slug, "--primary", str(desk))
    except subprocess.TimeoutExpired:
        pass  # A lost acknowledgment is resolved only by reading; never create again here.
    observed = show()
    if observed is None:
        raise ValueError("Hermes did not confirm project registration.")
    return observed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--desk", type=Path, required=True)
    parser.add_argument("--hermes", default="hermes")
    args = parser.parse_args(argv)
    try:
        register(args.desk, args.hermes)
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        if isinstance(exc, ValueError) and not isinstance(exc, json.JSONDecodeError):
            print(f"Project not confirmed: {exc}")
        else:
            print("Project not confirmed: the installed desk or native Hermes CLI could not be verified.")
        print(REPAIR)
        return 1
    print("Agent Desk project registered. In Hermes Desktop use Group by > Projects to verify the roles.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
