"""Console path display: a path under the user profile prints with ~ or relative, never the profile prefix."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import run_report  # noqa: E402
from shown_path import command_path, shown_path  # noqa: E402


class ShownPath(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name).resolve() / 'profile'
        (self.home / 'desk').mkdir(parents=True)
        (self.home / 'elsewhere').mkdir()
        self.elsewhere_cwd = Path(self.tmp.name).resolve() / 'cwd'
        self.elsewhere_cwd.mkdir()
        env = mock.patch.dict(os.environ, {'USERPROFILE': str(self.home), 'HOME': str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        cwd = os.getcwd()
        os.chdir(self.elsewhere_cwd)
        self.addCleanup(os.chdir, cwd)

    def test_under_desk_is_relative(self):
        self.assertEqual(shown_path(self.home / 'desk' / 'records' / 'a.csv', self.home / 'desk'), 'records/a.csv')

    def test_under_cwd_is_relative(self):
        self.assertEqual(shown_path(self.elsewhere_cwd / 'x' / 'y.txt'), 'x/y.txt')

    def test_under_profile_uses_tilde(self):
        shown = shown_path(self.home / 'elsewhere' / 'run-report.csv', self.home / 'desk')
        self.assertEqual(shown, '~/elsewhere/run-report.csv')
        self.assertNotIn(str(self.home), shown)
        self.assertNotIn(self.home.as_posix(), shown)

    def test_outside_everything_unchanged(self):
        other = Path(self.tmp.name).resolve() / 'other' / 'f.txt'
        self.assertEqual(shown_path(other, self.home / 'desk'), other.as_posix())

    def test_command_path_never_uses_tilde(self):
        self.assertEqual(command_path(self.elsewhere_cwd / 'x' / 'y.py'), 'x/y.py')
        full = command_path(self.home / 'elsewhere' / 'z.py')
        self.assertEqual(full, (self.home / 'elsewhere' / 'z.py').as_posix())
        self.assertNotIn('~', full)

    def test_run_report_prints_no_profile_prefix(self):
        desk = self.home / 'desk'
        out = self.home / 'elsewhere' / 'run-report.csv'
        buf = io.StringIO()
        with redirect_stdout(buf):
            run_report.main(['--root', str(desk), '--out', str(out)])
        text = buf.getvalue()
        self.assertIn('wrote 0 rows to ~/elsewhere/run-report.csv', text)
        self.assertNotIn(str(self.home), text)
        self.assertNotIn(self.home.as_posix(), text)
        self.assertTrue(out.is_file())  # the data itself is still written to the real path


if __name__ == '__main__':
    unittest.main()
