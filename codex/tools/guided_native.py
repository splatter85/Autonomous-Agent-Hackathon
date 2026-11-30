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



def process_started(pid):
    """File-time creation identity, not just a reusable PID."""
    if os.name != "nt" or type(pid) is not int or pid <= 0:
        return None
    import ctypes
    from ctypes import wintypes
    try:
        dll = ctypes.WinDLL("kernel32", use_last_error=True)
        dll.OpenProcess.restype = wintypes.HANDLE
        dll.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        dll.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        dll.GetProcessTimes.argtypes = (wintypes.HANDLE, *([ctypes.POINTER(wintypes.FILETIME)] * 4))
        dll.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = dll.OpenProcess(0x1000, False, pid)
        if not handle:
            return None
        try:
            code = wintypes.DWORD()
            if not dll.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != 259:
                return None
            created, ended, kernel, user = [wintypes.FILETIME() for _ in range(4)]
            if not dll.GetProcessTimes(handle, *(ctypes.byref(t) for t in (created, ended, kernel, user))):
                return None
            return (created.dwHighDateTime << 32) | created.dwLowDateTime
        finally:
            dll.CloseHandle(handle)
    except (AttributeError, OSError, ValueError, OverflowError):
        return None


def owns_loopback_ports(pid, ports):
    """Prove all specified IPv4 loopback TCP LISTEN sockets belong to this process."""
    if os.name != "nt" or type(pid) is not int or pid <= 0:
        return False
    import ctypes
    from ctypes import wintypes
    import socket
    import struct
    wanted = set(ports)
    try:
        size = wintypes.ULONG()
        table = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable
        table.argtypes = (ctypes.c_void_p, ctypes.POINTER(wintypes.ULONG), wintypes.BOOL,
                          wintypes.ULONG, ctypes.c_int, wintypes.ULONG)
        table.restype = wintypes.DWORD
        if table(None, ctypes.byref(size), 0, socket.AF_INET, 3, 0) != 122 or not 4 <= size.value <= 16 * 1024 * 1024:
            return False
        data = ctypes.create_string_buffer(size.value)
        if table(data, ctypes.byref(size), 0, socket.AF_INET, 3, 0):
            return False
        rows, = struct.unpack_from("<I", data)
        if rows > (len(data) - 4) // 24:
            return False
        reported = {port: [] for port in wanted}
        for state, addr, encoded, _, _, owner in struct.iter_unpack("<6I", data.raw[4:4+24*rows]):
            port = socket.ntohs(encoded & 65535)
            if state == 2 and addr == 0x0100007f and port in wanted:
                reported[port].append(owner)
        return bool(wanted) and all(owners == [pid] for owners in reported.values())
    except (AttributeError, OSError, ValueError, struct.error):
        return False
