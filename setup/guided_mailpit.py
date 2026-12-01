"""Prepare the pinned Windows Mailpit used by both guided harnesses.

Acquisition caches a verified executable. Each desk runs its own loopback
instance with a separate database and pinned endpoints.
"""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass
import hashlib
import http.client
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
import zlib

VERSION = "1.34.0"
RELEASE = "https://github.com/axllent/mailpit/releases/tag/v1.34.0"
_DOWNLOAD = "https://github.com/axllent/mailpit/releases/download/v1.34.0/"
_HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
_CHUNK = 256 * 1024


class MailpitError(RuntimeError):
    """Actionable setup failure; no executable should be launched."""


@dataclass(frozen=True)
class _Pin:
    size: int
    sha: str
    exe_size: int
    exe_sha: str


# Archive SHA256/size: official GitHub Release API. EXE SHA256/size:
# independently measured from each hash-verified release archive.
_PINS = {
    "amd64": _Pin(11288840, "8f080d41374bf22686606374a0a483c8563c1bf29ae078179792392ff8c911d7",
                  29595648, "0408a79287f5fbd5a87f9c8b609b6aa7f262e497f8320cf73322273ac40edfef"),
    "arm64": _Pin(10221047, "59ccb08fb30660e9f0e3f8a721abc32a4aca88ba37cea004ec69940245d8554e",
                  27613184, "6ae466cc912931366b84aaf8cf0ea7383118a00566c7101b272f37bf82f461b9"),
}


def _architecture():
    if platform.system() != "Windows":
        raise MailpitError("The portable Codex Mailpit installer requires Windows x64 or ARM64.")
    machine = (os.environ.get("PROCESSOR_ARCHITEW6432") or platform.machine()).lower()
    arch = {"amd64": "amd64", "x86_64": "amd64", "arm64": "arm64", "aarch64": "arm64"}.get(machine)
    if not arch:
        raise MailpitError("No verified Mailpit build for this processor. Use Windows x64 or ARM64.")
    return arch


def _allowed(url):
    p = urllib.parse.urlsplit(url)
    return (p.scheme == "https" and p.hostname in _HOSTS and not p.username
            and not p.password and p.port in (None, 443))


