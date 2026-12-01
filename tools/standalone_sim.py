"""Run Agent Desk SIM or Animation Test Studio in an isolated window, without a desk."""
from argparse import ArgumentParser
from functools import partial
from html import unescape
from hmac import compare_digest
from io import BytesIO
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import sys
from tempfile import NamedTemporaryFile
from threading import Lock
import time
from urllib.parse import urlsplit
import webbrowser


ICON_PATH = Path(__file__).resolve().with_name("desk.ico")
ICON_URL = "/favicon.ico"
VOLUME_URL = "/_agent-desk-sim/volume"
VOLUME_DEFAULTS = {"sim": 100, "studio": 40}


class VolumePreference:
    """One per-mode percentage, independent of a throwaway Chromium origin/profile."""
    def __init__(self, mode, *, local_app_data=None):
        self.volume = VOLUME_DEFAULTS[mode]
        self.token = token_hex(24)
        self._sequence = 0
        self._lock = Lock()
        self._path = None
        data = local_app_data if local_app_data is not None else os.environ.get("LOCALAPPDATA")
        if not data:
            return
        try:
            root = Path(data).resolve(strict=True)
            path = root / "Agentware" / "SIM Preferences" / (mode + "-volume-v1.txt")
            if path.resolve() != path:
                return
            self._path = path
            with path.open("rb") as stream:
                raw = stream.read(4)
            if re.fullmatch(rb"(100|[0-9]{1,2})", raw):
                self.volume = int(raw)
        except (OSError, RuntimeError):
            pass

    def save(self, volume, sequence):
        if (type(volume) is not int or not 0 <= volume <= 100
                or type(sequence) is not int or not 1 <= sequence <= 2**53-1):
            return False
        with self._lock:
            if sequence <= self._sequence:
                return True
            path = self._path
            if path is None:
                return False
            temp = None
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.resolve() != path:
                    return False
                with NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".volume-", delete=False) as stream:
                    temp = Path(stream.name)
                    stream.write(str(volume).encode("ascii"))
                temp.replace(path)
                self._sequence = sequence
                self.volume = volume
                return True
            except (OSError, RuntimeError):
                return False
            finally:
                if temp:
                    try:
                        temp.unlink(missing_ok=True)
                    except OSError:
                        pass

    def fragment(self):
        return f"#agentdesk-volume-v1={self.token}.{self.volume}"


def native_error(message):
    import ctypes
    box = ctypes.WinDLL("user32", use_last_error=True).MessageBoxW
    box.argtypes = (ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint)
    box.restype = ctypes.c_int
    return bool(box(None, message, "Agent Desk app window", 0x10 | 0x10000))


class LauncherParser(ArgumentParser):
    def exit(self, status=0, message=None):
        if status and message and os.name == "nt" and sys.stderr is None and "--no-open" not in sys.argv:
            try:
                native_error(message.strip()[:1200])
            except (OSError, AttributeError):
                pass
            raise SystemExit(status)
        return super().exit(status, message)


def verify_export(root):
    """Pin one local release and prove its entire closure before opening a window."""
    # -I keeps unrelated Python modules out. Permit this exact shipped sibling.
    sibling = str(Path(__file__).resolve().parent)
    if sibling not in sys.path:
        sys.path.insert(0, sibling)
    from hashlib import sha256
    from viewer_current import CONFIG, ENTRY, MANIFEST, PROFILE, CurrentViewer, read_bounded, valid_pin

    raw = read_bounded(root / MANIFEST, 128_000)
    manifest = json.loads(raw)
    if not isinstance(manifest, dict) or manifest.get('profile') != PROFILE:
        raise ValueError('Invalid Viewer manifest identity.')
    files = manifest.get('files')
    if not isinstance(files, dict) or not 1 <= len(files) <= 1024 or not {ENTRY, CONFIG} <= files.keys():
        raise ValueError('Invalid Viewer manifest file list.')
    digest = sha256(raw).hexdigest()
    valid_pin(manifest.get('sourceCommit'), digest)
    selected = (root, manifest, digest)
    viewer = CurrentViewer(root)
    for name in files:
        viewer.asset(name, selected)
    return viewer, selected, frozenset(files) - {CONFIG}


