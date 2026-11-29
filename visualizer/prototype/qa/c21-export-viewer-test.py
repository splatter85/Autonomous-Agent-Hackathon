"""Windows release-boundary checks using two real, locally readable canonical commits."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / 'visualizer/export_viewer.py'
spec = importlib.util.spec_from_file_location('export_viewer', SCRIPT)
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def invoke(pin, output, *, refresh=False, succeeds=True):
    args = [sys.executable, '-I', '-B', str(SCRIPT), '--revision', pin, '--destination', str(output)]
    if refresh:
        args.append('--refresh')
    result = subprocess.run(args, capture_output=True, check=False, timeout=90)
    require((result.returncode == 0) == succeeds, (args, result.stderr.decode(errors='replace')))
    return json.loads(result.stdout) if succeeds else result.stderr.decode(errors='replace')


def source_bytes(pin, path):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', str(ROOT), 'cat-file',
                                    'blob', f'{pin}:visualizer/{path}'])


def verify_copy(directory, pin, config):
    listed = source_bytes(pin, 'release-files.txt')
    files = listed.decode().splitlines()
    manifest = json.loads((directory / exporter.MANIFEST).read_bytes())
    require(manifest['sourceCommit'] == pin, 'wrong revision')
    require(manifest['releaseListSha256'] == sha256(listed).hexdigest(), 'list digest')
    require(manifest['exporterSha256'] == sha256(SCRIPT.read_bytes()).hexdigest(), 'executed tool digest')
    require(manifest['entryOwnedConfig'] == exporter.CONFIG, 'entry config exception')
    tool_pin = manifest['exporterSourceCommit']
    source = source_bytes(tool_pin, 'export_viewer.py')
    tool_blob = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse',
                                        tool_pin + ':visualizer/export_viewer.py']).decode().strip()
    require(manifest['exporterGitBlob'] == tool_blob, 'tool blob identity')
    lf = source.replace(b'\r\n', b'\n')
    forms = {'git': source, 'lf': lf, 'crlf': lf.replace(b'\n', b'\r\n')}
    require(forms[manifest['exporterCheckoutForm']] == SCRIPT.read_bytes(), 'executed checkout form')
    fields = dict(manifest)
    checksum = fields.pop('manifestFieldsSha256')
    canonical = (json.dumps(fields, sort_keys=True, indent=2) + '\n').encode()
    require(checksum == sha256(canonical).hexdigest(), 'manifest fields fingerprint')
    actual = {path.relative_to(directory).as_posix() for path in directory.rglob('*') if path.is_file()}
    require(actual == set(files) | {exporter.MANIFEST}, 'extra or missing output')
    total = 0
    for name in files:
        value = source_bytes(pin, name)
        total += len(value)
        recorded = manifest['files'][name]
        require(recorded['sha256'] == sha256(value).hexdigest() and recorded['bytes'] == len(value), name)
        git_oid = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', f'{pin}:visualizer/{name}']).decode().strip()
        require(recorded['gitBlob'] == git_oid, 'object identity ' + name)
        require((directory / name).read_bytes() == (config if name == exporter.CONFIG else value), name)
    return len(files), total


def run(first, second, archive, legacy=None):
    require(first != second, 'Need two distinct real commits with the pinned manifest.')
    checks = []
    with TemporaryDirectory(prefix='c21-boundary-', dir=archive) as folder:
        work = Path(folder)
        dest = work / 'release with spaces'
        marker = work / 'entry-adapter-owned.txt'
        marker.write_bytes(b'outside managed copy')
        result = invoke(first, dest)
        require(result['status'] == 'created', 'fresh create')
        template = source_bytes(first, exporter.CONFIG)
        count, size = verify_copy(dest, first, template)
        checks.append('fresh copy: exact Git blob bytes, path set, lengths, SHA-256 and Git IDs')
        stored = json.loads((dest / exporter.MANIFEST).read_bytes())
        tool_pin = stored['exporterSourceCommit']
        raw = source_bytes(tool_pin, 'export_viewer.py')
        lf = raw.replace(b'\r\n', b'\n')
        expected = {sha256(lf).hexdigest(), sha256(lf.replace(b'\n', b'\r\n')).hexdigest()}
        _, allowed = exporter.exporter_forms(tool_pin)
        require(set(allowed.values()) == expected, 'unexpected canonical source or checkout hash options')
        mixed = lf.replace(b'\n', b'\r\n', 1)
        require(sha256(mixed).hexdigest() not in allowed.values(), 'mixed line endings accepted')
        checks.append('tool identity binds both standard checkout forms to actual Git; mixed forms excluded')
        require(invoke(first, dest)['status'] == 'already-current', 'repeat')
        require(not list(work.glob('*.previous-*')), 'same revision should not rotate')
        checks.append('same-revision verification and no-op')
        override = b'{\r\n  "enabled": false\r\n}\r\n'
        (dest / exporter.CONFIG).write_bytes(override)
        require(invoke(first, dest)['status'] == 'already-current' and (dest / exporter.CONFIG).read_bytes() == override,
                'entry config changed')
        checks.append('entry-owned config exact byte preservation on verify')
        unknown = work / 'unmanaged'
        unknown.mkdir()
        (unknown / 'marker').write_bytes(b'x')
        invoke(first, unknown, refresh=True, succeeds=False)
        require((unknown / 'marker').read_bytes() == b'x', 'unknown destination touched')
        for bad in ['HEAD', first[:12], 'v1', '../escape']:
            target = work / ('invalid-' + str(len(bad)))
            invoke(bad, target, succeeds=False)
            require(not target.exists(), 'invalid pin created target')
        checks.append('unmanaged destination and symbolic, abbreviated or path-like revisions refused')
        target_file = dest / 'prototype/app.js'
        original = target_file.read_bytes()
        target_file.write_bytes(original + b'local edit')
        invoke(second, dest, refresh=True, succeeds=False)
        require(target_file.read_bytes() == original + b'local edit', 'modified file overwritten')
        target_file.write_bytes(original)
        stray = dest / 'entry-local.txt'
        stray.write_bytes(b'keep')
        invoke(second, dest, refresh=True, succeeds=False)
        require(stray.read_bytes() == b'keep', 'unmanaged extra file overwritten')
        stray.unlink()
        stray.mkdir()
        invoke(second, dest, refresh=True, succeeds=False)
        require(stray.is_dir(), 'unmanaged directory removed')
        stray.rmdir()
        checks.append('modified managed file and extra file/directory refused unchanged')
        metadata_path = dest / exporter.MANIFEST
        original_metadata = metadata_path.read_bytes()
        edited = json.loads(original_metadata)
        edited['exporterSha256'] = '0' * 64
        for repair_self_checksum in (False, True):
            if repair_self_checksum:
                edited.pop('manifestFieldsSha256')
                edited['manifestFieldsSha256'] = sha256(exporter.encoded(edited)).hexdigest()
            altered = exporter.encoded(edited)
            metadata_path.write_bytes(altered)
            invoke(first, dest, succeeds=False)
            require(metadata_path.read_bytes() == altered, 'metadata corruption overwritten')
        metadata_path.write_bytes(original_metadata)
        checks.append('corrupt exporter SHA-256 refused, including with a recomputed self-checksum')
        if legacy is not None:
            from shutil import copytree
            legacy_copy = work / 'legacy-copy'
            copytree(legacy, legacy_copy)
            old_path = legacy_copy / exporter.MANIFEST
            old_metadata = json.loads(old_path.read_bytes())
            require('exporterSourceCommit' not in old_metadata, 'expected an original exporter receipt')
            old_pin = old_metadata['sourceCommit']
            require(invoke(old_pin, legacy_copy)['status'] == 'already-current', 'legacy copy refused')
            old_metadata['exporterSha256'] = '0' * 64
            old_path.write_bytes(exporter.encoded(old_metadata))
            invoke(old_pin, legacy_copy, succeeds=False)
            checks.append('original v1 copy verified from historical Git; corrupt v1 exporter SHA refused')
        invoke(second, dest, succeeds=False)
        require(json.loads((dest / exporter.MANIFEST).read_bytes())['sourceCommit'] == first, 'implicit upgrade')
        result = invoke(second, dest, refresh=True)
        backup = Path(result['previousCopy'])
        require(result['status'] == 'refreshed' and backup.parent == dest.parent, 'backup location')
        verify_copy(backup, first, override)
        verify_copy(dest, second, override)
        checks.append('two real pins: explicit refresh with preserved config and verified prior copy')
        require(marker.read_bytes() == b'outside managed copy', 'entry adapter sibling touched')
        checks.append('entry-owned sibling contents preserved')

        git = exporter.git
        def missing_art(*args, **kwargs):
            value = git(*args, **kwargs)
            if args[0] == 'ls-tree':
                lines = [line for line in value.split(b'\0') if not line.endswith(b'/slate.webp')]
                return b'\0'.join(lines)
            return value
        with patch.object(exporter, 'git', missing_art):
            target = work / 'incomplete'
            try:
                exporter.export(first, target, False)
            except exporter.ExportError as err:
                require('slate.webp' in str(err), 'wrong missing dependency')
            else:
                raise AssertionError('missing dependency accepted')
            require(not target.exists(), 'partial directory appeared')
        checks.append('injected missing material Git tree entry fails before target creation')

        rename = exporter.rename_exclusive
        def mutate_parked(src, dst):
            rename(src, dst)
            if src == dest:
                (dst / exporter.CONFIG).write_bytes(b'concurrent entry edit')
        with patch.object(exporter, 'rename_exclusive', mutate_parked):
            try:
                exporter.export(first, dest, True)
            except exporter.ExportError as err:
                require('configuration changed' in str(err), 'wrong concurrent change error')
            else:
                raise AssertionError('concurrent config change lost')
        require((dest / exporter.CONFIG).read_bytes() == b'concurrent entry edit', 'original not restored')
        checks.append('concurrent config write after park detected and changed predecessor restored')

        def compete(src, dst):
            if dst == dest and src.name == 'viewer':
                dest.mkdir()
                (dest / 'other-owner').write_bytes(b'occupied')
            rename(src, dst)
        with patch.object(exporter, 'rename_exclusive', compete):
            try:
                exporter.export(first, dest, True)
            except exporter.ExportError as err:
                require('Previous copy retained' in str(err), 'missing recovery location')
            else:
                raise AssertionError('intervening destination overwritten')
        require((dest / 'other-owner').read_bytes() == b'occupied', 'intervening data lost')
        parked = [p for p in work.glob(dest.name + '.previous-*') if p != backup]
        require(len(parked) == 1 and (parked[0] / exporter.CONFIG).read_bytes() == b'concurrent entry edit',
                'previous release not retained')
        checks.append('intervening occupied destination preserved and previous copy retained')
    return {'platform': sys.platform, 'fromCommit': first, 'toCommit': second,
            'fileCount': count, 'canonicalBytes': size, 'checks': checks}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--from-revision', required=True)
    parser.add_argument('--to-revision', required=True)
    parser.add_argument('--scratch', type=Path, required=True, help='Existing disposable parent directory')
    parser.add_argument('--legacy-release', type=Path, help='Optional intact release from the pre-tool-pin exporter')
    args = parser.parse_args()
    print(json.dumps(run(args.from_revision, args.to_revision, args.scratch, args.legacy_release), indent=2))
