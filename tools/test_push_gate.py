"""push_gate.py blocks a planted key and a held file, and never prints the matched value."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import push_gate  # noqa: E402

FAKE_KEY = 'sk-or-v1-' + '0123456789abcdef' * 4


def git(cwd, *args):
    subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *args], cwd=cwd, check=True,
                   capture_output=True)


class PushGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        git(self.repo, 'init', '-q', '-b', 'main')
        (self.repo / 'README.md').write_text('hello\n')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-q', '-m', 'base')
        git(self.repo, 'tag', 'base')
        self.cwd = os.getcwd()
        os.chdir(self.repo)

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def gate(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = push_gate.main(['--base', 'base', '--head', 'HEAD'])
        return code, out.getvalue()

    def test_a_clean_push_passes(self):
        (self.repo / 'notes.md').write_text('API_KEY = os.environ["API_KEY"]\n')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-q', '-m', 'clean')
        code, out = self.gate()
        self.assertEqual(code, 0, out)
        self.assertIn('CLEAN', out)

    def test_a_key_removed_later_is_still_caught_in_history_and_never_printed(self):
        (self.repo / 'config.py').write_text(f'key = "{FAKE_KEY}"\n')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-q', '-m', 'oops')
        (self.repo / 'config.py').write_text('key = None\n')
        git(self.repo, 'commit', '-q', '-am', 'remove')
        code, out = self.gate()
        self.assertEqual(code, 1)
        self.assertIn('openrouter-key  config.py:1', out)
        self.assertNotIn(FAKE_KEY, out)
        self.assertNotIn('0123456789abcdef', out)

    def test_this_machines_network_name_blocks(self):
        from unittest import mock
        (self.repo / 'mail.eml').write_text('Received: from box7.example-home.test (unknown [10.0.0.2])\n')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-q', '-m', 'mail')
        with mock.patch('socket.getfqdn', return_value='box7.example-home.test'):
            code, out = self.gate()
        self.assertEqual(code, 1)
        self.assertIn('host-name  mail.eml:1', out)
        self.assertNotIn('box7', out)

    def test_held_files_block(self):
        (self.repo / '.env').write_text('X=1\n')
        (self.repo / 'EXPECTED.json').write_text('{}\n')
        (self.repo / '.env.example').write_text('X=\n')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-q', '-m', 'held')
        code, out = self.gate()
        self.assertEqual(code, 1)
        self.assertIn('held-file  .env ', out)
        self.assertIn('held-file  EXPECTED.json', out)
        self.assertNotIn('.env.example', out)


if __name__ == '__main__':
    unittest.main()