class _Redirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 4

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed(newurl):
            raise MailpitError("Mailpit download redirected outside the official GitHub release service.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _transfer(src, dest, size, expected_hash, deadline=None):
    h = hashlib.sha256()
    count = 0
    # HTTPResponse.read(n) can wait for repeated slow packets to fill n;
    # read1 returns after a raw read, so the overall deadline is rechecked.
    read = getattr(src, "read1", src.read) if deadline is not None else src.read
    while True:
        if deadline is not None and time.monotonic() >= deadline:
            raise MailpitError("Mailpit download timed out.")
        data = read(min(_CHUNK, size - count + 1))
        if not data:
            break
        count += len(data)
        if count > size:
            raise MailpitError("Mailpit data exceeds the pinned release size.")
        h.update(data)
        if dest is not None:
            dest.write(data)
    if count != size or h.hexdigest() != expected_hash:
        raise MailpitError("Mailpit data does not match the pinned official release (size or SHA-256).")


def _verified(path, pin):
    try:
        if not path.is_file() or path.stat().st_size != pin.exe_size:
            return False
        with path.open("rb") as src:
            _transfer(src, None, pin.exe_size, pin.exe_sha)
        return True
    except (OSError, MailpitError):
        return False


def _download(url, dest, pin):
    req = urllib.request.Request(url, headers={"User-Agent": "AgentDesk-Guided-Setup/1",
                                              "Accept-Encoding": "identity"})
    opener = urllib.request.build_opener(_Redirects())
    deadline = time.monotonic() + 90
    with opener.open(req, timeout=12) as response, dest.open("xb") as out:
        if not _allowed(response.geturl()) or response.status != 200:
            raise MailpitError("Mailpit download did not return a GitHub release asset.")
        advertised = response.headers.get("Content-Length")
        if advertised is not None and advertised != str(pin.size):
            raise MailpitError("Mailpit download returned an unexpected length.")
        _transfer(response, out, pin.size, pin.sha, deadline)


def _extract(archive, out, notice, pin):
    # Select exact members and never unpack arbitrary paths from the archive.
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if names.count("mailpit.exe") != 1 or names.count("LICENSE") != 1:
            raise MailpitError("Verified Mailpit archive does not have the expected layout.")
        exe = z.getinfo("mailpit.exe")
        license_info = z.getinfo("LICENSE")
        if exe.file_size != pin.exe_size or not 0 < license_info.file_size <= 16_384:
            raise MailpitError("Unexpected contents in the verified Mailpit archive.")
        with z.open(exe) as src, out.open("xb") as dest:
            _transfer(src, dest, pin.exe_size, pin.exe_sha)
        notice.write_bytes(z.read(license_info))


def _cache_folder(cache_dir, arch):
    base = (Path(cache_dir) if cache_dir is not None else
            Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
            / "Agent Desk" / "tools" / "mailpit")
    return base.absolute() / ("v" + VERSION) / arch


def cached_mailpit(*, cache_dir=None) -> Path | None:
    """Resolve verified existing executable without downloads, writes, or execution."""
    try:
        arch = _architecture()
    except MailpitError:
        return None
    pin = _PINS[arch]
    configured = os.environ.get("AGENTWARE_MAILPIT_EXE")
    if configured:
        existing = Path(configured)
        if existing.is_absolute() and _verified(existing, pin):
            return existing
    cached = _cache_folder(cache_dir, arch) / "mailpit.exe"
    return cached if _verified(cached, pin) else None


def ensure_mailpit(*, cache_dir=None, progress=None) -> Path:
    """Return an absolute hash-verified mailpit.exe; report progress via callable(str).

    cache_dir is an optional *base directory*; a version/architecture subfolder
    is always appended. AGENTWARE_MAILPIT_EXE, when set to a verified absolute
    path, also supports pre-staged/offline use. No global environment changes.
    """
    arch = _architecture()
    pin = _PINS[arch]
    url = _DOWNLOAD + f"mailpit-windows-{arch}.zip"
    def report(s):
        if progress is not None:
            progress(s)
    existing = cached_mailpit(cache_dir=cache_dir)
    if existing is not None:
        report("Using verified existing Mailpit.")
        return existing
    folder = _cache_folder(cache_dir, arch)
    exe = folder / "mailpit.exe"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder, prefix="stage-") as temp:
            tmp = Path(temp)
            report(f"Downloading official Mailpit {VERSION} for Windows {arch} (about 11 MB)…")
            _download(url, tmp / "archive.zip", pin)
            _extract(tmp / "archive.zip", tmp / "mailpit.exe", tmp / "LICENSE", pin)
            os.replace(tmp / "LICENSE", folder / "LICENSE")
            # A concurrent setup may have published / started the exact binary.
            if not _verified(exe, pin):
                try:
                    os.replace(tmp / "mailpit.exe", exe)
                except PermissionError:
                    if not _verified(exe, pin):
                        raise
        report("Portable Mailpit is verified and ready.")
        return exe
    except (OSError, ValueError, MailpitError, zipfile.BadZipFile, zlib.error,
            http.client.HTTPException, EOFError) as error:
        raise MailpitError(
            f"Could not prepare portable Mailpit: {error} "
            f"For offline setup, download mailpit-windows-{arch}.zip from {RELEASE}, "
            f"extract mailpit.exe to {exe}, then retry. No PATH change is needed."
        ) from error


PORTABLE_STATE = '.start/portable-mailpit.json'
COMPOSE_STATE = '.start/judge-compose-project.json'


def uses_compose(desk: Path, requested: bool = False) -> bool:
    """Keep an existing mailbox with its original backend."""
    return not (desk / PORTABLE_STATE).exists() and (
        requested or (desk / COMPOSE_STATE).exists() or (desk / 'mail.json').exists()
    )


