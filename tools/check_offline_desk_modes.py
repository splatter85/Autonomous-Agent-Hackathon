"""Probe installed Sim and Studio without a browser, harness, account or live desk.

Point only at a known guided release, using an independently obtained manifest
SHA-256. No download, enrollment, machine install, credential access or models.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
from http.client import HTTPConnection


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe(root, temp, mode):
    demo = mode == "Sim"
    expected = "/prototype/index.html?sim=1" if demo else "/prototype/test-studio.html"
    target = temp / (mode + ".json")
    args = [sys.executable, "-I", "-B", str(root / "tools/standalone_sim.py"),
            "--viewer", str(root / "visualizer"), "--no-open", "--ready", str(target)]
    if demo:
        args.append("--demo")
    child = subprocess.Popen(args, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise ValueError(f"{mode} exited before readiness: " + child.stderr.read(1500).decode(errors="replace"))
            if target.is_file():
                try:
                    marker = json.loads(target.read_bytes())
                    break
                except json.JSONDecodeError:  # launcher may still be writing its new marker
                    pass
            time.sleep(.10)
        else:
            raise TimeoutError(f"{mode} did not produce a ready marker within 30 seconds.")
        u = urlsplit(marker["url"])
        if (marker["pid"] != child.pid or u.scheme != "http" or u.hostname != "127.0.0.1" or
            not u.port or u.username or u.password or u.fragment or
            u.path + ("?" + u.query if u.query else "") != expected):
            raise ValueError(f"{mode} did not report its expected local URL and process.")
        # Connect directly; never trust system proxies and never follow redirects.
        conn = HTTPConnection("127.0.0.1", u.port, timeout=5)
        try:
            conn.request("GET", expected)
            response = conn.getresponse()
            data = response.read(2_000_001)
            if response.status != 200 or b"</html>" not in data.lower() or len(data) > 2_000_000:
                raise ValueError(f"{mode} failed to serve its HTML: {response.status}.")
            return {"mode": mode, "path": expected, "status": response.status, "bytes": len(data)}
        finally:
            conn.close()
    finally:
        if child.poll() is None:
            child.terminate()
        try:
            child.wait(5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(5)
        child.stderr.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("package", type=Path)
    cli.add_argument("--manifest-sha256", required=True)
    opts = cli.parse_args()
    root = opts.package.resolve(strict=True)
    manifest_path = root / "contest-release.json"
    if not re.fullmatch(r"[0-9a-f]{64}", opts.manifest_sha256) or digest(manifest_path) != opts.manifest_sha256:
        raise ValueError("Unrecognized guided release; no file was executed.")
    release = json.loads(manifest_path.read_bytes())
    if release.get("distribution") != "post-submission-guided":
        raise ValueError("Not a post-submission guided release.")
    # Verify the package closure before running any of its Python code. The
    # isolated launch imports packaged siblings beside the main script.
    for name, row in release["files"].items():
        file = (root / name).resolve(strict=True)
        if not file.is_relative_to(root) or file.stat().st_size != row["bytes"] or digest(file) != row["sha256"]:
            raise ValueError(f"Unverified release file: {name}")
    with tempfile.TemporaryDirectory(prefix="agentdesk-modes-") as scratch:
        rows = [probe(root, Path(scratch), mode) for mode in ("Sim", "Studio")]
    print(json.dumps({"source": release["sourceCommit"], "modes": rows, "probe": "headless HTTP",
                      "liveHarnessTested": False, "guiTested": False}, indent=2))


if __name__ == "__main__":
    main()
