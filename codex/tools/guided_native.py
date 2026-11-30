"""Resolve the locally installed native Windows CLI, never change PATH or sign in."""
from __future__ import annotations
import os
from pathlib import Path
import re
import shutil
import subprocess


def hidden():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def appx_executables():
    if os.name != "nt":
        return []
    ps = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        # Enumerate this user's registered package only, not WindowsApps or other users.
        result = subprocess.run([str(ps), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command",
            "[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false);"
            "Get-AppxPackage -Name OpenAI.Codex -ErrorAction Stop | Sort-Object Version -Descending "
            "| ForEach-Object { $_.InstallLocation }"], capture_output=True, encoding="utf-8",
            errors="replace", timeout=10, check=True, **hidden())
    except (OSError, subprocess.SubprocessError):
        return []
    return [str(Path(x) / "app/resources/codex.exe") for x in result.stdout.splitlines() if Path(x).is_absolute()]


def find_cli():
    override = os.environ.get("AGENTWARE_CODEX_EXE")
    if override:
        candidates = [override]
    else:
        candidates = [*appx_executables(), shutil.which("codex.exe")]
    for name in dict.fromkeys(filter(None, candidates)):
        exe = Path(name)
        if not exe.is_absolute() or exe.suffix.lower() != ".exe" or not exe.is_file():
            continue
        try:
            proc = subprocess.run([str(exe), "--version"], capture_output=True, encoding="utf-8",
                                  errors="replace", timeout=10, check=True, **hidden())
        except (OSError, subprocess.SubprocessError):
            continue
        hit = re.fullmatch(r"codex-cli\s+([0-9][A-Za-z0-9.+-]*)", proc.stdout.strip())
        if hit:
            return str(exe), hit[1]
    if override:
        raise ValueError("AGENTWARE_CODEX_EXE is set but is not a working native CLI. Correct or unset it for this window; no sign-in or reinstall is needed.")
    raise ValueError("Native Codex CLI not found in this user's registered Desktop package or PATH. Open or install OpenAI Codex Desktop and retry. Advanced: set AGENTWARE_CODEX_EXE to the absolute native codex.exe for this window.")