def _desk_identity(desk: Path) -> str:
    info = desk.stat()
    identity = (f"{os.path.normcase(str(desk.resolve()))}|{info.st_dev}|{info.st_ino}|"
                f"{getattr(info, 'st_birthtime_ns', '')}")
    return hashlib.sha256(identity.encode()).hexdigest()


def reserve_ports(smtp_port, http_port):
    """Reserve two distinct loopback ports, asking Windows when Setup did not pin them."""
    with ExitStack() as stack:
        ports = {}
        for label, port in sorted((('smtp', smtp_port), ('http', http_port)),
                                  key=lambda entry: entry[1] is None):
            probe = stack.enter_context(socket.socket())
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            probe.bind(('127.0.0.1', port or 0))
            ports[label] = probe.getsockname()[1]
        return ports


def owns_mailpit(record, process_started, owns_loopback_ports):
    """Compare process creation time on both sides of the Windows listener readback."""
    pid, since = record.get('pid'), record.get('started')
    return (type(pid) is int and pid > 0 and type(since) is int and since > 0
            and process_started(pid) == since
            and owns_loopback_ports(pid, (record['http'], record['smtp']))
            and process_started(pid) == since)


def mailpit_command(executable, database, ports, *, recipients=None):
    env = {name: value for name, value in os.environ.items()
           if not name.upper().startswith(('MP_', 'MAILPIT_'))}
    command = [
        str(executable), '--listen', f"127.0.0.1:{ports['http']}",
        '--smtp', f"127.0.0.1:{ports['smtp']}", '--database', str(database),
        '--disable-version-check', '--smtp-disable-rdns', '--max', '0',
    ]
    if recipients:
        command.extend(('--smtp-allowed-recipients', recipients))
    return command, env


def start_portable(executable, database, log_path, record, *,
                   process_started, owns_loopback_ports, publish, recipients=None):
    """Launch one retained instance with both ports verified before it is usable."""
    if owns_mailpit(record, process_started, owns_loopback_ports):
        return record
    pid, since = record.get('pid'), record.get('started')
    if type(since) is int and since > 0 and process_started(pid) == since:
        raise MailpitError("This desk's Mailpit process is running without its recorded loopback listeners.")

    command, env = mailpit_command(executable, database, record, recipients=recipients)
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    with log_path.open('ab') as log:
        child = subprocess.Popen(command, cwd=database.parent, env=env, stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=subprocess.STDOUT, creationflags=flags)
    ready = False
    try:
        since = process_started(child.pid)
        if since is None:
            raise MailpitError(f'Mailpit exited before its process identity could be verified. See {log_path}.')
        current = dict(record, pid=child.pid, started=since)
        publish(current)
        deadline = time.monotonic() + 8
        while child.poll() is None and time.monotonic() < deadline:
            if owns_mailpit(current, process_started, owns_loopback_ports):
                ready = True
                return current
            time.sleep(0.1)
        raise MailpitError(f'Mailpit could not open both recorded loopback ports. See {log_path}.')
    finally:
        if not ready and child.poll() is None:
            child.terminate()
            child.wait(timeout=5)


def _start_desk_mailpit(folder, executable, ports, record):
    # Use the same native process and listener checks as the Windows Viewer launcher.
    from launch import owns_viewer_listener, process_started
    from local_files import write_json

    return start_portable(
        executable, folder / 'mailpit.db', folder / 'mailpit.log', dict(record, **ports),
        process_started=process_started,
        owns_loopback_ports=lambda pid, values: all(owns_viewer_listener(pid, port) for port in values),
        publish=lambda current: write_json(folder / 'portable-mailpit.json', current, replace=True),
    )


