import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'inbox.py'
os.environ['ETHOS_ARCHIVE_SETTLE_SECONDS'] = '0'  # these suites archive right after writing; settle tests set their own
FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'senders'


def load_inbox():
    sys.path.insert(0, str(SCRIPT.parent))
    import inbox
    return inbox


def fake_mail(inbox, messages, parts=None):
    """A Mailpit stand-in: messages are (id, created, raw); parts maps id to (part_id, name, type, data)."""
    parts = parts or {}

    class Fake(inbox.Mailpit):
        def __init__(self):
            self.mailbox = 'r@x'

        def get(self, path):
            if path.startswith('/api/v1/messages?'):
                rows = [{'ID': i, 'Created': created, 'To': [{'Address': 'r@x'}]} for i, created, _ in messages]
                return json.dumps({'messages': rows if 'start=0' in path else []}).encode()
            for i, _, raw in messages:
                base = f'/api/v1/message/{i}'
                if path == base + '/raw':
                    return raw
                if path == base:
                    listed = [{'PartID': p, 'FileName': n, 'ContentType': t} for p, n, t, _ in parts.get(i, [])]
                    return json.dumps({'Attachments': listed}).encode()
                for part_id, _, _, data in parts.get(i, []):
                    if path == f'{base}/part/{part_id}':
                        if isinstance(data, Exception):
                            raise data
                        return data
            raise ValueError('Mailpit returned HTTP 404; nothing was followed')
    return Fake()


def hold_exclusively(path):
    """Open a file with no sharing, as a desktop app might; returns the release function."""
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    handle = kernel.CreateFileW(str(path), 0x80000000, 0, None, 3, 0x80, None)  # GENERIC_READ, no share
    if handle in (None, ctypes.c_void_p(-1).value):
        raise OSError(ctypes.get_last_error(), 'could not hold the file')
    return lambda: kernel.CloseHandle(wintypes.HANDLE(handle))


