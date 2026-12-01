"""Real Git + ZIP plumbing, entirely synthetic files. No harness or desk calls."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'tools'))
import build_guided_release as pkg


class ArchiveQualification(unittest.TestCase):
    def setUp(self):
        ctx = tempfile.TemporaryDirectory()
        self.addCleanup(ctx.cleanup)
        self.stage = Path(ctx.name)
        self.repo = self.stage / 'Synthetic source with spaces'
        self.repo.mkdir()
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_TERMINAL_PROMPT='0', PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')

        def git(*args):
            return subprocess.run(['git', '-c', 'core.autocrlf=false', '-c', 'user.name=Fixture',
                '-c', 'user.email=fixture@example.invalid', *args], cwd=self.repo, env=self.env,
                check=True, capture_output=True).stdout.decode().strip()
        def write(name, data):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        git('init', '-q')
        git('commit', '--allow-empty', '-qm', 'synthetic frozen baseline')
        self.freeze = git('rev-parse', 'HEAD')
        for name in ('tools/build_guided_release.py', 'tools/export_contest_release.py',
                     'tools/native_setup_builder.py',
                     'tools/push_gate.py', 'visualizer/export_viewer.py'):
            write(name, (HERE / name).read_bytes())
        sources = sorted(set(pkg.DEFAULT_REQUIRED) - {pkg.VIEWER, 'visualizer/prototype/index.html'})
        for name in sources:
            write(name, ('synthetic release: ' + name).encode())
        write('visualizer/release-files.txt', b'prototype/index.html\nprototype/observation-source.json\n')
        write('visualizer/prototype/index.html', b'<title>Synthetic Viewer</title>')
        write('visualizer/prototype/observation-source.json', b'{"enabled":false}')
        write(pkg.CONTEST, json.dumps(dict(profile='agentdesk.contest-package-policy.v1', files=sources,
              prefixes=[], exclude=[], mappedFiles={})).encode())
        write(pkg.POLICY, json.dumps(dict(profile='agentdesk.guided-package-policy.v1', extends=pkg.CONTEST,
              files=[], mappedFiles={'README.md':'GUIDED-README.md'}, required=[])).encode())
        write('GUIDED-README.md', b'Run Start Agent Desk Setup.cmd in the extracted folder.')
        git('add', '.')
        git('commit', '-qm', 'synthetic guided commit')
        self.commit = git('rev-parse', 'HEAD')
        write('GUIDED-README.md', b'changed after the source commit')
        write('ignored-machine-state.txt', b'synthetic only')
        self.zip = self.stage / 'post submission.zip'
        self.runner = ('import sys; sys.path.insert(0,"tools"); import build_guided_release as p; '
                       'p.FROZEN=sys.argv[1]; import json; from pathlib import Path; '
                       'print(json.dumps(p.build(sys.argv[2], Path(sys.argv[3]))))')
        built = self.run_build()
        self.assertEqual(built.returncode, 0, built.stderr)

    def run_build(self):
        return subprocess.run([sys.executable, '-B', '-c', self.runner, self.freeze,
                               self.commit, str(self.zip)], cwd=self.repo, env=self.env,
                              capture_output=True, text=True)

    def test_committed_bytes_and_no_overwrite(self):
        self.assertTrue(self.zip.is_file())
        original_hash = hashlib.sha256(self.zip.read_bytes()).hexdigest()
        with ZipFile(self.zip) as z:
            self.assertEqual(z.read('README.md'), b'Run Start Agent Desk Setup.cmd in the extracted folder.')
            self.assertNotIn('ignored-machine-state.txt', z.namelist())
            manifest = json.loads(z.read(pkg.MANIFEST))
            self.assertEqual(manifest['files']['README.md']['sourcePath'], 'GUIDED-README.md')
            self.assertEqual(manifest['originalContestCommit'], self.freeze)
        self.assertNotEqual(self.run_build().returncode, 0)
        self.assertEqual(hashlib.sha256(self.zip.read_bytes()).hexdigest(), original_hash)

    def test_integrity_rejections(self):
        from unittest.mock import patch
        self.assertTrue(self.zip.is_file())
        with patch.object(pkg, 'FROZEN', self.freeze), ZipFile(self.zip) as z:
            original = {name: z.read(name) for name in z.namelist()}
            report = pkg.verify(self.zip, self.commit)
            self.assertEqual(report['fileCount'], len(original))
            with self.assertRaises(ValueError):
                pkg.verify(self.zip, '9' * 40)
            with self.assertRaises(ValueError):
                pkg.verify(self.zip, self.commit, '0' * 64)
            for name, mutation in (
                    ('tampered-data', lambda d: d.update({'Setup.cmd':b'corrupt'})),
                    ('missing-root-entry', lambda d: d.pop('Start Agent Desk Setup.cmd')),
                    ('extra-file', lambda d: d.update({'local-state.txt':b'synthetic'})),
                    ('case-fold-collision', lambda d: d.update({'SETUP.CMD':d['Setup.cmd']})),
                    ('parent-path', lambda d: d.update({'../not-extracted':b''}))):
                with self.subTest(name=name):
                    records = original.copy()
                    mutation(records)
                    broken = self.stage / (name + '.zip')
                    with ZipFile(broken, 'x') as bad:
                        for path, raw in records.items():
                            bad.writestr(path, raw)
                    with self.assertRaises(ValueError):
                        pkg.verify(broken, self.commit)


if __name__ == '__main__':
    unittest.main()
