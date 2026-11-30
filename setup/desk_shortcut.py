"""Stable Windows shortcut target. Installed in the desk, not in the checkout."""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

CONFIG = "shortcut-route.json"
DISPATCH = "desk_shortcut.py"
ENTRY = Path("setup/launch.py")
PATH_OPTIONS = {"--viewer", "--viewer-current", "--role-plan"}
REQUIRED = (ENTRY, Path("setup/start.py"), Path("runtime/ethos/owner_controls.py"))


def ordinary(path: Path):
    info = path.lstat()
    if path.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400:
        raise OSError("junctions and symlinks are not recovery candidates")
    return info


def identity(root: Path) -> tuple[int, int]:
    info = ordinary(root)
    if not stat.S_ISDIR(info.st_mode) or not info.st_ino:
        raise OSError("checkout has no usable directory identity")
    return info.st_dev, info.st_ino


def atomic(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        tmp = Path(output.name)
        try:
            output.write(data)
            output.flush()
            output.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def save_config(path: Path, config: dict):
    atomic(path, json.dumps(config, indent=2).encode("utf-8"))


def install(desk: Path, repo: Path, options: list[str], icons: list[Path]):
    location = desk / ".launch"
    save_config(location / CONFIG, {"version": 1, "checkout": str(repo), "directory_id": identity(repo),
                                    "options": options})
    atomic(location / DISPATCH, Path(__file__).read_bytes())
    for icon in icons:
        atomic(location / icon.name, icon.read_bytes())


def matches(candidate: Path, expected: tuple[int, int]) -> bool:
    try:
        if candidate.resolve(strict=True) != candidate or identity(candidate) != expected:
            return False
        return all(stat.S_ISREG(ordinary(candidate / p).st_mode)
                   and (candidate / p).resolve(strict=True) == candidate / p for p in REQUIRED)
    except (OSError, RuntimeError):
        return False


def candidates(previous: Path, home: Path):
    # Bounded, nonrecursive search. Never infer trust from a folder name, remote, or filename.
    for parent in dict.fromkeys((previous.parent, home / "Desktop", home / "Documents",
                                  home / "Downloads", home / "source" / "repos",
                                  home / "source" / "workspaces")):
        try:
            ordinary(parent)
            with os.scandir(parent) as rows:
                for index, row in enumerate(rows):
                    if index >= 512:
                        break
                    if row.is_dir(follow_symlinks=False):
                        yield Path(row.path)
        except OSError:
            continue


def find_root(config: dict, home: Path, selected: Path | None = None) -> Path | None:
    old = Path(config["checkout"])
    expected = tuple(config["directory_id"])
    if not old.is_absolute() or len(expected) != 2 or not all(isinstance(x, int) for x in expected):
        raise ValueError("invalid shortcut route")
    if selected is not None:
        # Caller explicitly selected a folder, but it still must be the same checkout.
        selected = selected.absolute()
        return selected if matches(selected, expected) else None
    if matches(old, expected):
        return old
    for candidate in candidates(old, home):
        if matches(candidate, expected):
            return candidate
    return None


def rebase(options: list[str], old: Path, root: Path) -> list[str]:
    if not isinstance(options, list) or not all(isinstance(value, str) for value in options):
        raise ValueError("invalid saved options")
    out = list(options)
    for index, flag in enumerate(options[:-1]):
        if flag not in PATH_OPTIONS:
            continue
        path = Path(options[index + 1])
        if path.is_absolute() and path.is_relative_to(old):
            out[index + 1] = str(root / path.relative_to(old))
    return out


def prompt(code: str, stop: bool) -> str:
    action = "Stop Desk" if stop else "Launch Desk"
    return (
        f"Help me diagnose Agent Desk for Hermes on Windows. {action} reported {code}.\n"
        "First identify the existing desk folder and the intended Agent Desk checkout. Read the local "
        ".launch/launch.log if present; do not paste logs, secrets, or credentials into chat. "
        "Validate which release and viewer paths this desk is pinned to before changing any path. "
        "If the original checkout just moved, use the stable shortcut's --locate option with that folder. "
        "If it was copied or deleted, explain what you found and show me the exact supported setup or "
        "shortcut repair command before running it. Preserve the desk, mail, role plans, session IDs, "
        "sign-in and owner controls. Don't make new sessions, switch models or providers, start processing, "
        "clear STOP, or modify other desks to fix a shortcut. Don't bypass permission or safety checks. "
        + ("STOP was not confirmed; verify the existing owner control first. " if stop else "")
        + "Verify the result through the same shortcut and tell me what you could not verify.\n"
    )


def failure(location: Path, code: str, stop: bool):
    file = location / "Repair with Hermes.txt"
    try:
        atomic(file, prompt(code, stop).encode("utf-8"))
    except OSError:
        file = None
    if os.name == "nt":
        title = "Agent Desk | Repair"
        lead = ("STOP has not been confirmed. Use the desk's existing owner STOP control now."
                if stop else "Agent Desk did not start.")
        if file is None:
            ctypes.windll.user32.MessageBoxW(
                None, f"{lead}\n\n{code}\n\nThe repair prompt could not be saved. Check desk folder permissions.",
                title, 0x10)
        else:
            answer = ctypes.windll.user32.MessageBoxW(
                None, f"{lead}\n\n{code}\n\nOpen a repair prompt you can copy into Hermes?", title, 0x14)
            if answer == 6:
                try:
                    subprocess.Popen([str(Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"), str(file)],
                                     cwd=location)
                except (KeyError, OSError):
                    ctypes.windll.user32.MessageBoxW(None, f"Open this file to copy the prompt:\n{file}", title, 0x10)
    else:
        print(f"{code}: {file}", file=sys.stderr)
    return 1


def main(argv=None, *, location=None, home=None, runner=subprocess.run, report=failure):
    args = argparse.ArgumentParser()
    args.add_argument("--stop", action="store_true")
    args.add_argument("--locate", type=Path, help="try the exact moved checkout folder")
    request = args.parse_args(argv)
    location = Path(location or Path(__file__).resolve().parent)
    desk = location.parent
    try:
        config = json.loads((location / CONFIG).read_text(encoding="utf-8"))
        if config["version"] != 1:
            raise ValueError("unknown shortcut route")
        old = Path(config["checkout"])
        root = find_root(config, Path(home or Path.home()), request.locate)
        if root is None:
            options = []
        else:
            options = rebase(config["options"], old, root)
        if root is not None and root != old:
            save_config(location / CONFIG, dict(config, checkout=str(root), options=options))
    except (OSError, RuntimeError, ValueError, KeyError, TypeError):
        return report(location, "SHORTCUT_ROUTE_INVALID", request.stop)
    if root is None:
        return report(location, "CHECKOUT_NOT_FOUND", request.stop)
    if not request.stop:
        for index, flag in enumerate(options):
            if flag in PATH_OPTIONS:
                if index + 1 == len(options):
                    return report(location, "SHORTCUT_ROUTE_INVALID", False)
                pinned = root / Path(options[index + 1])
                if not pinned.exists():
                    return report(location, "PINNED_PATH_MISSING", False)
    try:
        # Existing launcher owns all session, readiness, and signed STOP checks.
        command = [sys.executable, "-B", str(root / ENTRY), "--desk", str(desk), *options]
        if request.stop:
            command.append("--stop")
        outcome = runner(command, cwd=root).returncode
    except OSError:
        return report(location, "LAUNCH_UNAVAILABLE", request.stop)
    return report(location, "LAUNCH_FAILED", request.stop) if outcome else 0


if __name__ == "__main__":
    raise SystemExit(main())
