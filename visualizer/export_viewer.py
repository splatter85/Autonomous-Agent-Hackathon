"""Copy the canonical static viewer from one immutable Git commit into a release directory."""
import argparse
import ctypes
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = 'viewer-release.json'
CONFIG = 'prototype/observation-source.json'
PROFILE = 'agent-visualizer.static-release.v1'
TOOL_VERSION = 1
LEGACY_EXPORTER_BLOB = '029b2e37abff8211c872f56d2e3d9ad4dca0843b'


class ExportError(Exception):
    pass


def git(*args, data=None):
    return subprocess.run(['git', '--no-replace-objects', '-C', str(ROOT), *args],
                          input=data, capture_output=True, check=True).stdout


def digest(data):
    return sha256(data).hexdigest()


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + '\n').encode('utf-8')


def verify_commit(revision):
    if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ExportError('Use a full lowercase 40-character Git commit ID.')
    if git('cat-file', '-t', revision).strip() != b'commit':
        raise ExportError('The revision must identify a commit.')
    return revision


def payload(revision):
    verify_commit(revision)
    listing = git('cat-file', 'blob', revision + ':visualizer/release-files.txt')
    names = listing.decode('utf-8').splitlines()
    if not names or len(set(p.casefold() for p in names)) != len(names):
        raise ExportError('The pinned release list is empty or contains duplicate paths.')
    tree = {}
    for line in git('ls-tree', '-rz', revision, '--', 'visualizer').split(b'\0'):
        if line:
            metadata, rawpath = line.split(b'\t', 1)
            tree[rawpath.decode('utf-8')] = metadata.split()
    blob_ids = []
    for name in names:
        path = PurePosixPath(name)
        if (not re.fullmatch(r'(?:assets|prototype)/[A-Za-z0-9_./-]+', name)
                or path.as_posix() != name or '..' in path.parts
                or any(part.startswith('.') or part.endswith('.') for part in path.parts)):
            raise ExportError('Invalid release path in the selected commit.')
        node = tree.get('visualizer/' + name)
        if not node or node[0] not in (b'100644', b'100755') or node[1] != b'blob':
            raise ExportError('Missing or non-regular release file: ' + name)
        blob_ids.append(node[2])
    if CONFIG not in names or 'prototype/index.html' not in names:
        raise ExportError('Pinned list must include the viewer entry point and its source template.')
    stream = BytesIO(git('cat-file', '--batch', data=b'\n'.join(blob_ids) + b'\n'))
    contents, files = {}, {}
    for name, oid in zip(names, blob_ids):
        actual_oid, kind, raw_size = stream.readline().split()
        size = int(raw_size)
        value = stream.read(size)
        if actual_oid != oid or kind != b'blob' or len(value) != size or stream.read(1) != b'\n':
            raise ExportError('Incomplete Git object read for ' + name)
        contents[name] = value
        files[name] = {'bytes': size, 'sha256': digest(value), 'gitBlob': oid.decode('ascii')}
    template = json.loads(contents[CONFIG])
    if not isinstance(template, dict) or set(template) != {'enabled'} or template['enabled'] is not False:
        raise ExportError('The canonical observation source template must be disabled.')
    return contents, {'profile': PROFILE, 'sourceCommit': revision, 'entryOwnedConfig': CONFIG,
                      'releaseListSha256': digest(listing), 'files': files}


def exporter_forms(tool_commit):
    verify_commit(tool_commit)
    blob = git('rev-parse', '--verify', tool_commit + ':visualizer/export_viewer.py').decode().strip()
    source = git('cat-file', 'blob', blob)
    forms = {'git': digest(source)}
    lf = source.replace(b'\r\n', b'\n')
    crlf = lf.replace(b'\n', b'\r\n')
    if b'\r' not in lf and source in (lf, crlf):
        if lf != source:
            forms['lf'] = digest(lf)
        if crlf != source:
            forms['crlf'] = digest(crlf)
    return blob, forms


