"""Build a fresh local contest package from one immutable Git commit.
No publication, desk state, credentials or user settings are copied.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
POLICY = 'release/contest-package.json'
SELF = 'tools/export_contest_release.py'


def git(*args):
    return subprocess.run(['git', '--no-replace-objects', '-C', str(ROOT), *args], check=True, capture_output=True).stdout


def blob(revision, path):
    return git('show', f'{revision}:{path}')


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def selected_paths(revision, policy):
    paths = git('ls-tree', '-r', '--name-only', revision).decode('utf-8').splitlines()
    allowed = set(policy['files'])
    for path in paths:
        if any(path.startswith(prefix) for prefix in policy['prefixes']):
            allowed.add(path)
    allowed.difference_update(policy['exclude'])
    mapped = {path: path for path in allowed}
    mapped.update(policy['mappedFiles'])
    absent = set(mapped.values()) - set(paths)
    if absent:
        raise ValueError('Missing declared package source: ' + ', '.join(sorted(absent)))
    for destination in mapped:
        parts = Path(destination).parts
        if destination.startswith(('/', '\\')) or '..' in parts or ':' in destination:
            raise ValueError('Invalid package path')
        if any(part in {'.git', '.codex', '.hermes', 'RAM', 'NAV', '__pycache__'} for part in parts):
            raise ValueError('Private or transient path in package')
        if destination.startswith('docs/campaigns/'):
            raise ValueError('Private campaign material in package')
    return mapped


def package(revision, destination):
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Use one full 40-character source commit')
    if git('rev-parse', revision + '^{commit}').decode().strip() != revision:
        raise ValueError('Source must be an exact commit')
    if git('rev-parse', 'HEAD^{commit}').decode().strip() != revision:
        raise ValueError('Export from the checkout of the exact selected commit')
    committed = blob(revision, SELF)
    running = Path(__file__).read_bytes()
    if running.replace(b'\r\n', b'\n') != committed.replace(b'\r\n', b'\n'):
        raise ValueError('Commit this exporter before using it for a release')
    policy_bytes = blob(revision, POLICY)
    policy = json.loads(policy_bytes)
    if policy.get('profile') != 'agentdesk.contest-package-policy.v1':
        raise ValueError('Unknown package policy')
    destination = destination.resolve()
    if destination.exists() or destination == ROOT or ROOT in destination.parents:
        raise ValueError('Choose a new destination outside the source checkout')
    if not destination.parent.is_dir():
        raise ValueError('Create the destination parent first')
    for tool in ('visualizer/export_viewer.py', 'tools/push_gate.py'):
        actual = (ROOT / tool).read_bytes().replace(b'\r\n', b'\n')
        if actual != blob(revision, tool).replace(b'\r\n', b'\n'):
            raise ValueError('Packager dependency differs from selected commit: ' + tool)
    exporter = module('contest_viewer_exporter', ROOT / 'visualizer' / 'export_viewer.py')
    scanner = module('contest_release_scanner', ROOT / 'tools' / 'push_gate.py')
    mapping = selected_paths(revision, policy)
    entries = {}
    with TemporaryDirectory(prefix='.' + destination.name + '-stage-', dir=destination.parent) as temp:
        stage = Path(temp) / 'package'
        stage.mkdir()
        for target, source in sorted(mapping.items()):
            data = blob(revision, source)
            path = stage / target
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            entries[target] = {'sourcePath': source, 'gitBlob': git('rev-parse', f'{revision}:{source}').decode().strip(),
                               'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        viewer_root = stage / policy['viewer']
        viewer_result = exporter.export(revision, viewer_root, False)
        viewer_manifest_bytes = (viewer_root / 'viewer-release.json').read_bytes()
        viewer_manifest = json.loads(viewer_manifest_bytes)
        if (viewer_manifest['sourceCommit'] != revision
                or viewer_manifest.get('exporterSourceCommit') != revision):
            raise ValueError('Viewer source differs from runtime source')
        for target, row in viewer_manifest['files'].items():
            path = viewer_root / target
            data = path.read_bytes()
            if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
                raise ValueError('Viewer payload differs from its canonical manifest')
            entries[policy['viewer'] + '/' + target] = {
                'sourcePath': 'visualizer/' + target, 'gitBlob': row['gitBlob'],
                'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        entries[policy['viewer'] + '/viewer-release.json'] = {
            'generatedBy': 'visualizer/export_viewer.py', 'sourceCommit': revision,
            'bytes': len(viewer_manifest_bytes), 'sha256': hashlib.sha256(viewer_manifest_bytes).hexdigest()}
        findings = []
        user_pattern, host_pattern = scanner.user_path_pattern(), scanner.host_pattern()
        for target in sorted(entries):
            data = (stage / target).read_bytes()
            if ((scanner.HELD_NAMES.search(target) and not scanner.HELD_OK.search(target))
                    or scanner.HERMES_CONFIG.search(target)):
                findings.append({'rule': 'held-file', 'path': target})
            for rule, line in scanner.scan(data, user_pattern, host_pattern):
                findings.append({'rule': rule, 'path': target, 'line': line})
        if findings:
            print(json.dumps({'package_scan': findings}, indent=2))
            raise ValueError('Package has scanner findings; values were not printed')
        manifest = {'profile': 'agentdesk.contest-release.v1', 'sourceCommit': revision,
                    'policySha256': hashlib.sha256(policy_bytes).hexdigest(),
                    'viewerManifestSha256': hashlib.sha256(viewer_manifest_bytes).hexdigest(),
                    'files': entries, 'scan': {'findings': 0}, 'viewer': viewer_result}
        manifest['viewer'].pop('previousCopy', None)
        manifest_bytes = (json.dumps(manifest, indent=2) + '\n').encode('utf-8')
        manifest_findings = [{'rule': rule, 'path': 'contest-release.json', 'line': line}
                             for rule, line in scanner.scan(manifest_bytes, user_pattern, host_pattern)]
        if manifest_findings:
            print(json.dumps({'package_scan': manifest_findings}, indent=2))
            raise ValueError('Generated manifest has scanner findings; values were not printed')
        (stage / 'contest-release.json').write_bytes(manifest_bytes)
        for target, expected in entries.items():
            data = (stage / target).read_bytes()
            if len(data) != expected['bytes'] or hashlib.sha256(data).hexdigest() != expected['sha256']:
                raise ValueError('Packaged bytes changed before promotion')
        exporter.rename_exclusive(stage, destination)
    return {'sourceCommit': revision, 'destination': str(destination), 'files': len(entries),
            'viewerFiles': len(viewer_manifest['files']),
            'manifestSha256': hashlib.sha256((destination / 'contest-release.json').read_bytes()).hexdigest()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--destination', required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(package(args.revision, args.destination), indent=2))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit('Contest export failed: ' + str(error)) from error


if __name__ == '__main__':
    main()
