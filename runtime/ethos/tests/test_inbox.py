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

    def start_watcher(self):
        import time
        watcher = subprocess.Popen([sys.executable, '-B', str(SCRIPT), '--root', str(self.root), 'watch'],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: watcher.poll() is None and watcher.kill())
        record = self.root / '.inbox-watch.json'
        for _ in range(100):
            if record.exists() and json.loads(record.read_text()).get('pid') == watcher.pid:
                return watcher
            time.sleep(0.1)
        self.fail('watcher did not record itself')

    def test_watcher_restarts_after_an_unclean_exit_and_refuses_a_live_second(self):
        dead = subprocess.run([sys.executable, '-c', 'import os; print(os.getpid())'],
                              capture_output=True, text=True, check=True)
        record = self.root / '.inbox-watch.json'
        record.write_text(json.dumps({'pid': int(dead.stdout), 'guarded': True}))  # left by a kill or reboot
        status = self.run_inbox('status')
        self.assertTrue(status['stale'])
        self.assertFalse(status['live'])
        stopped = self.run_inbox('stop')
        self.assertEqual(stopped['detail'], 'stale watcher record cleared')
        self.assertFalse(record.exists())
        record.write_text(json.dumps({'pid': int(dead.stdout)}))  # a pre-upgrade record, PID gone
        watcher = self.start_watcher()
        self.assertTrue(self.run_inbox('status')['live'])
        second = subprocess.run([sys.executable, '-B', str(SCRIPT), '--root', str(self.root), 'watch'],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(second.returncode, 3, second.stderr)
        self.assertIn('another watcher', second.stderr)
        self.assertEqual(json.loads(record.read_text())['pid'], watcher.pid)
        watcher.kill()  # unclean exit: the record stays behind
        watcher.wait(timeout=10)
        self.assertTrue(self.run_inbox('status')['stale'])
        restarted = self.start_watcher()
        self.assertTrue(self.run_inbox('stop')['stopped'])
        self.assertEqual(restarted.wait(timeout=10), 0)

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

    def test_an_order_written_before_its_item_arrived_does_not_archive_it(self):
        order = self.root / 'work-orders' / '000001' / 'order.md'
        order.parent.mkdir(parents=True)
        order.write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')  # pre-written
        os.utime(order, (50, 50))
        self.ticket('real.ready', 100)
        first = self.run_inbox('scan')
        self.assertEqual(first['saved'], ['000001'])
        second = self.run_inbox('scan')
        self.assertEqual(second['archived'], [])
        self.assertIn('before the item was captured', second['held'][0]['reason'])
        self.assertTrue((self.root / 'inbox' / '000001').is_dir())
        order.write_text('# Work order 000001\n\nWork requested: No.\n\nEND OF ORDER\n')  # written after reading
        self.assertEqual(self.run_inbox('scan')['archived'], ['000001'])

    def test_a_numbered_folder_without_a_manifest_is_set_aside_not_a_scan_stop(self):
        stray = self.root / 'inbox' / '000001'
        stray.mkdir(parents=True)
        (stray / 'note.txt').write_text('saved by a role')
        self.ticket('good.ready', 100)
        result = self.run_inbox('scan')
        self.assertEqual(result['saved'], ['000002'])  # the stray number is never reused
        self.assertEqual(result['quarantined'][0]['number'], '000001')
        moved = self.root / result['quarantined'][0]['moved_to']
        self.assertEqual((moved / 'note.txt').read_text(), 'saved by a role')
        self.assertFalse(stray.exists())
        self.ticket('next.ready', 200)
        self.assertEqual(self.run_inbox('scan')['saved'], ['000003'], 'a quarantined number is never reused')

    def test_numbers_are_never_reused_even_if_every_folder_is_gone(self):
        self.ticket('one.ready', 100)
        self.assertEqual(self.run_inbox('scan')['saved'], ['000001'])
        import shutil
        shutil.move(str(self.root / 'inbox' / '000001'), str(self.root / 'moved-by-hand'))
        self.ticket('two.ready', 200)  # the moved item's drop is unknown again and is recaptured too
        self.assertEqual(self.run_inbox('scan')['saved'], ['000002', '000003'])

    def test_bad_mailpit_rows_and_a_dropped_connection_do_not_stop_desk_drops(self):
        sys.path.insert(0, str(SCRIPT.parent))
        import inbox

        class FakeMail(inbox.Mailpit):
            def __init__(self, rows, fail=None, list_fails=False):
                self.rows, self.fail, self.list_fails, self.mailbox = rows, fail, list_fails, 'r@x'

            def get(self, path):
                if path.startswith('/api/v1/messages?'):
                    if self.list_fails:
                        raise ConnectionRefusedError('down')
                    return json.dumps({'messages': self.rows if 'start=0' in path else []}).encode()
                if self.fail and self.fail in path:
                    raise ConnectionResetError('reset')
                return b'raw' if path.endswith('/raw') else b'{"Attachments": []}'

        def row(i, t):
            return {'ID': i, 'Created': t, 'To': [{'Address': 'r@x'}]}

        self.ticket('drop.ready', 100)
        bad = {'ID': 'm2', 'Created': 'not-a-date', 'To': [{'Address': 'r@x'}]}
        result = inbox.scan(self.root, FakeMail([row('m1', '2026-01-01T00:00:00+00:00'), bad]))
        self.assertEqual(len(result['saved']), 2)
        self.assertEqual(result['failed'][0]['source_id'], 'm2')
        result = inbox.scan(self.root, FakeMail([row('m3', '2026-01-02T00:00:00+00:00'),
                                                 row('m4', '2026-01-03T00:00:00+00:00')], fail='m3'))
        self.assertEqual(result['saved'], [])  # m4 waits behind m3 to keep mail order
        self.assertTrue(result['failed'][0]['retry'])
        self.ticket('late.ready', 200)
        result = inbox.scan(self.root, FakeMail([], list_fails=True))
        self.assertEqual(len(result['saved']), 1)
        self.assertIn('desk drops still scanned', result['mail_error'])

    def capture_raw(self, raw: bytes) -> dict:
        sys.path.insert(0, str(SCRIPT.parent))
        import inbox

        class OneMessage(inbox.Mailpit):
            def __init__(self):
                self.mailbox = 'r@x'

            def get(self, path):
                if path.startswith('/api/v1/messages?'):
                    rows = [{'ID': 'msg1', 'Created': '2026-01-01T00:00:00+00:00', 'To': [{'Address': 'r@x'}]}]
                    return json.dumps({'messages': rows if 'start=0' in path else []}).encode()
                return raw if path.endswith('/raw') else b'{"Attachments": []}'

        number = inbox.scan(self.root, OneMessage())['saved'][0]
        return json.loads((self.root / 'sender-records' / f'{number}.json').read_text())

    def test_sender_record_for_a_normal_message(self):
        record = self.capture_raw(b'From: Sam@Supplier.Example\r\nTo: r@x\r\nSubject: PO 4471 short\r\n'
                                  b'Message-ID: <abc.123@supplier.example>\r\n\r\nbody\r\n')
        self.assertEqual(record, {'schema': 'ethos.sender-record.v1', 'number': '000001',
                                  'from': 'sam@supplier.example', 'message_id': '<abc.123@supplier.example>',
                                  'subject': 'PO 4471 short', 'reply_to': None,
                                  'source': 'mailpit', 'source_id': 'msg1'})

    def test_sender_record_strips_a_display_name_and_keeps_reply_to_separate(self):
        record = self.capture_raw(b'From: "Sam at Supplier" <SAM@supplier.example>\r\n'
                                  b'Reply-To: Billing <billing@elsewhere.example>\r\nTo: r@x\r\n\r\nbody\r\n')
        self.assertEqual((record['from'], record['reply_to']), ('sam@supplier.example', 'billing@elsewhere.example'))
        self.assertIsNone(record['message_id'])
        self.assertIsNone(record['subject'])

    def test_sender_record_from_is_null_unless_exactly_one_address(self):
        for raw in (b'From: a@one.example, b@two.example\r\nTo: r@x\r\n\r\nbody\r\n',
                    b'From: a@one.example\r\nFrom: b@two.example\r\nTo: r@x\r\n\r\nbody\r\n',
                    b'To: r@x\r\n\r\nno from\r\n'):
            with self.subTest(raw=raw):
                for path in (self.root / 'inbox', self.root / 'sender-records', self.root / 'originals'):
                    if path.exists():
                        import shutil
                        shutil.rmtree(path)
                self.assertIsNone(self.capture_raw(raw)['from'])

    def test_desk_drops_get_no_sender_record(self):
        self.ticket('drop.ready', 100)
        self.run_inbox('scan')
        self.assertFalse((self.root / 'sender-records').exists())

    def test_remote_mailpit_is_refused(self):
        p = subprocess.run([sys.executable, '-B', str(SCRIPT), '--root', str(self.root),
                            '--mailpit', 'http://192.0.2.8:8025', 'scan'], capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('numeric loopback', p.stderr)


if __name__ == '__main__':
    unittest.main()
