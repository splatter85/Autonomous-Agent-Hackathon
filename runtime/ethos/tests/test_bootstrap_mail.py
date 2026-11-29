"""setup/bootstrap.py writes the desk's mail endpoint file once and never overwrites it. No Docker needed."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('bootstrap_under_test', REPO / 'setup' / 'bootstrap.py')
bootstrap = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bootstrap)


class MailConfigTest(unittest.TestCase):
    def setUp(self):
        scratch = Path(os.environ.get('TMPDIR') or tempfile.gettempdir()).resolve()
        self._tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(self._tmp.cleanup)
        self.desk = Path(self._tmp.name)
        self.path = self.desk / 'mail.json'

    def test_writes_the_published_endpoints_once_and_never_overwrites(self):
        ports = {'smtp': '127.0.0.1:57394\n', 'http': '127.0.0.1:57395'}
        self.assertIn('wrote', bootstrap.write_mail_config(self.desk, ports))
        written = self.path.read_bytes()
        self.assertEqual(json.loads(written), {'smtp_host': '127.0.0.1', 'smtp_port': 57394,
                                               'mailpit_http': 'http://127.0.0.1:57395'})
        self.assertIn('already names', bootstrap.write_mail_config(self.desk, ports))
        moved = {'smtp': '127.0.0.1:60001', 'http': '127.0.0.1:60002'}  # Mailpit came back on new ports
        note = bootstrap.write_mail_config(self.desk, moved)
        self.assertTrue(note.startswith('WARNING') and '60001' in note and '60002' in note, note)
        self.assertEqual(self.path.read_bytes(), written)

    def test_an_owner_edited_file_is_kept(self):
        self.path.write_text('{"smtp_host": "localhost", "smtp_port": 2525}\n', encoding='utf-8')
        before = self.path.read_bytes()
        note = bootstrap.write_mail_config(self.desk, {'smtp': '127.0.0.1:57394', 'http': '127.0.0.1:57395'})
        self.assertTrue(note.startswith('WARNING'))
        self.assertEqual(self.path.read_bytes(), before)

    def test_ipv6_and_unreadable_addresses(self):
        bootstrap.write_mail_config(self.desk, {'smtp': '[::1]:1025', 'http': '[::1]:8025'})
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')),
                         {'smtp_host': '::1', 'smtp_port': 1025, 'mailpit_http': 'http://[::1]:8025'})
        self.path.unlink()
        for bad in ('', '57394', '127.0.0.1:', '127.0.0.1:port'):
            for kind in ('smtp', 'http'):
                ports = dict({'smtp': '127.0.0.1:1025', 'http': '127.0.0.1:8025'}, **{kind: bad})
                with self.subTest(kind=kind, bad=bad), self.assertRaises(bootstrap.SetupError):
                    bootstrap.write_mail_config(self.desk, ports)
        self.assertFalse(self.path.exists())


if __name__ == '__main__':
    unittest.main()
