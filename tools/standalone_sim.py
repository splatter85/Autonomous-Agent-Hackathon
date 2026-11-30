"""Run Agent Desk SIM or Animation Test Studio in an isolated window, without a desk."""
from argparse import ArgumentParser
from functools import partial
from html import unescape
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit
import webbrowser


ICON_PATH = Path(__file__).resolve().with_name("desk.ico")
ICON_URL = "/favicon.ico"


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


class StaticOnly(SimpleHTTPRequestHandler):
    def __init__(self, *args, directory, public_files, icon, **kwargs):
        self.root = directory
        self.public_files = public_files
        self.icon = icon
        super().__init__(*args, directory=str(directory), **kwargs)

    def send_head(self):
        if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
            self.send_error(400)
            return None
        url = urlsplit(self.path)
        if url.path == ICON_URL and not (url.query or url.fragment):
            from io import BytesIO
            self.send_response(200)
            self.send_header('Content-Type', 'image/x-icon')
            self.send_header('Content-Length', str(len(self.icon)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            return BytesIO(self.icon)
        if not url.path.startswith(('/prototype/', '/assets/')):
            self.send_error(404)
            return None
        target = Path(self.translate_path(self.path)).resolve()
        if (not target.is_relative_to(self.root) or not target.is_file()
                or target.relative_to(self.root).as_posix() not in self.public_files):
            self.send_error(404)
            return None
        return super().send_head()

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
        exported = json.loads((root / 'viewer-release.json').read_text(encoding='utf-8'))
        public_files = frozenset(exported['files']) - {'prototype/observation-source.json'}
    except (KeyError, TypeError, OSError, ValueError):
        public_files = frozenset()
    if f'prototype/{page}' not in public_files or not (root / 'prototype' / page).is_file():
        parser.error('Point --viewer at a complete exported Agent Desk visualizer folder.')
    try:
        icon = ICON_PATH.read_bytes()
        if not icon.startswith(b'\x00\x00\x01\x00') or len(icon) > 1_000_000:
            raise ValueError('unexpected icon')
    except (OSError, ValueError):
        parser.error('The packaged Agent Desk briefcase icon is missing or unreadable.')
    handler = partial(StaticOnly, directory=root, public_files=public_files, icon=icon)
    try:
        run_server(root, page, handler, args)
    except (OSError, RuntimeError, ImportError) as exc:
        # Surface errors after the private app and loopback listener have exited.
        parser.exit(2, f"Agent Desk could not open its app window.\n\n{exc}\n")


def run_server(root, page, handler, args):
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
        url = f'http://127.0.0.1:{server.server_port}/prototype/{page}' + ('?sim=1' if args.demo else '')
        app = None
        if not args.no_open and os.name == 'nt':
            # -I keeps unrelated Python modules out. Permit this exact shipped sibling.
            script = Path(__file__).resolve()
            sys.path.insert(0, str(script.parent))
            from sim_windows import launch_app, relaunch_command
            html = (root / 'prototype' / page).read_text(encoding='utf-8')
            title = re.search(r'<title>([^<>]+)</title>', html)
            title = unescape(title[1]).strip() if title else ''
            app = launch_app(url, 'sim' if args.demo else 'studio', ICON_PATH, title,
                             rerun=relaunch_command(script, root, args.demo))
        elif not args.no_open:
            webbrowser.open(url, new=1)
        try:
            serve(server, url, ready=args.ready, app=app)
        finally:
            if app is not None:
                app.close()


def serve(server, url, *, ready=None, app=None, clock=time.monotonic):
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
        if ready and not signaled and (app is None or app.ready):
            with ready.open('x', encoding='utf-8') as marker:
                json.dump({'url': url, 'pid': os.getpid()}, marker)
            signaled = True
        server.handle_request()


if __name__ == '__main__':
    main()
