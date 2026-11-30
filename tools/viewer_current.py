"""Select an immutable Viewer release for normal loopback entrypoints."""
from __future__ import annotations

import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit


POINTER = 'current.json'
MANIFEST = 'viewer-release.json'
PROFILE = 'agent-visualizer.static-release.v1'
CONFIG = 'prototype/observation-source.json'
ENTRY = 'prototype/index.html'
RUNTIME_PATH = '/viewer-runtime/'
PAGE_LINKS = {
    ENTRY: (b'href="./music-setup.html"', b'href="/prototype/music-setup.html"'),
    'prototype/music-setup.html': (b'href="./index.html"', b'href="/prototype/"'),
    'prototype/test-studio.html': (b'href="#catalog-heading"', b'href="/prototype/test-studio.html#catalog-heading"'),
}
SHA256 = re.compile(r'[0-9a-f]{64}')
COMMIT = re.compile(r'[0-9a-f]{40}')
RELEASE_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,99}')
ASSET_NAME = re.compile(r'(?:assets|prototype)/(?:[A-Za-z0-9_-][A-Za-z0-9_.-]*/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*')
MAX_ASSET = 20_000_000
TYPES = {'.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json',
         '.html': 'text/html; charset=utf-8'}


def require_plain(path: Path, directory: bool = False) -> None:
    info = path.lstat()
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError('Viewer release contains a redirected or unexpected file.')


def read_bounded(path: Path, limit: int) -> bytes:
    require_plain(path)
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Viewer release file exceeds its size limit.')
    return data


def basename(name: str) -> str:
    if not isinstance(name, str) or not RELEASE_NAME.fullmatch(name):
        raise ValueError('Expected the name of a direct child release folder.')
    return name


def valid_pin(revision: str, digest: str) -> None:
    if (not isinstance(revision, str) or not COMMIT.fullmatch(revision)
            or not isinstance(digest, str) or not SHA256.fullmatch(digest)):
        raise ValueError('Viewer release commit or manifest digest is invalid.')


def manifest_for(root: Path, name: str) -> tuple[Path, bytes]:
    release = root / basename(name)
    require_plain(release, directory=True)
    return release, read_bounded(release / MANIFEST, 128_000)


class CurrentViewer:
    def __init__(self, releases: Path):
        self.root = releases.resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError('Viewer releases root must be a directory.')

    def release(self, name: str, digest: str) -> tuple[Path, dict, str]:
        release, raw = manifest_for(self.root, name)
        if sha256(raw).hexdigest() != digest:
            raise ValueError('Viewer manifest differs from its pointer.')
        manifest = json.loads(raw)
        if (not isinstance(manifest, dict) or manifest.get('profile') != PROFILE
                or not isinstance(manifest.get('files'), dict)
                or not {ENTRY, CONFIG}.issubset(manifest['files'])):
            raise ValueError('Viewer manifest has an invalid identity or file list.')
        valid_pin(manifest.get('sourceCommit'), digest)
        return release, manifest, digest

    def current(self) -> tuple[Path, dict, str]:
        pin = json.loads(read_bounded(self.root / POINTER, 1024))
        if not isinstance(pin, dict) or set(pin) != {'release', 'commit', 'manifestSha256'}:
            raise ValueError('Invalid current Viewer pointer.')
        valid_pin(pin['commit'], pin['manifestSha256'])
        release, manifest, digest = self.release(pin['release'], pin['manifestSha256'])
        if manifest['sourceCommit'] != pin['commit']:
            raise ValueError('Viewer commit differs from its pointer.')
        return release, manifest, digest

    def asset(self, name: str, selected: tuple[Path, dict, str]) -> tuple[bytes, str]:
        if not ASSET_NAME.fullmatch(name) or any(part.endswith('.') for part in name.split('/')):
            raise FileNotFoundError('Not a Viewer asset.')
        release, manifest, _ = selected
        entry = manifest['files'].get(name)
        if entry is None:
            raise FileNotFoundError('Not a managed Viewer asset.')
        if not isinstance(entry, dict) or type(entry.get('bytes')) is not int or not 0 <= entry['bytes'] <= MAX_ASSET:
            raise ValueError('Invalid Viewer asset record.')
        parts = name.split('/')
        for index in range(1, len(parts)):
            require_plain(release.joinpath(*parts[:index]), directory=True)
        path = release.joinpath(*parts)
        try:
            data = read_bounded(path, entry['bytes'])
        except FileNotFoundError as error:
            raise ValueError('Managed Viewer asset is unavailable.') from error
        if len(data) != entry['bytes'] or sha256(data).hexdigest() != entry.get('sha256'):
            raise ValueError('Viewer asset differs from the release manifest.')
        if name == CONFIG and json.loads(data) != {'enabled': False}:
            raise ValueError('Only disabled source defaults can be shared.')
        kind = TYPES.get(path.suffix.lower(), mimetypes.guess_type(path)[0] or 'application/octet-stream')
        return data, kind

    def response(self, path: str, source_config=None, shared_music=None) -> tuple[bytes, str, tuple]:
        versioned = path.startswith(RUNTIME_PATH)
        try:
            if versioned:
                match = re.fullmatch(r'/viewer-runtime/([A-Za-z0-9_-]+)/([0-9a-f]{64})/(.+)', path)
                if match is None:
                    raise FileNotFoundError('Invalid versioned Viewer path.')
                release, digest, name = match.groups()
                selected = self.release(release, digest)
                if name == 'prototype/':
                    name = ENTRY
            else:
                name = ENTRY if path == '/prototype/' else path.removeprefix('/')
                selected = self.current()
        except FileNotFoundError as error:
            if versioned:
                raise
            raise ValueError('Current Viewer release is unavailable.') from error
        release, manifest, digest = selected
        headers = (('X-Workshop-Viewer-Commit', manifest['sourceCommit']),)
        if name == CONFIG and source_config is not None:
            return source_config(), 'application/json', headers
        shared = shared_music('/' + name) if shared_music else None
        if shared is not None:
            body, kind, additional = shared
            return body, kind, headers + additional
        body, kind = self.asset(name, selected)
        if not versioned and name in PAGE_LINKS:
            # Keep the address stable so reload follows current. Relative CSS, JS,
            # assets, and configuration all load from this exact verified release.
            if b'<head>' not in body or b'<base ' in body.lower():
                raise ValueError('Viewer entry page cannot pin its runtime assets.')
            base = f'<head>\n  <base href="{RUNTIME_PATH}{release.name}/{digest}/prototype/">'
            body = body.replace(b'<head>', base.encode('ascii'), 1)
            # Navigation opens the stable entry addresses without changing where
            # the current document loads its modules, styles or embedded Studio.
            body = body.replace(*PAGE_LINKS[name])
        return body, kind, headers


