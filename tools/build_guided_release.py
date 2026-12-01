"""Build or verify the Windows *post-submission* ZIP. Never launch a desk.

Input: one committed post-deadline revision, not an extracted ZIP or a home.
Verification reads ZIP entries directly; it never extracts or executes them.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PureWindowsPath
import re
import sys
import tempfile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo
import subprocess

import native_setup_builder as native

ROOT = Path(__file__).resolve().parents[1]
FROZEN = 'd7a44483416a4d617fc6b55a6d7a768f76104573'
POLICY = 'release/guided-package.json'
CONTEST = 'release/contest-package.json'
MANIFEST = 'contest-release.json'
VIEWER = 'visualizer/viewer-release.json'
PIN = re.compile('[0-9a-f]{40}')
DEFAULT_REQUIRED = ('Start Agent Desk Setup.cmd', 'Setup.cmd', 'README.md', 'setup/guided_setup.py', 'setup/guided_runtime.py',
                    'setup/guided_codex.py', 'setup/guided_mailpit.py', 'codex/Setup.cmd', 'codex/tools/guided_native.py',
                    'visualizer/prototype/index.html', VIEWER)


def need(truth, msg):
    if not truth:
        raise ValueError(msg)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args, data=None):
    return subprocess.run(['git', '--no-replace-objects', '-C', str(ROOT), *args],
                          check=True, capture_output=True, input=data).stdout


def commit_blob(commit, path):
    return git('cat-file', 'blob', commit + ':' + path)


def path_ok(path):
    parts = path.split('/')
    return (not PureWindowsPath(path).drive and not any(c in path for c in '\\:<>"|?*')
            and not any(ord(c) < 32 for c in path)
            and all(p and p not in {'.', '..'} and not p.endswith((' ', '.'))
                    and p.split('.')[0].upper() not in {'CON', 'PRN', 'AUX', 'NUL', 'CONIN$', 'CONOUT$',
                      *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}
                    for p in parts))


def verify(path, commit, expected_archive_hash=None, required=DEFAULT_REQUIRED):
    need(PIN.fullmatch(commit) and commit != FROZEN, 'Supply the full post-submission commit.')
    with path.open('rb') as raw:
        archive_hash = hashlib.file_digest(raw, 'sha256').hexdigest()
        if expected_archive_hash is not None:
            need(archive_hash == expected_archive_hash.lower(), 'ZIP differs from expected SHA-256.')
        raw.seek(0)
        with ZipFile(raw) as z:
            rows = z.infolist()
            names = {i.filename for i in rows}
            need(len({i.filename.casefold() for i in rows}) == len(rows), 'Duplicate Windows ZIP path.')
            need(len(rows) <= 12000 and sum(i.file_size for i in rows) < 2_000_000_000,
                 'ZIP exceeds the package size/file count envelope.')
            need(all(path_ok(i.filename) and not i.is_dir() and i.file_size < 128_000_000
                     and i.external_attr >> 28 in (0, 8) for i in rows), 'Unexpected ZIP member type, path or size.')
            need(set(required) | {MANIFEST, VIEWER} <= names, 'Missing required root installer or payload: ' +
                 ', '.join(sorted((set(required) | {MANIFEST, VIEWER}) - names)))
            need(z.getinfo(MANIFEST).file_size < 4_000_000 and z.getinfo(VIEWER).file_size < 4_000_000,
                 'Release manifest too large.')
            manifest = json.loads(z.read(MANIFEST))
            need(manifest['profile'] == 'agentdesk.contest-release.v1' and
                 manifest['distribution'] == 'post-submission-guided' and manifest['sourceCommit'] == commit
                 and manifest['originalContestCommit'] == FROZEN, 'Wrong artifact identity.')
            files = manifest['files']
            need(set(files) | {MANIFEST} == names and MANIFEST not in files, 'Unlisted member or missing manifest member.')
            for name, row in files.items():
                info = z.getinfo(name)
                need(info.file_size == row['bytes'], 'Wrong size: ' + name)
                with z.open(info) as member:
                    need(hashlib.file_digest(member, 'sha256').hexdigest() == row['sha256'], 'Wrong bytes: ' + name)
            bootstrap = manifest.get('nativeBootstrap')
            if bootstrap is None:
                need(native.EXE not in names, 'Native executable lacks release metadata.')
            else:
                need(isinstance(bootstrap, dict) and bootstrap.get('profile') == native.PROFILE
                     and bootstrap.get('entry') == native.EXE and bootstrap.get('generator') == native.BUILDER
                     and bootstrap.get('signature') == 'unsigned-preview'
                     and native.EXE in files and set(native.INPUTS) <= files.keys()
                     and files['README.md'].get('sourcePath') == native.GUIDE
                     and re.fullmatch('[a-f0-9]{64}', bootstrap.get('compilerSha256') or '')
                     and bootstrap.get('inputSha256') == {name: files[name]['sha256'] for name in native.INPUTS}
                     and native.gui_pe(z.read(native.EXE)),
                     'Native bootstrap metadata or executable is not valid.')
            view_bytes = z.read(VIEWER)
            viewer = json.loads(view_bytes)
            need(viewer.get('profile') == 'agent-visualizer.static-release.v1' and
                 digest(view_bytes) == manifest['viewerManifestSha256'] and
                 viewer['exporterSourceCommit'] == viewer['sourceCommit'] == commit,
                 'Viewer pin does not match the guided source commit.')
            need({n for n in names if n.startswith('visualizer/')} ==
                 {VIEWER} | {'visualizer/' + n for n in viewer['files']}, 'Unexpected or missing Viewer files.')
            for n, row in viewer['files'].items():
                outer = files['visualizer/' + n]
                need(all(outer[k] == row[k] for k in ('bytes', 'sha256', 'gitBlob')), 'Viewer member differs: ' + n)
    return {'status': 'verified-package-bytes', 'sourceCommit': commit, 'zipSha256': archive_hash,
            'viewerSha256': digest(view_bytes), 'fileCount': len(names),
            'liveInstall': 'not exercised by artifact verification',
            **({'nativeBootstrap': bootstrap['signature']} if bootstrap else {})}


def build(commit, output, *, native_bootstrap=False):
    need(PIN.fullmatch(commit) and commit != FROZEN, 'Use a full post-submission commit, not the frozen tag.')
    need(git('rev-parse', 'HEAD^{commit}').decode().strip() == commit, 'Check out the selected revision first.')
    git('merge-base', '--is-ancestor', FROZEN, commit)
    dependencies = ('tools/build_guided_release.py', 'tools/export_contest_release.py',
                    'visualizer/export_viewer.py', 'tools/push_gate.py')
    for source in dependencies + ((native.BUILDER,) if native_bootstrap else ()):
        need((ROOT / source).read_bytes().replace(b'\r\n', b'\n') ==
             commit_blob(commit, source).replace(b'\r\n', b'\n'), 'Uncommitted packager dependency: ' + source)

    # Reuse the frozen project's file-selection and canonical Viewer export rules.
    # No checkout/development directories, populated desks or enclosing machine files are zipped.
    import export_contest_release as base
    view = base.module('guided_view_export', ROOT / 'visualizer/export_viewer.py')
    scanner = base.module('guided_scan', ROOT / 'tools/push_gate.py')
    original, extension = (commit_blob(commit, p) for p in (CONTEST, POLICY))
    policy = json.loads(extension)
    need(policy['profile'] == 'agentdesk.guided-package-policy.v1' and policy['extends'] == CONTEST, 'Unknown release policy.')
    mapping = base.selected_paths(commit, json.loads(original))
    mapping.update((p, p) for p in policy['files'])
    mapping.update(policy['mappedFiles'])
    if native_bootstrap:
        mapping.update((p, p) for p in native.INPUTS)
        mapping['README.md'] = native.GUIDE
    tree = {}
    for row in git('ls-tree', '-rz', commit).split(b'\0'):
        if row:
            metadata, key = row.split(b'\t', 1)
            tree[key.decode('utf8')] = metadata.split()
    ids = []
    for dst, source in mapping.items():
        item = tree.get(source)
        need(path_ok(dst) and path_ok(source) and item and item[0] in (b'100644', b'100755') and item[1] == b'blob',
             'Unsafe or missing committed file: ' + source)
        ids.append(item[2])
    stream = io.BytesIO(git('cat-file', '--batch', data=b'\n'.join(ids) + b'\n'))
    entries, content = {}, {}
    for (name, source), oid in zip(mapping.items(), ids):
        got, kind, raw_size = stream.readline().split()
        data = stream.read(int(raw_size))
        need(got == oid and kind == b'blob' and len(data) == int(raw_size) and stream.read(1) == b'\n',
             'Incomplete source object: ' + source)
        content[name] = data
        entries[name] = {'sourcePath': source, 'gitBlob': oid.decode(), 'bytes': len(data), 'sha256': digest(data)}
    viewer_content, viewer_base = view.payload(commit)
    viewer_bytes = view.encoded(view.release_manifest(viewer_base, view.running_exporter()))
    for name, data in viewer_content.items():
        target = 'visualizer/' + name
        need(target not in content, 'Collision with managed Viewer: ' + target)
        content[target] = data
        entries[target] = dict(viewer_base['files'][name], sourcePath=target)
    content[VIEWER] = viewer_bytes
    entries[VIEWER] = {'generatedBy': 'visualizer/export_viewer.py', 'sourceCommit': commit,
                       'bytes': len(viewer_bytes), 'sha256': digest(viewer_bytes)}
    manifest = {'profile': 'agentdesk.contest-release.v1', 'distribution': 'post-submission-guided',
                'sourceCommit': commit, 'originalContestCommit': FROZEN, 'policySha256': digest(original),
                'guidedPolicySha256': digest(extension), 'viewerManifestSha256': digest(viewer_bytes), 'files': entries}
    if native_bootstrap:
        native_bytes, native_meta = native.build(content)
        need(native.EXE not in content, 'Native bootstrap path collides with an existing member.')
        content[native.EXE] = native_bytes
        entries[native.EXE] = {'generatedBy': native.BUILDER, 'sourceCommit': commit,
                               'bytes': len(native_bytes), 'sha256': digest(native_bytes)}
        manifest['nativeBootstrap'] = native_meta
    content[MANIFEST] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
    user, host = scanner.user_path_pattern(), scanner.host_pattern()
    for name, data in content.items():
        need(not ((scanner.HELD_NAMES.search(name) and not scanner.HELD_OK.search(name)) or
                  scanner.HERMES_CONFIG.search(name)), 'Protected filename: ' + name)
        for reason, line in scanner.scan(data, user, host):
            raise ValueError(f'Package scan: {reason} {name} line {line} (value suppressed).')

    output = output.resolve()
    need(output.suffix.lower() == '.zip' and output.parent.is_dir()
         and not output.is_relative_to(ROOT) and not output.exists(), 'Choose a NEW .zip outside the source checkout.')
    with tempfile.TemporaryDirectory(prefix='agentdesk-guided-', dir=output.parent) as scratch:
        candidate = Path(scratch) / 'staged.zip'
        with ZipFile(candidate, 'x') as z:
            for name, data in sorted(content.items()):
                info = ZipInfo(name, (2026, 11, 30, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                z.writestr(info, data, ZIP_DEFLATED, compresslevel=3)
        receipt = verify(candidate, commit, required=set(policy['required']) | set(DEFAULT_REQUIRED))
        # Same-volume, create-only commit point. Never overwrite a release or leave a partial final ZIP.
        if os.name == 'nt':
            candidate.rename(output)
        else:
            os.link(candidate, output)
    return dict(receipt, zip=str(output))


if __name__ == '__main__':
    arg = argparse.ArgumentParser(description=__doc__)
    mode = arg.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build', type=Path, metavar='NEW_ZIP')
    mode.add_argument('--verify', type=Path, metavar='ZIP')
    arg.add_argument('--commit', required=True, help='Expected full post-submission Git SHA')
    arg.add_argument('--sha256', help='Trusted digest for an existing ZIP; meaningful with --verify')
    arg.add_argument('--native-bootstrap', action='store_true',
                     help='build an opt-in unsigned Windows first-window preview')
    a = arg.parse_args()
    if a.native_bootstrap and not a.build:
        arg.error('--native-bootstrap is only for --build')
    if a.build and a.sha256:
        arg.error('--sha256 is only for --verify')
    try:
        print(json.dumps(build(a.commit, a.build, native_bootstrap=a.native_bootstrap)
                         if a.build else verify(a.verify, a.commit, a.sha256), indent=2))
    except (ValueError, TypeError, KeyError, OSError, BadZipFile, subprocess.CalledProcessError) as failure:
        sys.exit('Guided package failed: ' + str(failure))
