"""Acquire the pinned Windows Mailpit binary for the optional Codex desk.

Call only on explicit setup. Returns a file path; does not execute the file,
edit PATH, bind a port, read sign-ins, or install a service.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import http.client
import os
from pathlib import Path
import platform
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