class FixedViewer(CurrentViewer):
    """Serve one exported Viewer, rejecting bytes outside its startup manifest."""

    def __init__(self, folder: Path):
        require_plain(folder, directory=True)
        folder = folder.resolve(strict=True)
        super().__init__(folder.parent)
        self.name = basename(folder.name)
        self.digest = sha256(read_bounded(folder / MANIFEST, 128_000)).hexdigest()
        self.commit = self.current()[1]['sourceCommit']

    def current(self):
        return self.release(self.name, self.digest)

    def release(self, name, digest):
        if (name, digest) != (self.name, self.digest):
            raise FileNotFoundError('Only the fixed Viewer may be served.')
        return super().release(name, digest)

    def response(self, path, source_config=None, shared_music=None):
        return super().response(path, source_config=source_config)

    def audit(self):
        selected = self.current()
        files = selected[1]['files']
        if len(files) > 1024:
            raise ValueError('Too many Viewer assets.')
        for name in files:
            self.asset(name, selected)


def promote(releases: Path, name: str, commit: str) -> dict:
    # The canonical exporter verifies the candidate against Git before the one-file switch.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from visualizer import export_viewer

    root = releases.resolve(strict=True)
    release, raw = manifest_for(root, name)
    checksum = sha256(raw).hexdigest()
    valid_pin(commit, checksum)
    try:
        manifest = export_viewer.supported_manifest(raw)
        if manifest['sourceCommit'] != commit:
            raise ValueError('The release does not match the specified commit.')
        config = export_viewer.read_tree(release, manifest, raw)
    except (export_viewer.ExportError, subprocess.CalledProcessError, KeyError) as error:
        raise ValueError(f'Release verification failed: {error}') from error
    if json.loads(config) != {'enabled': False}:
        raise ValueError('Promote only exports with the disabled observation template.')
    pin = {'release': name, 'commit': commit, 'manifestSha256': checksum}
    with NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n', dir=root, prefix='.viewer-current-',
                            suffix='.tmp', delete=False) as stream:
        pending = Path(stream.name)
        try:
            json.dump(pin, stream, separators=(',', ':'))
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            pending.unlink(missing_ok=True)
            raise
    try:
        os.replace(pending, root / POINTER)
    finally:
        pending.unlink(missing_ok=True)
    return pin


def music_overlay(path: str) -> tuple[bytes, str, tuple] | None:
    try:
        from viewer_music import MANIFEST_ROUTE, MAX_TRACK_BYTES, SHARED_HEADER, find_shared_music
    except ModuleNotFoundError as error:
        if error.name == 'viewer_music':
            return None
        raise
    shared = find_shared_music(path)
    if shared is None:
        return None
    kind = mimetypes.guess_type(shared)[0] or 'application/octet-stream'
    headers = (('Cross-Origin-Resource-Policy', 'same-origin'),)
    if path == MANIFEST_ROUTE:
        headers += (SHARED_HEADER,)
    return read_bounded(shared, MAX_TRACK_BYTES), kind, headers


def standalone_handler(viewer: CurrentViewer, shared_music=music_overlay):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
                self.send_error(421)
                return
            path = urlsplit(self.path).path
            if path == '/':
                self.send_response(302)
                self.send_header('Location', '/prototype/')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                return
            try:
                body, kind, headers = viewer.response(path, shared_music=shared_music)
            except FileNotFoundError:
                self.send_error(404)
                return
            except (OSError, ValueError):
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        do_HEAD = do_GET

    return Handler


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--releases', type=Path, required=True)
    sub = parser.add_subparsers(dest='action', required=True)
    promotion = sub.add_parser('promote')
    promotion.add_argument('--release', required=True)
    promotion.add_argument('--commit', required=True)
    preview = sub.add_parser('serve')
    preview.add_argument('--port', type=int, required=True)
    sub.add_parser('show')
    args = parser.parse_args(argv)
    try:
        if args.action == 'promote':
            print(json.dumps(promote(args.releases, args.release, args.commit)))
            return 0
        viewer = CurrentViewer(args.releases)
        release, manifest, _ = viewer.current()
        if args.action == 'show':
            print(json.dumps({'release': release.name, 'commit': manifest['sourceCommit']}))
            return 0
        with ThreadingHTTPServer(('127.0.0.1', args.port), standalone_handler(viewer)) as server:
            print(f'Viewer preview at http://127.0.0.1:{server.server_port}/prototype/', flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    except (OSError, ValueError) as error:
        print(f'Viewer: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
