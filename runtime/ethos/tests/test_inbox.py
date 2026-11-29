import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'inbox.py'


class InboxTest(unittest.TestCase):
    def setUp(self):
        temp_root = Path(os.environ['TMPDIR']).resolve()
        self.assertFalse(temp_root.is_relative_to(SCRIPT.parents[2]))
        scratch = tempfile.TemporaryDirectory(dir=temp_root)
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.drop = self.root / 'desk-drop'
        self.drop.mkdir()

    def run_inbox(self, *args):
        p = subprocess.run([sys.executable, '-B', str(SCRIPT), '--root', str(self.root), *args],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def ticket(self, name, timestamp):
        directory = self.drop / name
        directory.mkdir()
        (directory / 'ticket.md').write_bytes(b'Clerk request\r\n')
        (directory / 'packing-slip.dat').write_bytes(b'\x00\xff\r\n')
        os.utime(directory, (timestamp, timestamp))
        return directory

    def test_watch_stops_cooperatively_and_clears_its_record(self):
        import time
        self.assertEqual(self.run_inbox('stop')['detail'], 'no watcher recorded')
        watcher = subprocess.Popen([sys.executable, '-B', str(SCRIPT), '--root', str(self.root), 'watch'],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: watcher.poll() is None and watcher.kill())
        record = self.root / '.inbox-watch.json'
        for _ in range(100):
            if record.exists():
                break
            time.sleep(0.1)
        self.assertEqual(json.loads(record.read_text())['pid'], watcher.pid)
        self.assertEqual(self.run_inbox('status')['watcher']['pid'], watcher.pid)
        self.assertTrue(self.run_inbox('stop')['stopped'])
        self.assertEqual(watcher.wait(timeout=10), 0)
        self.assertFalse(record.exists())
        self.assertFalse((self.root / '.inbox-stop').exists())
        self.assertIsNone(self.run_inbox('status')['watcher'])

    def test_desk_drops_preserve_bytes_and_get_stable_oldest_first_numbers(self):
        self.ticket('later.ready', 110)
        oldest = self.ticket('oldest.ready', 100)
        self.ticket('incomplete.staging', 90)
        self.assertEqual(self.run_inbox('scan')['saved'], ['000001', '000002'])
        item = self.root / 'inbox' / '000001'
        self.assertEqual(json.loads((item / 'source.json').read_text())['source_id'], 'oldest.ready')
        self.assertEqual((item / 'ticket.md').read_bytes(), b'Clerk request\r\n')
        self.assertEqual((item / 'attachments/001.bin').read_bytes(), b'\x00\xff\r\n')
        self.assertTrue(oldest.exists())
        self.assertEqual(self.run_inbox('scan')['saved'], [])

    def test_a_malformed_drop_does_not_block_a_valid_later_drop(self):
        malformed = self.drop / 'invalid.ready'
        malformed.mkdir()
        os.utime(malformed, (90, 90))
        self.ticket('good.ready', 100)
        result = self.run_inbox('scan')
        self.assertEqual(result['saved'], ['000001'])
        self.assertEqual([row['source_id'] for row in result['failed']], ['invalid.ready'])
        self.assertEqual(json.loads((self.root / 'inbox/000001/source.json').read_text())['source_id'],
                         'good.ready')
        self.assertTrue(malformed.is_dir())

    def test_preserves_known_file_type_without_reusing_sender_filename(self):
        ticket = self.ticket('safe.ready', 100)
        (ticket / 'untrusted packing slip.CSV').write_bytes(b'item,qty\r\nX,2\r\n')
        self.run_inbox('scan')
        item = self.root / 'inbox' / '000001'
        self.assertEqual((item / 'attachments/002.csv').read_bytes(), b'item,qty\r\nX,2\r\n')
        manifest = json.loads((item / 'source.json').read_bytes())
        self.assertEqual(manifest['attachments'][1]['original_name'], 'untrusted packing slip.CSV')

    def test_archives_only_after_complete_order_and_does_not_readmit_source(self):
        self.ticket('test.ready', 100)
        self.run_inbox('scan')
        order = self.root / 'work-orders' / '000001' / 'order.md'
        order.parent.mkdir()
        order.write_text('END OF ORDER\nnot complete')
        self.assertEqual(self.run_inbox('scan')['archived'], [])
        order.write_text('Order data\nEND OF ORDER\n')
        self.assertEqual(self.run_inbox('scan')['archived'], ['000001'])
        item = self.root / 'originals' / '000001'
        self.assertFalse((self.root / 'inbox' / '000001').exists())
        self.assertEqual((item / 'ticket.md').read_bytes(), b'Clerk request\r\n')
        self.assertEqual(self.run_inbox('scan')['saved'], [])

    def test_remote_mailpit_is_refused(self):
        p = subprocess.run([sys.executable, '-B', str(SCRIPT), '--root', str(self.root),
                            '--mailpit', 'http://192.0.2.8:8025', 'scan'], capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('numeric loopback', p.stderr)


if __name__ == '__main__':
    unittest.main()