class InboxTest(unittest.TestCase):
    def setUp(self):
        temp_root = Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve()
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
        self.assertTrue((self.root / '.inbox-stop').exists())
        self.assertIsNone(self.run_inbox('status')['watcher'])
        self.assertTrue(self.run_inbox('resume')['watcher_pause_cleared'])
        self.assertFalse((self.root / '.inbox-stop').exists())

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
        self.assertEqual(self.run_inbox('scan')['no_work'], ['000001'])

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
                                  'source': 'mailpit', 'source_id': 'msg1',
                                  'sender_kind': 'unknown', 'domain_mismatch': None})  # no owner policy

    def test_sender_opt_out_survives_quoted_printable_capture(self):
        raw = (b'From: Sam@Supplier.Example\r\nTo: r@x\r\nMessage-ID: <captured@supplier.example>\r\n'
               b'Content-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: quoted-printable\r\n\r\n'
               b'File the report locally. No email reply is reque=\r\nsted. Please do not email a response.\r\n')
        record = self.capture_raw(raw)
        self.assertEqual(record.get('source_reply_veto'), 'sender-declined')
        page = (self.root / 'inbox/000001/intake-page.md').read_text(encoding='utf-8')
        self.assertIn('The sender explicitly declined an email reply', page)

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
        self.assertFalse((self.root / 'sender-records/000001.json').exists())
        capture = json.loads((self.root / 'sender-records/captures/000001.json').read_text())
        self.assertEqual((capture['source'], capture['source_id']), ('desk-drop', 'drop.ready'))
        self.assertNotIn('message_content_sha256', capture)

    def test_authored_content_digest_ignores_only_delivery_trace(self):
        import inbox
        data = (b'From: s@example.test\r\nTo: r@x\r\nMessage-ID: <same@example.test>\r\n'
                b'Subject: Correction\r\n\r\nSlip 42\r\n')
        self.capture_raw(b'Received: from relay then over loopback\r\n\tTrace only\r\n' + data)
        record = json.loads((self.root / 'sender-records/captures/000001.json').read_text())
        self.assertEqual(record['received_utc'], '2026-01-01T00:00:00+00:00')
        self.assertEqual(record['message_content_sha256'],
                         inbox.authored_message_digest(b'Return-Path: <s@example.test>\r\n' + data))
        self.assertNotEqual(record['message_content_sha256'], inbox.authored_message_digest(data.replace(b'42', b'43')))

    # 3F: one bad item, file or lock cannot stop the desk.

    def test_an_unfetchable_attachment_is_a_placeholder_and_the_item_still_publishes(self):
        inbox = load_inbox()
        raw = b'From: sam@supplier.example\r\nTo: r@x\r\nSubject: slip\r\n\r\nsee attached\r\n'
        parts = {'m1': [('2', 'slip.csv', 'text/csv', b'sku,qty\r\nA,1\r\n'),
                        ('3', 'scan.pdf', 'application/pdf', ValueError('Mailpit returned HTTP 404')),
                        ('../x', 'odd.txt', 'text/plain', b'never fetched')]}
        result = inbox.scan(self.root, fake_mail(inbox, [('m1', '2026-01-01T00:00:00+00:00', raw)], parts))
        self.assertEqual((result['saved'], result['failed']), (['000001'], []))
        item = self.root / 'inbox' / '000001'
        manifest = json.loads((item / 'source.json').read_text())
        files = [row['file'] for row in manifest['attachments']]
        self.assertEqual(files, ['attachments/001.csv', 'attachments/002.unavailable.txt',
                                 'attachments/003.unavailable.txt'])
        self.assertEqual((item / files[0]).read_bytes(), b'sku,qty\r\nA,1\r\n')
        self.assertIn('could not be fetched', (item / files[1]).read_text())
        self.assertEqual(manifest['attachments'][1]['original_name'], 'scan.pdf')
        self.assertEqual(manifest['attachments'][1]['review'], inbox.UNFETCHED)
        self.assertEqual(manifest['needs_human_review'], [f'{files[1]}: {inbox.UNFETCHED}',
                                                          f'{files[2]}: {inbox.UNFETCHED}'])
        self.assertEqual((item / 'message.eml').read_bytes(), raw)

    def test_images_and_scans_are_kept_byte_exact_and_flagged_for_human_review(self):
        drop = self.ticket('scans.ready', 100)
        payloads = {'photo.jpg': b'\xff\xd8\xff\xe0 synthetic jpeg', 'scan.pdf': b'%PDF-1.4\n<</Subtype/Image>>',
                    'text.pdf': b'%PDF-1.4\n<</Font<</F1 2 0 R>>>>', 'slip.csv': b'sku,qty\r\nA,1\r\n',
                    'renamed.dat': b'\x89PNG\r\n\x1a\n synthetic png'}
        for name, data in payloads.items():
            (drop / name).write_bytes(data)
        self.run_inbox('scan')
        item = self.root / 'inbox' / '000001'
        manifest = json.loads((item / 'source.json').read_text())
        flagged = {row['original_name']: row.get('review') for row in manifest['attachments']}
        for row in manifest['attachments']:
            if row['original_name'] in payloads:
                self.assertEqual((item / row['file']).read_bytes(), payloads[row['original_name']])
        unreadable = 'needs human review: not machine-readable'
        self.assertEqual(flagged, {'packing-slip.dat': None, 'photo.jpg': unreadable, 'renamed.dat': unreadable,
                                   'scan.pdf': unreadable, 'slip.csv': None, 'text.pdf': None})
        self.assertEqual(len(manifest['needs_human_review']), 3)

    def test_an_edge_mailpit_timestamp_is_a_bad_row_not_a_scan_stop(self):
        inbox = load_inbox()
        raw = b'From: sam@supplier.example\r\nTo: r@x\r\n\r\nbody\r\n'
        messages = [('edge', '0001-01-01T00:00:00+05:00', raw), ('good', '2026-01-01T00:00:00+00:00', raw)]
        result = inbox.scan(self.root, fake_mail(inbox, messages))
        self.assertEqual(result['saved'], ['000001'])
        self.assertEqual((result['failed'][0]['source_id'], result['failed'][0]['reason']),
                         ('edge', 'malformed list row (OverflowError)'))
        self.assertNotIn('mail_error', result)

    def test_a_failing_drop_listing_does_not_stop_mail(self):
        from unittest.mock import patch
        inbox = load_inbox()
        raw = b'From: sam@supplier.example\r\nTo: r@x\r\n\r\nbody\r\n'
        with patch.object(inbox.Path, 'glob', side_effect=PermissionError('listing refused')):
            result = inbox.scan(self.root, fake_mail(inbox, [('m1', '2026-01-01T00:00:00+00:00', raw)]))
        self.assertEqual(result['saved'], ['000001'])
        self.assertIn('desk-drop listing failed', result['failed'][0]['reason'])
        self.assertTrue(result['failed'][0]['retry'])

    @unittest.skipUnless(os.name == 'nt', 'a Windows sharing violation')
    def test_a_locked_drop_file_is_retried_and_does_not_block_later_drops(self):
        locked = self.ticket('locked.ready', 100)
        self.ticket('later.ready', 200)
        release = hold_exclusively(locked / 'packing-slip.dat')
        try:
            first = self.run_inbox('scan')
        finally:
            release()
        self.assertEqual(first['saved'], ['000001'])
        self.assertEqual((first['failed'][0]['source_id'], first['failed'][0]['retry']), ('locked.ready', True))
        self.assertEqual(json.loads((self.root / 'inbox/000001/source.json').read_text())['source_id'], 'later.ready')
        second = self.run_inbox('scan')
        self.assertEqual((second['saved'], second['failed']), (['000002'], []))
        self.assertEqual((self.root / 'inbox/000002/attachments/001.bin').read_bytes(), b'\x00\xff\r\n')

    def test_a_busy_scan_lock_does_not_kill_the_watcher(self):
        import io
        import sqlite3
        from contextlib import redirect_stderr, redirect_stdout
        from unittest.mock import patch
        inbox = load_inbox()
        holder = sqlite3.connect(self.root / '.inbox-lock.sqlite')
        self.addCleanup(holder.close)
        holder.execute('BEGIN IMMEDIATE')
        errors, output = io.StringIO(), io.StringIO()
        stop = lambda _seconds: (self.root / inbox.STOP_MARKER).write_text('stop')  # noqa: E731
        with (patch.object(inbox, 'SCAN_LOCK_TIMEOUT', 0.1), patch.object(inbox.time, 'sleep', side_effect=stop),
              redirect_stderr(errors), redirect_stdout(output)):
            inbox.run_loop(self.root, None, 'watch')
        self.assertIn('Inbox scan did not finish: database is locked', errors.getvalue())
        self.assertIn('"stopped": true', output.getvalue())

    # 3I: an order that requests no work files its original under no-work/.

    def test_no_work_original_is_filed_aside_and_numbers_stay_unique(self):
        self.ticket('wanted.ready', 100)
        self.ticket('unwanted.ready', 200)
        self.assertEqual(self.run_inbox('scan')['saved'], ['000001', '000002'])
        for number, header in (('000001', 'Work requested: Yes.'), ('000002', '**Work Requested:** no')):
            order = self.root / 'work-orders' / number / 'order.md'
            order.parent.mkdir(parents=True)
            order.write_text(f'# Work order {number}\n\n{header}\n\nEND OF ORDER\n')
        result = self.run_inbox('scan')
        self.assertEqual((result['archived'], result['no_work']), (['000001'], ['000002']))
        filed = self.root / 'no-work' / '000002'
        self.assertEqual((filed / 'ticket.md').read_bytes(), b'Clerk request\r\n')
        self.assertEqual(json.loads((filed / 'source.json').read_text())['source_id'], 'unwanted.ready')
        self.assertFalse((self.root / 'originals' / '000002').exists())
        self.assertEqual(self.run_inbox('scan')['saved'], [], 'a rescan adds nothing')
        (self.root / '.inbox-high-water.json').unlink()  # no-work alone still holds its number
        self.ticket('next.ready', 300)
        self.assertEqual(self.run_inbox('scan')['saved'], ['000003'])
        self.assertTrue((filed / 'ticket.md').exists(), 'no-work is never emptied')

    # ECH-6 H-04: the archive records the published package where Intake cannot write.

    def test_archive_records_a_package_manifest_of_the_order_and_every_attachment(self):
        import hashlib
        self.ticket('wanted.ready', 100)
        self.ticket('unwanted.ready', 200)
        self.run_inbox('scan')
        files = {'000001': {'order.md': '# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n',
                            'counts.txt': 'count=10\n', 'notes/detail.txt': 'nested\n'},
                 '000002': {'order.md': '# Work order 000002\n\nWork requested: No.\n\nEND OF ORDER\n'}}
        for number, named in files.items():
            for name, text in named.items():
                path = self.root / 'work-orders' / number / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(text.encode())
        result = self.run_inbox('scan')
        self.assertEqual((result['archived'], result['no_work']), (['000001'], ['000002']))
        for folder, number in (('originals', '000001'), ('no-work', '000002')):
            manifest = json.loads((self.root / folder / number / 'package.json').read_text())
            self.assertEqual(manifest['schema'], 'ethos.work-order-package.v1')
            self.assertEqual(manifest['number'], number)
            expected = sorted(({'path': f'work-orders/{number}/{name}',
                                'sha256': hashlib.sha256(text.encode()).hexdigest()}
                               for name, text in files[number].items()), key=lambda row: row['path'])
            self.assertEqual(manifest['files'], expected)
        self.assertFalse((self.root / 'inbox' / '000001').exists())

    def test_a_package_with_a_linked_attachment_is_held_not_archived(self):
        self.ticket('wanted.ready', 100)
        self.run_inbox('scan')
        folder = self.root / 'work-orders' / '000001'
        folder.mkdir(parents=True)
        os.link(self.root / 'inbox/000001/ticket.md', folder / 'borrowed.md')
        (folder / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        result = self.run_inbox('scan')
        self.assertEqual(result['archived'], [])
        self.assertIn('package', result['held'][0]['reason'])
        self.assertTrue((self.root / 'inbox' / '000001').is_dir())

    def test_an_order_beside_a_write_in_progress_waits_and_then_archives_whole(self):
        # 2026-11-30 gauntlet: the order landed while the slip was still a Hermes temp file; sealing the temp
        # file held 3 of 80 shipments for good. The archive waits for the rename, then seals the real slip.
        import hashlib
        self.ticket('wanted.ready', 100)
        self.run_inbox('scan')
        folder = self.root / 'work-orders' / '000001'
        folder.mkdir(parents=True)
        (folder / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        (folder / '.hermes-tmp.iLKumU').write_bytes(b'sku,qty\nA,1\n')
        result = self.run_inbox('scan')
        self.assertEqual(result['archived'], [])
        self.assertIn('still in progress', result['held'][0]['reason'])
        self.assertTrue((self.root / 'inbox' / '000001').is_dir())
        (folder / '.hermes-tmp.iLKumU').rename(folder / 'packing-slip.csv')
        result = self.run_inbox('scan')
        self.assertEqual(result['archived'], ['000001'])
        manifest = json.loads((self.root / 'originals' / '000001' / 'package.json').read_text())
        self.assertEqual([row['path'] for row in manifest['files']],
                         ['work-orders/000001/order.md', 'work-orders/000001/packing-slip.csv'])
        self.assertEqual(manifest['files'][1]['sha256'], hashlib.sha256(b'sku,qty\nA,1\n').hexdigest())

    def test_a_just_written_work_order_folder_waits_to_settle_then_archives(self):
        # 2026-11-30: order 000030 landed 0.32 s before its slip's temp file existed, so a temp-file
        # check alone sealed order.md by itself. The archive also waits until the folder is quiet.
        import time
        from unittest import mock
        inbox = load_inbox()
        with mock.patch.dict(os.environ):
            os.environ.pop('ETHOS_ARCHIVE_SETTLE_SECONDS', None)
            self.assertEqual(inbox.archive_settle_seconds(), 4.0)  # the live default
            os.environ['ETHOS_ARCHIVE_SETTLE_SECONDS'] = '-1'
            self.assertEqual(inbox.archive_settle_seconds(), 4.0)  # a bad value never shortens it
        self.ticket('wanted.ready', 100)
        self.run_inbox('scan')
        folder = self.root / 'work-orders' / '000001'
        folder.mkdir(parents=True)
        (folder / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        with mock.patch.dict(os.environ, {'ETHOS_ARCHIVE_SETTLE_SECONDS': '1.5'}):
            result = self.run_inbox('scan')
            self.assertEqual(result['archived'], [])
            self.assertIn('archived once it settles', result['held'][0]['reason'])
            self.assertTrue((self.root / 'inbox' / '000001').is_dir())
            (folder / 'packing-slip.csv').write_bytes(b'sku,qty\nA,1\n')  # the slip lands late
            time.sleep(1.6)
            result = self.run_inbox('scan')
        self.assertEqual(result['archived'], ['000001'])
        manifest = json.loads((self.root / 'originals' / '000001' / 'package.json').read_text())
        self.assertEqual([row['path'] for row in manifest['files']],
                         ['work-orders/000001/order.md', 'work-orders/000001/packing-slip.csv'])

    def test_a_temp_file_waits_even_in_a_settled_folder(self):
        import time
        from unittest import mock
        self.ticket('wanted.ready', 100)
        self.run_inbox('scan')
        folder = self.root / 'work-orders' / '000001'
        folder.mkdir(parents=True)
        (folder / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        (folder / '.hermes-tmp.AbCdEf').write_bytes(b'partial')
        time.sleep(1.1)
        with mock.patch.dict(os.environ, {'ETHOS_ARCHIVE_SETTLE_SECONDS': '1'}):
            result = self.run_inbox('scan')
            self.assertEqual(result['archived'], [])
            self.assertIn('still in progress', result['held'][0]['reason'])
            (folder / '.hermes-tmp.AbCdEf').rename(folder / 'packing-slip.csv')  # a rename keeps its mtime
            result = self.run_inbox('scan')
        self.assertEqual(result['archived'], ['000001'])

    def age_observations(self, seconds):
        """Move every recorded first sight of a temp file SECONDS into the past (the watcher's clock, not the file's)."""
        path = self.root / '.inbox-temps-seen.json'
        record = json.loads(path.read_text())
        for mark in record['seen'].values():
            mark['first'] -= seconds
        path.write_text(json.dumps(record))

    def test_a_crash_orphaned_temp_file_is_moved_aside_and_the_item_archives_without_it(self):
        import time
        self.ticket('wanted.ready', 100)
        self.run_inbox('scan')
        folder = self.root / 'work-orders' / '000001'
        folder.mkdir(parents=True)
        (folder / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        temp = folder / '.hermes-tmp.Orphan'
        temp.write_bytes(b'partial')
        old = time.time() - 3600  # an old date proves nothing: it is first seen now, so it waits
        os.utime(temp, (old, old))
        result = self.run_inbox('scan')
        self.assertEqual(result['archived'], [])
        self.assertIn('still in progress', result['held'][0]['reason'])
        self.assertNotIn('quarantined', result)
        self.age_observations(59)  # seen unchanged for 59 s: a write may still be in progress
        result = self.run_inbox('scan')
        self.assertEqual(result['archived'], [])
        self.assertNotIn('quarantined', result)
        self.age_observations(2)  # now over a minute unchanged across scans: left by a crash
        result = self.run_inbox('scan')
        self.assertEqual(result['archived'], ['000001'])
        (aside,) = result['quarantined']
        self.assertEqual((aside['number'], aside['kind']), ('000001', 'stale-temp'))
        self.assertTrue(aside['moved_to'].startswith('.inbox-quarantine/000001/.hermes-tmp.Orphan.'))
        self.assertEqual((self.root / aside['moved_to']).read_bytes(), b'partial')  # moved, never deleted
        self.assertFalse(temp.exists())
        manifest = json.loads((self.root / 'originals' / '000001' / 'package.json').read_text())
        self.assertEqual([row['path'] for row in manifest['files']], ['work-orders/000001/order.md'])
        self.assertEqual(manifest['set_aside'], [aside['moved_to']])  # durable: the archive says what was moved
        self.assertEqual(json.loads((self.root / '.inbox-temps-seen.json').read_text())['seen'], {})
        self.assertEqual(self.run_inbox('scan')['saved'], [])  # the aside folder spends no number

    def test_a_temp_file_that_changes_starts_its_minute_again(self):
        self.ticket('wanted.ready', 100)
        self.run_inbox('scan')
        folder = self.root / 'work-orders' / '000001'
        folder.mkdir(parents=True)
        (folder / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        temp = folder / '.hermes-tmp.Slow'
        temp.write_bytes(b'part')
        self.run_inbox('scan')
        self.age_observations(120)
        temp.write_bytes(b'part two')  # still being written: a new size, so a new first sight
        result = self.run_inbox('scan')
        self.assertNotIn('quarantined', result)
        self.assertTrue(temp.exists())
        self.age_observations(61)
        result = self.run_inbox('scan')
        self.assertEqual(result['archived'], ['000001'])
        self.assertEqual(len(result['quarantined']), 1)

    def test_a_future_dated_temp_file_waits_the_same_observed_minute(self):
        import time
        self.ticket('wanted.ready', 100)
        self.run_inbox('scan')
        folder = self.root / 'work-orders' / '000001'
        folder.mkdir(parents=True)
        (folder / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        temp = folder / '.hermes-tmp.Ahead'
        temp.write_bytes(b'partial')
        ahead = time.time() + 7200  # a skewed clock: neither "fresh" for hours nor stale at once
        os.utime(temp, (ahead, ahead))
        self.assertNotIn('quarantined', self.run_inbox('scan'))
        self.age_observations(61)
        result = self.run_inbox('scan')
        self.assertEqual(result['archived'], ['000001'])
        self.assertEqual(result['quarantined'][0]['number'], '000001')

    def test_the_watcher_keeps_set_aside_rows_in_the_held_record(self):
        inbox = load_inbox()
        row = {'number': '000004', 'kind': 'stale-temp', 'at': 1000.0, 'reason': 'r',
               'moved_to': '.inbox-quarantine/000004/.hermes-tmp.X.stamp'}
        inbox.write_held(self.root, [], now=1000.0, set_aside=[row])
        inbox.write_held(self.root, [{'number': '000005', 'reason': 'settling'}], now=1002.0)
        record = json.loads((self.root / inbox.HELD_RECORD).read_text())
        self.assertEqual(record['set_aside'], [{'number': '000004', 'moved_to': row['moved_to'], 'reason': 'r',
                                                'at': 1000.0}])
        self.assertEqual(record['held'][0]['number'], '000005')

    def test_the_watcher_keeps_items_without_a_page_in_the_held_record(self):
        inbox = load_inbox()
        inbox.write_held(self.root, [], now=1000.0, no_page=[{'number': '000003', 'reason': 'Refused: too large'}])
        inbox.write_held(self.root, [], now=1002.0)
        record = json.loads((self.root / inbox.HELD_RECORD).read_text())
        self.assertEqual(record['no_intake_page'], [{'number': '000003', 'reason': 'Refused: too large', 'at': 1000.0}])

    def test_an_item_too_slow_for_its_page_is_captured_without_one(self):
        from unittest import mock
        import sys as system
        import time as clock
        inbox = load_inbox()
        import intake_step
        self.ticket('wanted.ready', 100)
        stuck = [system.executable, '-I', '-B', '-c', 'import time; time.sleep(60)']
        start = clock.monotonic()
        with mock.patch.object(intake_step, '_capture_command', lambda *_args: stuck), \
                mock.patch.object(intake_step, 'HARD_SECONDS', 1):
            result = inbox.scan(self.root, None)
        self.assertLess(clock.monotonic() - start, 4)  # the child is killed; the scan lock is not held for it
        self.assertEqual((result['saved'], result['no_intake_page']), (['000001'], ['000001']))
        self.assertIn('not built within', result['no_intake_page_reasons'][0]['reason'])
        self.assertFalse((self.root / 'inbox' / '000001' / 'intake-page.md').exists())
        record = json.loads((self.root / inbox.HELD_RECORD).read_text())
        self.assertEqual(record['no_intake_page'][0]['number'], '000001')
        self.assertNotIn('updated', record)  # the watcher's freshness stamp is not faked by a capture

    def test_no_page_is_kept_even_when_a_later_item_fails_the_scan(self):
        from unittest import mock
        inbox = load_inbox()
        import intake_step
        self.ticket('first.ready', 100)
        self.ticket('second.ready', 200)
        real, calls = inbox.save_desk_drop, []

        def second_breaks(*args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise RuntimeError('unexpected fault')
            return real(*args, **kwargs)
        with mock.patch.object(intake_step, 'build_in_time', side_effect=intake_step.Refused('too large')), \
                mock.patch.object(inbox, 'save_desk_drop', second_breaks):
            with self.assertRaises(RuntimeError):
                inbox.scan(self.root, None)
        record = json.loads((self.root / inbox.HELD_RECORD).read_text())
        self.assertEqual([(row['number'], row['reason']) for row in record['no_intake_page']],
                         [('000001', 'Refused: too large')])

    def test_an_item_that_is_not_published_is_not_listed_without_a_page(self):
        from unittest import mock
        inbox = load_inbox()
        import intake_step
        self.ticket('wanted.ready', 100)
        real = Path.rename

        def refuse(path, target):
            if path.name.startswith('capture-'):
                raise PermissionError('held')
            return real(path, target)
        with mock.patch.object(intake_step, 'build_in_time', side_effect=intake_step.Refused('too large')), \
                mock.patch.object(Path, 'rename', refuse):
            result = inbox.scan(self.root, None)
        self.assertEqual(result['saved'], [])
        self.assertNotIn('no_intake_page', result)
        self.assertFalse((self.root / inbox.HELD_RECORD).exists())

    # --- third review: one scan's capture is bounded; the no-page note is safe ---------------------------

    def test_capture_stops_at_the_scan_budget_and_later_items_keep_their_order(self):
        from unittest import mock
        import time as clock
        inbox = load_inbox()
        names = [f'drop-{n}.ready' for n in range(6)]
        for n, name in enumerate(names):
            self.ticket(name, 100 + n)

        def slow(*_args):
            clock.sleep(0.25)
            return 'Refused: slow'
        passes = []
        with mock.patch.object(inbox, 'write_intake_page', slow), mock.patch.object(inbox, 'SCAN_CAPTURE_SECONDS', 0.5):
            start = clock.monotonic()
            first = inbox.scan(self.root, None)
            passes.append(clock.monotonic() - start)
            while len(numbered := sorted(p.name for p in (self.root / 'inbox').iterdir())) < len(names):
                passes.append(len(inbox.scan(self.root, None)['saved']))
                self.assertLess(len(passes), 10)
        self.assertLess(passes[0], 1.5)  # returns near the budget, not after all six slow items
        self.assertTrue(0 < len(first['saved']) < len(names), first)
        self.assertEqual(first['capture_deferred']['items'], len(names) - len(first['saved']))
        self.assertIn('captured next pass in the same order', first['capture_deferred']['reason'])
        captured = [json.loads((self.root / 'inbox' / n / 'source.json').read_text())['source_id'] for n in numbered]
        self.assertEqual(captured, names)  # numbers follow arrival order across passes

    def test_slow_steps_before_capture_never_starve_it(self):
        """The capture clock starts at the first capture: a slow archive pass still captures one item a scan."""
        from unittest import mock
        import time as clock
        inbox = load_inbox()
        for n in range(3):
            self.ticket(f'drop-{n}.ready', 100 + n)
        real = inbox.complete_orders

        def slow_orders(*args):
            clock.sleep(0.6)
            return real(*args)
        with mock.patch.object(inbox, 'complete_orders', slow_orders), \
                mock.patch.object(inbox, 'SCAN_CAPTURE_SECONDS', 0.5):
            result = inbox.scan(self.root, None)
        self.assertGreaterEqual(len(result['saved']), 1, result)

    def test_a_stop_request_ends_capture_after_the_current_item(self):
        from unittest import mock
        inbox = load_inbox()
        for n in range(3):
            self.ticket(f'drop-{n}.ready', 100 + n)

        def stop_now(root, *_args):
            (root / inbox.STOP_MARKER).write_text('stop requested\n', encoding='utf-8')
            return None
        with mock.patch.object(inbox, 'write_intake_page', stop_now):
            result = inbox.scan(self.root, None)
        self.assertEqual(result['saved'], ['000001'])
        self.assertEqual(result['capture_deferred'], {'items': 2, 'reason': 'stop requested'})

    def test_note_no_page_never_raises_and_never_replaces_an_unreadable_record(self):
        from unittest import mock
        inbox = load_inbox()
        import intake_step
        held = self.root / inbox.HELD_RECORD
        held.write_text(json.dumps({'schema': 'ethos.inbox-held.v1', 'updated': 5.0, 'held': [],
                                    'set_aside': [{'number': '000009'}], 'no_intake_page': 5}))
        self.ticket('wanted.ready', 100)
        with mock.patch.object(intake_step, 'build_in_time', side_effect=intake_step.Refused('too large')):
            result = inbox.scan(self.root, None)
        self.assertEqual((result['saved'], result['failed']), (['000001'], []))  # published, never "could not publish"
        record = json.loads(held.read_text())
        self.assertEqual((record['updated'], record['set_aside']), (5.0, [{'number': '000009'}]))
        self.assertEqual([row['number'] for row in record['no_intake_page']], ['000001'])
        held.write_text('{broken')
        self.assertFalse(inbox.note_no_page(self.root, '000002', 'r'))
        self.assertEqual(held.read_text(), '{broken')
        held.write_text(json.dumps({'held': [], 'set_aside': [{'number': '000009'}]}))
        before = held.read_text()
        real = Path.read_bytes

        def locked(path):
            if path.name == inbox.HELD_RECORD:
                raise PermissionError('being replaced')
            return real(path)
        with mock.patch.object(Path, 'read_bytes', locked), mock.patch.object(inbox.time, 'sleep'):
            self.assertFalse(inbox.note_no_page(self.root, '000002', 'r'))
        self.assertEqual(held.read_text(), before)
        with mock.patch.object(inbox, 'write_json', side_effect=TypeError('odd')):
            self.assertFalse(inbox.note_no_page(self.root, '000002', 'r'))  # never raises

    def test_write_held_adds_a_no_page_row_the_note_missed_once(self):
        inbox = load_inbox()
        row = {'number': '000004', 'reason': 'Refused: slow'}
        inbox.write_held(self.root, [], now=1000.0, no_page=[row])  # the note's write had failed
        self.assertTrue(inbox.note_no_page(self.root, '000005', 'Refused: big', now=1001.0))
        inbox.write_held(self.root, [], now=1002.0, no_page=[row, {'number': '000005', 'reason': 'Refused: big'}])
        record = json.loads((self.root / inbox.HELD_RECORD).read_text())
        self.assertEqual([(r['number'], r['at']) for r in record['no_intake_page']], [('000004', 1000.0),
                                                                                    ('000005', 1001.0)])

    def test_a_reason_is_one_clean_capped_line(self):
        inbox = load_inbox()
        reason = inbox.clean_reason('Refused: exited 1:\r\nTraceback\x1b[31m\u202eevil\u2028## heading' + 'x' * 400)
        self.assertTrue(reason.startswith('Refused: exited 1: Traceback [31m evil ## heading'), reason)
        self.assertEqual(len(reason), inbox.REASON_LIMIT)
        self.assertIsNone(inbox.REASON_NOISE.search(reason))

    def test_capture_writes_the_intake_page_into_the_item_before_it_is_visible(self):
        self.ticket('wanted.ready', 100)
        result = self.run_inbox('scan')
        self.assertEqual(result['saved'], ['000001'])
        self.assertNotIn('no_intake_page', result)
        page = (self.root / 'inbox' / '000001' / 'intake-page.md').read_text(encoding='utf-8')
        self.assertTrue(page.startswith('# Intake page for item 000001'))
        self.assertIn('not on this page (it was written when the item was captured)', page)
        self.assertIn('### ticket.md (desk drop)', page)
        self.assertEqual(list((self.root / 'inbox' / '000001').glob('.intake-page-*')), [])

    def test_a_page_that_cannot_be_built_never_stops_the_capture(self):
        from unittest import mock
        inbox = load_inbox()
        import intake_step
        self.ticket('wanted.ready', 100)
        with mock.patch.object(intake_step, 'build_in_time', side_effect=RuntimeError('broken page')):
            result = inbox.scan(self.root, None)
        self.assertEqual((result['saved'], result['no_intake_page']), (['000001'], ['000001']))
        self.assertIn('broken page', result['no_intake_page_reasons'][0]['reason'])
        item = self.root / 'inbox' / '000001'
        self.assertTrue((item / 'source.json').is_file())
        self.assertFalse((item / 'intake-page.md').exists())

    def test_a_future_dated_file_does_not_hold_the_archive_until_the_clock_catches_up(self):
        import time
        from unittest import mock
        inbox = load_inbox()
        folder = self.root / 'work-orders' / '000009'
        folder.mkdir(parents=True)
        path = folder / 'order.md'
        path.write_text('x')
        ahead = time.time() + 3600  # copied with its time, or a skewed clock: settled-unknown
        os.utime(path, (ahead, ahead))
        self.assertEqual(inbox.newest_write_age(folder), float('inf'))
        (folder / 'slip.csv').write_text('y')  # a real recent write still counts
        self.assertLess(inbox.newest_write_age(folder), 4)
        (folder / 'slip.csv').unlink()
        near = time.time() + 0.5  # just ahead: counts as written now, never a negative age
        os.utime(path, (near, near))
        self.assertEqual(inbox.newest_write_age(folder), 0.0)
        self.ticket('wanted.ready', 100)
        self.run_inbox('scan')
        order = self.root / 'work-orders' / '000001' / 'order.md'
        order.parent.mkdir(parents=True)
        order.write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        os.utime(order, (ahead, ahead))
        with mock.patch.dict(os.environ, {'ETHOS_ARCHIVE_SETTLE_SECONDS': '4'}):
            self.assertEqual(self.run_inbox('scan')['archived'], ['000001'])

    def test_the_watcher_survives_an_unexpected_fault_and_records_its_held_list(self):
        import io
        from contextlib import redirect_stderr, redirect_stdout
        from unittest import mock
        inbox = load_inbox()
        calls = []

        def fake_scan(root, mail):
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError('surprise')  # not in SCAN_ERRORS: it used to end the watcher
            if len(calls) == 3:
                (root / inbox.STOP_MARKER).write_text('stop\n')
            return {'saved': [], 'archived': [], 'failed': [], 'waiting': ['000001'],
                    'held': [{'number': '000001', 'reason': 'settling'}]}
        err = io.StringIO()
        with mock.patch.object(inbox, 'scan', fake_scan), mock.patch.object(inbox.time, 'sleep'), \
                redirect_stderr(err), redirect_stdout(io.StringIO()):
            inbox.run_loop(self.root, None, 'watch')
        self.assertEqual(len(calls), 3)
        self.assertIn('RuntimeError: surprise', err.getvalue())
        record = json.loads((self.root / inbox.HELD_RECORD).read_text())
        self.assertEqual([(row['number'], row['reason']) for row in record['held']], [('000001', 'settling')])
        first = record['held'][0]['since']
        inbox.write_held(self.root, [{'number': '000001', 'reason': 'still settling'}], now=first + 400)
        record = json.loads((self.root / inbox.HELD_RECORD).read_text())
        self.assertEqual(record['held'][0]['since'], first)  # held since it was first seen
        self.assertEqual(record['updated'], first + 400)
        inbox.write_held(self.root, [], now=first + 500)
        self.assertEqual(json.loads((self.root / inbox.HELD_RECORD).read_text())['held'], [])
        with mock.patch.object(inbox, 'scan', side_effect=RuntimeError('surprise')):
            with self.assertRaises(RuntimeError):  # a one-shot scan still fails loudly
                inbox.run_loop(self.root, None, 'scan')

    def rebind_fails(self, number, text):
        p = subprocess.run([sys.executable, '-B', str(SCRIPT), '--root', str(self.root), 'rebind', number],
                           capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn(text, p.stderr)

    def test_rebind_reseals_only_a_package_held_as_changed_and_keeps_the_old_manifest(self):
        import hashlib
        self.ticket('wanted.ready', 100)
        self.run_inbox('scan')
        folder = self.root / 'work-orders' / '000001'
        folder.mkdir(parents=True)
        (folder / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        self.run_inbox('scan')
        archive = self.root / 'originals' / '000001'
        old = (archive / 'package.json').read_bytes()
        self.rebind_fails('000001', 'not held for a changed package (bound)')  # a matching package stays
        (folder / '.hermes-tmp.Late').write_bytes(b'sku,qty\nA,1\n')  # the slip lands after the seal
        self.rebind_fails('000001', 'still in progress')
        (folder / '.hermes-tmp.Late').rename(folder / 'packing-slip.csv')
        (folder / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n')
        self.rebind_fails('000001', 'not complete')
        (folder / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        result = self.run_inbox('rebind', '000001')
        self.assertEqual(result['rebound'], '000001')
        self.assertEqual(result['previous_sha256'], hashlib.sha256(old).hexdigest())
        self.assertEqual(result['manifest_sha256'],
                         hashlib.sha256((archive / 'package.json').read_bytes()).hexdigest())
        self.assertIn('packing-slip.csv', result['changed'])
        self.assertEqual((self.root / result['previous_manifest']).read_bytes(), old)  # kept, not deleted
        self.assertEqual(result['files'], 2)
        self.rebind_fails('000001', 'not held for a changed package (bound)')  # once only
        self.rebind_fails('000002', '000002')  # no such archive

    def test_the_owner_binds_a_legacy_archive_once(self):
        self.ticket('wanted.ready', 100)
        self.run_inbox('scan')
        order = self.root / 'work-orders' / '000001' / 'order.md'
        order.parent.mkdir(parents=True)
        order.write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        self.run_inbox('scan')
        manifest = self.root / 'originals' / '000001' / 'package.json'
        manifest.unlink()  # a pre-ECH-6 archive
        bound = self.run_inbox('bind', '000001')
        self.assertEqual(bound['bound'], '000001')
        self.assertEqual(json.loads(manifest.read_text())['files'][0]['path'], 'work-orders/000001/order.md')
        again = subprocess.run([sys.executable, '-B', str(SCRIPT), '--root', str(self.root), 'bind', '000001'],
                               capture_output=True, text=True)
        self.assertNotEqual(again.returncode, 0)
        self.assertIn('already has a manifest', again.stderr)

    # 3J: each captured email's sender gets a model-free sender_kind.

    def capture_fixtures(self, names):
        inbox = load_inbox()
        messages = [(f'm{i}', f'2026-11-29T0{i}:00:00+00:00', (FIXTURES / f'{name}.eml').read_bytes())
                    for i, name in enumerate(names, 1)]
        result = inbox.scan(self.root, fake_mail(inbox, messages))
        self.assertEqual(len(result['saved']), len(names))
        records = [json.loads((self.root / 'sender-records' / f'{n}.json').read_text()) for n in result['saved']]
        manifests = [json.loads((self.root / 'inbox' / n / 'source.json').read_text()) for n in result['saved']]
        return result, records, manifests

    def test_each_sender_fixture_gets_its_kind(self):
        (self.root / 'owner').mkdir()
        (self.root / 'owner' / 'sender-policy.json').write_bytes((FIXTURES / 'sender-policy.json').read_bytes())
        names = ['internal', 'known_external', 'unknown', 'lookalike', 'internal_from_outside_reply_to']
        _, records, manifests = self.capture_fixtures(names)
        kinds = ['internal', 'known_external', 'unknown', 'unknown', 'unknown']
        self.assertEqual([r['sender_kind'] for r in records], kinds)
        self.assertEqual([m['sender_kind'] for m in manifests], kinds)
        mismatches = [None, None, None, {'lookalike_of': 'ourshop.test.invalid'},
                      {'reply_to_outside': 'collect.example.org'}]
        self.assertEqual([r['domain_mismatch'] for r in records], mismatches)
        self.assertEqual([m.get('domain_mismatch') for m in manifests], mismatches)
        self.assertEqual((records[4]['from'], records[4]['reply_to']),  # From stays the reply target
                         ('dana@ourshop.test.invalid', 'dana.clerk@collect.example.org'))
        self.assertTrue(all(r['schema'] == 'ethos.sender-record.v1' and r['message_id'] for r in records))

    def test_without_a_readable_owner_policy_every_sender_is_unknown(self):
        _, records, _ = self.capture_fixtures(['internal'])
        self.assertEqual(records[0]['sender_kind'], 'unknown')
        (self.root / 'owner').mkdir()
        (self.root / 'owner' / 'sender-policy.json').write_text('{"internal_domains": "ourshop.test.invalid"}')
        import shutil
        for folder in ('inbox', 'sender-records'):
            shutil.rmtree(self.root / folder)
        result, records, _ = self.capture_fixtures(['internal'])
        self.assertEqual(records[0]['sender_kind'], 'unknown')
        self.assertIn('unreadable', result['sender_policy_error'])

    def test_the_older_known_outside_key_is_still_read(self):
        (self.root / 'owner').mkdir()
        (self.root / 'owner' / 'sender-policy.json').write_text('{"known_outside_domains": ["supplier.example"]}')
        _, records, _ = self.capture_fixtures(['known_external'])
        self.assertEqual(records[0]['sender_kind'], 'known_external')

    def test_classification_needs_exact_ascii_equality_and_records_mismatches(self):
        inbox = load_inbox()
        policy = {'internal_domains': frozenset({'ourshop.test.invalid'}),
                  'known_external_domains': frozenset({'supplier.example'})}
        punycode = '\u043eurshop'.encode('idna').decode()  # Cyrillic o, as mail carries it
        lookalike = {'lookalike_of': 'ourshop.test.invalid'}
        cases = {'a@OurShop.Test.Invalid': ('internal', None), 'a@supplier.example': ('known_external', None),
                 'a@\u043eurshop.test.invalid': ('unknown', lookalike),
                 'a@\uff4furshop.test.invalid': ('unknown', lookalike),
                 f'a@{punycode}.test.invalid': ('unknown', lookalike),
                 'a@ourhsop.test.invalid': ('unknown', lookalike), 'a@ourshopp.test.invalid': ('unknown', lookalike),
                 'a@ourshop.test.invalid.billing.example': ('unknown', lookalike),
                 'a@mail.ourshop.test.invalid': ('unknown', None), 'a@faraway.example': ('unknown', None),
                 'a@ourshop.test.invalid.' + 'x' * 250 + '.example': ('unknown', None)}  # over 255: not compared
        for sender, expected in cases.items():
            with self.subTest(sender=sender):
                self.assertEqual(inbox.classify_sender(sender, None, False, policy), expected)
        internal = 'a@ourshop.test.invalid'
        self.assertEqual(inbox.classify_sender(internal, 'b@ourshop.test.invalid', True, policy), ('internal', None))
        self.assertEqual(inbox.classify_sender(internal, 'b@Pay.Example', True, policy),
                         ('unknown', {'reply_to_outside': 'pay.example'}))
        self.assertEqual(inbox.classify_sender(internal, None, True, policy),
                         ('unknown', {'reply_to_outside': 'unreadable Reply-To'}),
                         'a Reply-To that cannot be read as one address counts as outside')

    def test_remote_mailpit_is_refused(self):
        p = subprocess.run([sys.executable, '-B', str(SCRIPT), '--root', str(self.root),
                            '--mailpit', 'http://192.0.2.8:8025', 'scan'], capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('numeric loopback', p.stderr)


if __name__ == '__main__':
    unittest.main()