def running_exporter():
    commit = git('rev-parse', '--verify', 'HEAD^{commit}').decode().strip()
    blob, forms = exporter_forms(commit)
    actual = digest(Path(__file__).read_bytes())
    for form, checksum in forms.items():
        if checksum == actual:
            return {'exporterVersion': TOOL_VERSION, 'exporterSourceCommit': commit,
                    'exporterGitBlob': blob, 'exporterCheckoutForm': form, 'exporterSha256': actual}
    raise ExportError('The running exporter differs from the committed tool. Use a committed checkout.')


def release_manifest(base, tool):
    result = dict(base, **tool)
    if 'exporterSourceCommit' in tool:
        result['manifestFieldsSha256'] = digest(encoded(result))
    return result


def supported_manifest(raw):
    obj = json.loads(raw)
    if not isinstance(obj, dict) or obj.get('profile') != PROFILE or obj.get('exporterVersion') != TOOL_VERSION:
        raise ExportError('Destination does not contain a supported release manifest.')
    _, base = payload(obj['sourceCommit'])
    if 'exporterSourceCommit' in obj:
        commit = obj['exporterSourceCommit']
        blob, forms = exporter_forms(commit)
        form = obj.get('exporterCheckoutForm')
        if form not in forms:
            raise ExportError('Unrecognized exporter checkout form.')
        tool = {'exporterVersion': TOOL_VERSION, 'exporterSourceCommit': commit,
                'exporterGitBlob': blob, 'exporterCheckoutForm': form, 'exporterSha256': forms[form]}
    else:
        # The first v1 candidate predates a separate tool pin. Its exact source blob is known.
        blob, forms = exporter_forms(obj['sourceCommit'])
        if blob != LEGACY_EXPORTER_BLOB or obj.get('exporterSha256') not in forms.values():
            raise ExportError('Legacy exporter fingerprint differs from its known source.')
        tool = {'exporterVersion': TOOL_VERSION, 'exporterSha256': obj['exporterSha256']}
    if raw != encoded(release_manifest(base, tool)):
        raise ExportError('Destination manifest differs from its pinned tool, release list or file records.')
    return obj


def is_link(path):
    return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())


def require_plain(path, directory=False):
    mode = path.lstat().st_mode
    valid = stat.S_ISDIR(mode) if directory else stat.S_ISREG(mode)
    if is_link(path) or not valid:
        raise ExportError('Unexpected link or file type at ' + str(path))


def read_tree(directory, manifest, manifest_bytes, expected_config=None):
    """Check every managed file and directory, including files outside the allowlist."""
    expected = manifest['files']
    dirs = {str(parent) for name in expected for parent in PurePosixPath(name).parents}
    seen, config = set(), None
    require_plain(directory, directory=True)
    def raise_walk_error(error):
        raise error

    for base, subdirs, files in os.walk(directory, onerror=raise_walk_error):
        for name in subdirs:
            path = Path(base, name)
            require_plain(path, directory=True)
            if path.relative_to(directory).as_posix() not in dirs:
                raise ExportError('Unmanaged directory in release: ' + str(path))
        for name in files:
            path = Path(base, name)
            require_plain(path)
            rel = path.relative_to(directory).as_posix()
            if rel != MANIFEST and rel not in expected:
                raise ExportError('Unmanaged file in release: ' + rel)
            data = path.read_bytes()
            if rel == MANIFEST:
                if data != manifest_bytes:
                    raise ExportError('Release manifest changed during inspection.')
            elif rel == CONFIG:
                config = data
                if expected_config is not None and data != expected_config:
                    raise ExportError('Entry observation configuration changed during the export.')
            elif len(data) != expected[rel]['bytes'] or digest(data) != expected[rel]['sha256']:
                raise ExportError('Locally modified release file: ' + rel)
            seen.add(rel)
    if seen != set(expected) | {MANIFEST}:
        raise ExportError('Release copy is missing one or more managed files.')
    return config


