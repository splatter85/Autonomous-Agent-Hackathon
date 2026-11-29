"""setup/bootstrap.py writes the desk's SMTP endpoint file once and never overwrites it. No Docker needed."""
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

    def test_writes_the_published_smtp_endpoint_once_and_never_overwrites(self):
        self.assertIn('wrote', bootstrap.write_mail_config(self.desk, '127.0.0.1:57394\n'))
        written = self.path.read_bytes()
        self.assertEqual(json.loads(written), {'smtp_host': '127.0.0.1', 'smtp_port': 57394})
        self.assertIn('already names', bootstrap.write_mail_config(self.desk, '127.0.0.1:57394'))
        note = bootstrap.write_mail_config(self.desk, '127.0.0.1:60001')  # Mailpit came back on a new port
        self.assertTrue(note.startswith('WARNING') and '127.0.0.1:60001' in note, note)
        self.assertEqual(self.path.read_bytes(), written)

    def test_an_owner_edited_file_is_kept(self):
        self.path.write_text('{"smtp_host": "localhost", "smtp_port": 2525}\n', encoding='utf-8')
        before = self.path.read_bytes()
        self.assertTrue(bootstrap.write_mail_config(self.desk, '127.0.0.1:57394').startswith('WARNING'))
        self.assertEqual(self.path.read_bytes(), before)

    def test_ipv6_and_unreadable_addresses(self):
        bootstrap.write_mail_config(self.desk, '[::1]:1025')
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')), {'smtp_host': '::1', 'smtp_port': 1025})
        for bad in ('', '57394', '127.0.0.1:', '127.0.0.1:port'):
            with self.subTest(bad=bad), self.assertRaises(bootstrap.SetupError):
                bootstrap.write_mail_config(self.desk, bad)


if __name__ == '__main__':
    unittest.main()