def stop_portable(record, process_started, owns_loopback_ports):
    """Stop only the verified live process bound to this receipt and wait for exit."""
    if not owns_mailpit(record, process_started, owns_loopback_ports):
        raise MailpitError("Could not verify this desk's Mailpit and both loopback listeners.")
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetProcessTimes.argtypes = (wintypes.HANDLE, *([ctypes.POINTER(wintypes.FILETIME)] * 4))
    kernel.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    # Query, terminate and wait on one handle so a reused PID cannot redirect termination.
    handle = kernel.OpenProcess(0x1000 | 0x0001 | 0x100000, False, record['pid'])
    if not handle:
        raise MailpitError("Could not open this desk's verified Mailpit for shutdown.")
    try:
        created, ended, kernel_time, user_time = (wintypes.FILETIME() for _ in range(4))
        if (not kernel.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(ended),
                                      ctypes.byref(kernel_time), ctypes.byref(user_time))
                or ((created.dwHighDateTime << 32) | created.dwLowDateTime) != record['started']
                or not owns_mailpit(record, process_started, owns_loopback_ports)):
            raise MailpitError("Mailpit process identity changed during shutdown.")
        if not kernel.TerminateProcess(handle, 0) or kernel.WaitForSingleObject(handle, 5000) != 0:
            raise MailpitError("Mailpit shutdown could not be confirmed.")
    finally:
        kernel.CloseHandle(handle)


def ensure_desk(desk: Path, smtp_port=None, http_port=None, *, install=False) -> dict:
    """Create or recover one Hermes mailbox, without attaching to another process."""
    from local_files import is_redirected, local_directory, serialized, write_json
    import sqlite3

    try:
        for port in (smtp_port, http_port):
            if port is not None and (type(port) is not int or not 1024 <= port <= 65535):
                raise ValueError('Mailpit ports must be between 1024 and 65535')
        if smtp_port is not None and smtp_port == http_port:
            raise ValueError('Mailpit SMTP and HTTP ports must differ')
        folder = local_directory(desk / '.start', create=True)
        record_path = desk / PORTABLE_STATE
        config_path = desk / 'mail.json'
        paths = [record_path, config_path, *(folder / name for name in
                 ('mailpit.db', 'mailpit.db-wal', 'mailpit.db-shm', 'mailpit.log'))]
        if any(is_redirected(path) for path in paths):
            raise ValueError('redirected mailbox file')
        with serialized(folder, 'portable-mailpit.lock'):
            identity = _desk_identity(desk)
            first_start = not record_path.exists()
            if not first_start:
                record = json.loads(record_path.read_bytes())
                if not isinstance(record, dict) or record.get('desk') != identity:
                    raise ValueError('Mailpit record belongs to a different desk folder')
                ports = {name: record[name] for name in ('smtp', 'http')}
                if (any(type(port) is not int or not 1024 <= port <= 65535 for port in ports.values())
                        or ports['smtp'] == ports['http']):
                    raise ValueError('invalid portable Mailpit port record')
                if ((smtp_port is not None and smtp_port != ports['smtp'])
                        or (http_port is not None and http_port != ports['http'])):
                    raise ValueError('this desk already has different Mailpit ports')
            else:
                if config_path.exists() or (desk / COMPOSE_STATE).exists():
                    raise ValueError('this desk already has a different mailbox')
                ports = reserve_ports(smtp_port, http_port)
                record = dict(ports, desk=identity)
            wanted = {'smtp_host': '127.0.0.1', 'smtp_port': ports['smtp'],
                      'mailpit_http': f"http://127.0.0.1:{ports['http']}"}
            if config_path.exists() and json.loads(config_path.read_bytes()) != wanted:
                raise ValueError("mail.json does not match this desk's portable Mailpit")
            executable = ensure_mailpit() if install else cached_mailpit()
            if executable is None:
                raise MailpitError('Verified portable Mailpit is missing. Reopen Agent Desk Setup to repair it.')
            if first_start:
                write_json(record_path, record, replace=True)
            try:
                _start_desk_mailpit(folder, executable, ports, record)
            except (MailpitError, OSError):
                if first_start and not config_path.exists():
                    # A failed first spawn has no published endpoints. A retry may choose new free ports.
                    record_path.unlink(missing_ok=True)
                raise
            if not config_path.exists():
                write_json(config_path, wanted, replace=True)
            return {name: f'127.0.0.1:{port}' for name, port in ports.items()}
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError) as exc:
        raise MailpitError(f'Could not prepare this desk’s portable Mailpit: {exc}') from None