class StaticOnly(SimpleHTTPRequestHandler):
    def __init__(self, *args, verified, icon, **kwargs):
        self.viewer, self.selected, self.public_files = verified
        self.icon = icon
        super().__init__(*args, directory=str(self.selected[0]), **kwargs)

    def asset_response(self, data, kind):
        from io import BytesIO
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Workshop-Viewer-Commit', self.selected[1]['sourceCommit'])
        self.send_header('X-Workshop-Viewer-Manifest-SHA256', self.selected[2])
        self.end_headers()
        return BytesIO(data)

    def send_head(self):
        if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
            self.send_error(400)
            return None
        url = urlsplit(self.path)
        if url.path == ICON_URL and not (url.query or url.fragment):
            return self.asset_response(self.icon, 'image/x-icon')
        name = url.path.removeprefix('/')
        if not url.path.startswith(('/prototype/', '/assets/')) or name not in self.public_files:
            self.send_error(404)
            return None
        try:
            # Verify the exact bytes we serve, not a separate read of the path.
            data, kind = self.viewer.asset(name, self.selected)
        except (OSError, ValueError):
            self.send_error(503, 'Viewer export changed. Close the app and re-extract the package.')
            return None
        return self.asset_response(data, kind)

    def do_POST(self):
        host = f"127.0.0.1:{self.server.server_port}"
        prefs = getattr(self.server, "native_volume", None)
        if self.path != VOLUME_URL or prefs is None:
            self.send_error(404)
            return
        headers = self.headers
        token = headers.get("X-Agent-Desk-Volume", "")
        if (headers.get("Host") != host or headers.get("Origin") != "http://" + host
                or headers.get("Content-Type") != "application/json"
                or not re.fullmatch(r"[0-9a-f]{48}", token) or not compare_digest(token, prefs.token)):
            self.send_error(403)
            return
        if not re.fullmatch(r"[1-9][0-9]?", headers.get("Content-Length", "")):
            self.send_error(400)
            return
        try:
            self.connection.settimeout(2)
            record = json.loads(self.rfile.read(int(headers["Content-Length"])))
            if not isinstance(record, dict) or record.keys() != {"volume", "sequence"}:
                raise ValueError("Expected one volume preference")
            volume, sequence = record["volume"], record["sequence"]
            if (type(volume) is not int or not 0 <= volume <= 100
                    or type(sequence) is not int or not 1 <= sequence <= 2**53-1):
                raise ValueError("Out-of-range volume preference")
        except (OSError, ValueError):
            self.send_error(400)
            return
        if not prefs.save(volume, sequence):
            self.send_error(503)
            return
        self.send_response(204)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def log_message(self, *_):
        pass


def main():
    parser = LauncherParser(description=__doc__)
    parser.add_argument('--viewer', required=True, type=Path)
    parser.add_argument('--demo', action='store_true', help='Open the regular disconnected simulator instead.')
    parser.add_argument('--no-open', action='store_true', help='Run only the local server without opening an app window.')
    parser.add_argument('--ready', type=Path, help='Optional new file to record the bound URL.')
    args = parser.parse_args()
    try:
        root = args.viewer.resolve(strict=True)
    except OSError:
        parser.error("The selected Agent Desk export folder is missing. Re-extract the guided package.")
    page = 'index.html' if args.demo else 'test-studio.html'
    try:
        verified = verify_export(root)
        if f'prototype/{page}' not in verified[2]:
            raise ValueError('The requested app page is not in this export.')
        html = verified[0].asset(f'prototype/{page}', verified[1])[0].decode('utf-8')
        title_match = re.search(r'<title>([^<>]+)</title>', html)
        title = unescape(title_match[1]).strip() if title_match else ''
    except (OSError, ValueError, TypeError, ImportError) as exc:
        parser.error(f'The Agent Desk Viewer cannot be verified: {exc} '
                     'Re-extract the complete guided package into a new folder and reopen the app.')
    try:
        icon = ICON_PATH.read_bytes()
        if not icon.startswith(b'\x00\x00\x01\x00') or len(icon) > 1_000_000:
            raise ValueError('unexpected icon')
    except (OSError, ValueError):
        parser.error('The packaged Agent Desk briefcase icon is missing or unreadable.')
    handler = partial(StaticOnly, verified=verified, icon=icon)
    try:
        run_server(root, page, handler, args, title)
    except (OSError, RuntimeError, ImportError) as exc:
        # Surface errors after the private app and loopback listener have exited.
        parser.exit(2, f"Agent Desk could not open its app window.\n\n{exc}\n")


def run_server(root, page, handler, args, title):
    mode = 'sim' if args.demo else 'studio'
    # -I keeps unrelated Python modules out. Permit this exact shipped sibling.
    script = Path(__file__).resolve()
    if not args.no_open and os.name == 'nt':
        sys.path.insert(0, str(script.parent))
        from sim_windows import ModeLease, launch_app, relaunch_command
        with ModeLease(mode) as lease:
            if not lease.owned:
                lease.request_focus()
                return
            run_private_server(root, page, handler, args, title, script, mode, lease, launch_app, relaunch_command)
    else:
        with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
            url = app_url(server, page, args.demo)
            if not args.no_open:
                webbrowser.open(url, new=1)
            serve(server, url, ready=args.ready)


def app_url(server, page, demo):
    return f'http://127.0.0.1:{server.server_port}/prototype/{page}' + ('?sim=1' if demo else '')


def run_private_server(root, page, handler, args, title, script, mode, lease, launch_app, relaunch_command):
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
        server.native_volume = VolumePreference(mode)
        url = app_url(server, page, args.demo)
        app = launch_app(url + server.native_volume.fragment(), mode, ICON_PATH, title,
                         rerun=relaunch_command(script, root, args.demo))
        try:
            serve(server, url, ready=args.ready, app=app, activation=lease)
        finally:
            app.close()


def serve(server, url, *, ready=None, app=None, activation=None, clock=time.monotonic):
    last = clock()
    accept = server.get_request
    signaled = False

    def observed_connection():
        nonlocal last
        result = accept()
        last = clock()
        return result

    server.get_request = observed_connection
    server.timeout = 0.25 if app else 1
    while clock() - last < 4 * 3600:
        if app is not None and not app.tick():
            return
        if activation is not None and app.ready and activation.take_focus_request():
            app.activate()
        if ready and not signaled and (app is None or app.ready):
            with ready.open('x', encoding='utf-8') as marker:
                json.dump({'url': url, 'pid': os.getpid()}, marker)
            signaled = True
        server.handle_request()


if __name__ == '__main__':
    main()