def rename_exclusive(source, destination):
    """Publish a directory without replacing any path created by another writer."""
    if os.name == 'nt':
        source.rename(destination)  # Windows rename refuses an existing destination.
        return
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform.startswith('linux') and hasattr(libc, 'renameat2'):
        result = libc.renameat2(-100, os.fsencode(source), -100, os.fsencode(destination), 1)
    elif sys.platform == 'darwin' and hasattr(libc, 'renamex_np'):
        result = libc.renamex_np(os.fsencode(source), os.fsencode(destination), 4)
    else:
        raise ExportError('This host has no supported exclusive directory rename.')
    if result:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(destination))


def export(revision, requested, refresh):
    destination = requested.parent.resolve(strict=True) / requested.name
    source = ROOT / 'visualizer'
    if requested.name in ('', '.', '..') or destination == ROOT or destination.is_relative_to(source) or source.is_relative_to(destination):
        raise ExportError('Choose a separate release directory outside the canonical viewer.')
    contents, base = payload(revision)
    manifest = release_manifest(base, running_exporter())
    manifest_bytes = encoded(manifest)
    old = None
    config = contents[CONFIG]
    if os.path.lexists(destination):
        require_plain(destination, directory=True)
        previous = destination / MANIFEST
        if not previous.is_file() or is_link(previous):
            raise ExportError('Destination already exists without a recognized release manifest.')
        old_bytes = previous.read_bytes()
        old = supported_manifest(old_bytes)
        config = read_tree(destination, old, old_bytes)
        if old['sourceCommit'] == revision:
            return {'status': 'already-current', 'sourceCommit': revision, 'files': len(contents)}
        if not refresh:
            raise ExportError('Updating a recognized release requires --refresh.')
    with TemporaryDirectory(prefix='.' + destination.name + '-staging-', dir=destination.parent) as tmp:
        stage = Path(tmp) / 'viewer'
        stage.mkdir()
        for name, value in contents.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(config if name == CONFIG else value)
        (stage / MANIFEST).write_bytes(manifest_bytes)
        read_tree(stage, manifest, manifest_bytes, config)
        backup = None
        if old is not None:
            read_tree(destination, old, old_bytes, config)
            backup = destination.with_name(destination.name + '.previous-' + uuid4().hex)
            rename_exclusive(destination, backup)
        try:
            if backup is not None:
                read_tree(backup, old, old_bytes, config)
            rename_exclusive(stage, destination)
        except BaseException:
            if backup is not None:
                try:
                    rename_exclusive(backup, destination)
                except (OSError, ExportError) as restore:
                    raise ExportError('Publish interrupted. Previous copy retained at ' + str(backup)
                                      + '. Existing destination preserved.') from restore
            raise
        try:
            read_tree(destination, manifest, manifest_bytes, config)
            if backup is not None:
                read_tree(backup, old, old_bytes, config)
        except (OSError, ExportError) as exc:
            raise ExportError('Concurrent change after publishing. Inspect destination'
                              + (' and previous copy at ' + str(backup) if backup else '')
                              + '. All copies retained.') from exc
    return {'status': 'refreshed' if backup else 'created', 'sourceCommit': revision,
            'files': len(contents), 'canonicalPayloadBytes': sum(len(v) for v in contents.values()),
            'entryConfigDiffersFromTemplate': config != contents[CONFIG],
            'previousCopy': str(backup) if backup else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True, help='Full Git commit containing visualizer/release-files.txt')
    parser.add_argument('--destination', required=True, type=Path, help='Path for the managed static viewer')
    parser.add_argument('--refresh', action='store_true', help='Update an intact recognized prior release')
    args = parser.parse_args()
    try:
        result = export(args.revision, args.destination, args.refresh)
    except (ExportError, OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        sys.exit('Viewer export failed: ' + str(exc))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
