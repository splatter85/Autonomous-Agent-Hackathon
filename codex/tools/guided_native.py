"""Resolve the locally installed native Windows CLI, never change PATH or sign in."""
from __future__ import annotations
import os
from pathlib import Path
import re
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


def _absolute_local(value):
    """No implicit cwd entries, relative environment paths, UNC shares, or shell wrappers."""
    if not value:
        return None
    path = Path(value)
    if not path.is_absolute() or (os.name == "nt" and not re.fullmatch(r"[A-Za-z]:", path.drive)):
        return None
    return path


def _managed_standalone(home):
    """Follow only the selected standalone CLI release, never the daemon or any stale release."""
    if not home:
        return
    # The upstream installer creates this junction into releases/<version-target>. Its
    # historical platform package put codex.exe next to codex-resources, without bin/.
    root = home / "packages" / "standalone"
    try:
        base = root.resolve(strict=True)
        current = (root / "current").resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return
    if current.parent != base / "releases":
        return
    for binary in (current / "bin" / "codex.exe", current / "codex.exe"):
        try:
            if binary.resolve(strict=True) == binary:
                yield binary
        except (OSError, RuntimeError, ValueError):
            continue


def _installed_candidates():
    yield from appx_executables()
    if os.name == "nt":
        # Source: https://github.com/openai/codex/blob/main/scripts/install/install.ps1
        custom = _absolute_local(os.environ.get("CODEX_INSTALL_DIR"))
        if custom:
            yield custom / "codex.exe"
    # Do not use shutil.which on Windows: the implicit current-directory search
    # can turn an arbitrary file in the extracted project into the next probe.
    for raw in os.get_exec_path():
        location = _absolute_local(raw.strip('"'))
        if location:
            yield location / "codex.exe"
    if os.name == "nt":
        local = _absolute_local(os.environ.get("LOCALAPPDATA"))
        if local:
            yield local / "Programs" / "OpenAI" / "Codex" / "bin" / "codex.exe"
        configured_home = os.environ.get("CODEX_HOME")
        home = (_absolute_local(configured_home) if configured_home and configured_home.strip()
                else _absolute_local(str(Path.home() / ".codex")))
        yield from _managed_standalone(home)


def find_cli():
    override = os.environ.get("AGENTWARE_CODEX_EXE")
    seen = set()
    for name in (override,) if override else _installed_candidates():
        exe = _absolute_local(name)
        if not exe or exe.suffix.lower() != ".exe":
            continue
        key = os.path.normcase(os.path.normpath(str(exe)))
        if key in seen:
            continue
        seen.add(key)
        try:
            if not exe.is_file():
                continue
            proc = subprocess.run([str(exe), "--version"], capture_output=True, encoding="utf-8",
                                  errors="replace", timeout=10, check=True, **hidden())
        except (OSError, subprocess.SubprocessError, ValueError):
            continue
        hit = re.fullmatch(r"codex-cli\s+([0-9][A-Za-z0-9.+-]*)", proc.stdout.strip())
        if hit:
            return str(exe), hit[1]
    if override:
        raise ValueError("AGENTWARE_CODEX_EXE is set but is not a working native CLI. Correct or unset it for this window; no sign-in or reinstall is needed.")
    raise ValueError("Native Codex CLI not found in the registered Desktop package, PATH, or official Windows CLI locations. "
                     "If you just installed Codex, reopen Setup. For a custom installation, set AGENTWARE_CODEX_EXE "
                     "to the absolute local codex.exe for this window.")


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


def native_rows(server, method, args, *, max_pages=64, timeout=10):
    """Bound reads and refuse ambiguous/truncated catalog or project listings."""
    cursor, seen = None, set()
    for _ in range(max_pages):
        params = {**args, **({"cursor": cursor} if cursor else {})}
        page = server.request(method, params, timeout=timeout)
        if not isinstance(page, dict) or not isinstance(page.get("data"), list):
            raise ValueError("Codex returned an unreadable list.")
        for row in page["data"]:
            if not isinstance(row, dict):
                raise ValueError("Codex returned an unreadable row.")
            yield row
        cursor = page.get("nextCursor")
        if cursor is None:
            return
        if not isinstance(cursor, str) or not cursor or cursor in seen:
            break
        seen.add(cursor)
    raise ValueError("Codex returned incomplete paginated results.")


def project_matches(row, project):
    roots = row.get("roots") if isinstance(row, dict) else None
    if not isinstance(roots, list):
        return False
    return any(isinstance(rr, dict) and isinstance(rr.get("path"), str) and Path(rr["path"]).is_absolute()
               and os.path.normcase(os.path.normpath(rr["path"])) == os.path.normcase(os.path.normpath(str(project)))
               for rr in roots)
