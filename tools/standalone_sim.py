"""Run the standalone animation studio from a Viewer export, without a desk."""
from argparse import ArgumentParser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import time
from urllib.parse import urlsplit
import webbrowser


class StaticOnly(SimpleHTTPRequestHandler):
    def __init__(self, *args, directory, public_files, **kwargs):
        self.root = directory
        self.public_files = public_files
        super().__init__(*args, directory=str(directory), **kwargs)

    def send_head(self):
        if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
            self.send_error(400)
            return None
        url = urlsplit(self.path)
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
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--viewer', required=True, type=Path)
    parser.add_argument('--demo', action='store_true', help='Open the regular disconnected simulator instead.')
    parser.add_argument('--no-open', action='store_true', help='Check a new server without opening a browser.')
    parser.add_argument('--ready', type=Path, help='Optional new file to record the bound URL.')
    args = parser.parse_args()
    root = args.viewer.resolve(strict=True)
    page = 'index.html' if args.demo else 'test-studio.html'
    try:
        exported = json.loads((root / 'viewer-release.json').read_text(encoding='utf-8'))
        public_files = frozenset(exported['files']) - {'prototype/observation-source.json'}
    except (KeyError, TypeError, OSError, ValueError):
        public_files = frozenset()
    if f'prototype/{page}' not in public_files or not (root / 'prototype' / page).is_file():
        parser.error('Point --viewer at a complete exported Agent Desk visualizer folder.')
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(StaticOnly, directory=root, public_files=public_files)) as server:
        url = f'http://127.0.0.1:{server.server_port}/prototype/{page}'
        if args.ready:
            with args.ready.open('x', encoding='utf-8') as ready:
                json.dump({'url': url, 'pid': os.getpid()}, ready)
        if not args.no_open:
            webbrowser.open(url, new=1)
        last = time.monotonic()
        accept = server.get_request

        def observed_connection():
            nonlocal last
            result = accept()
            last = time.monotonic()
            return result

        server.get_request = observed_connection
        server.timeout = 1
        while time.monotonic() - last < 4 * 3600:
            server.handle_request()


if __name__ == '__main__':
    main()
