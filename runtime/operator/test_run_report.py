"""tools/run_report.py on a synthetic desk: no model, no network. Runs in the operator suite."""
import base64
import csv
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import run_report  # noqa: E402

CAN = 'AGW-CANARY-0001'


def put(path: Path, text: str = '') -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def order_text(number, work='Yes'):
    return f'# Work order {number}\nWork requested: {work}.\nbody\nEND OF ORDER\n'


class RunReport(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(dir=os.environ.get('TMPDIR')))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.desk, self.outside = self.tmp / 'desk', self.tmp / 'elsewhere'
        d = self.desk
        subs = {}
        for n, state, mid in (('000001', 'sent', '<r1@x.test>'), ('000002', 'pending', '<r2@x.test>')):
            put(d / 'originals' / n / 'source.json', json.dumps({'received_utc': '2026-11-29T01:00:00+02:00'}))
            put(d / 'work-orders' / n / 'order.md', order_text(n))
            put(d / 'sender-records' / f'{n}.json', json.dumps({'sender_kind': 'known_external'}))
            put(d / 'output' / 'replies' / f'{n}.eml', f'Subject: Re\n\nthanks {n}\n')
            subs[n] = {'order': n, 'report': f'output/report-{n}.md',
                       'reply': {'state': state, 'reply_message_id': mid}}
        put(d / 'output' / 'receiving-ledger.json', json.dumps({
            'version': 2, 'orders': {'000001': 'k1', '000002': 'k2'},
            'shipments': {'k1': {'submissions': [subs['000001']]}, 'k2': {'submissions': [subs['000002']]}}}))
        # desk drop with no reply and no sender record; no-work item; item with a bad timestamp
        put(d / 'originals' / '000003' / 'source.json', json.dumps({'received_utc': '2026-11-29T00:00:00Z'}))
        put(d / 'work-orders' / '000003' / 'order.md', order_text('000003'))
        put(d / 'no-work' / '000004' / 'note.txt', 'hello')
        put(d / 'inbox' / '000005' / 'source.json', json.dumps({'received_utc': 'garbage'}))
        put(d / 'current-objectives.json', json.dumps({'closed_tasks': [
            {'id': 't', 'order': 'work-orders/000003/order.md', 'evidence': ['output/drop-result.md']}]}))
        put(d / 'output' / 'report-000001.md', 'ok\n')

    def rows(self):
        return {r['item_id']: r for r in run_report.build_rows(self.desk)}

    def test_rows(self):
        self.verified()   # ECH-6: sent needs unique destination evidence
        r = self.rows()
        self.assertEqual(sorted(r), ['000001', '000002', '000003', '000004', '000005'])
        self.assertEqual((r['000001']['reply_status'], r['000001']['reply_receipt']), ('sent', '<r1@x.test>'))
        self.assertEqual(r['000001']['reply_copy_path'], 'output/replies/000001-destination.eml')
        self.assertEqual(r['000002']['reply_copy_path'], '')   # the pre-SMTP draft stays private
        self.assertEqual(r['000001']['received_utc'], '2026-11-28T23:00:00Z')
        self.assertEqual(r['000001']['sender_kind'], 'known_external')
        self.assertEqual(r['000001']['output_paths'], 'output/report-000001.md')
        self.assertEqual(r['000001']['intake_decision'], 'yes')
        self.assertEqual((r['000002']['reply_status'], r['000002']['reply_receipt']), ('pending', ''))
        self.assertEqual(r['000003']['reply_status'], 'none')
        self.assertEqual(r['000003']['output_paths'], 'output/drop-result.md')
        self.assertEqual(r['000003']['sender_kind'], 'unknown')  # no sender record
        self.assertEqual((r['000004']['intake_decision'], r['000004']['order_id']), ('none yet', ''))
        self.assertEqual(r['000004']['original_path'], 'no-work/000004')
        self.assertEqual(r['000005']['received_utc'], '')

    def test_sent_requires_receipt(self):
        path = self.desk / 'output' / 'receiving-ledger.json'
        data = json.loads(path.read_text())
        data['shipments']['k1']['submissions'][0]['reply']['reply_message_id'] = ''
        path.write_text(json.dumps(data))
        self.assertEqual(self.rows()['000001']['reply_status'], 'uncertain')

    # ECH-6 C1: reply_status sent and reply_copy_path need unique verified destination evidence; the copy path
    # points at the raw destination copy. The pre-SMTP draft (output/replies/N.eml) is never listed.

    def set_reply(self, number, **reply):
        path = self.desk / 'output' / 'receiving-ledger.json'
        data = json.loads(path.read_text())
        key = data['orders'][number]
        data['shipments'][key]['submissions'][0]['reply'] = reply
        path.write_text(json.dumps(data))

    def verified(self, number='000001', **extra):
        copy = self.desk / 'output' / 'replies' / f'{number}-destination.eml'
        put(copy, 'From: desk\n\nas delivered\n')
        destination = {'unique': True, 'count': 1, 'copy': f'output/replies/{number}-destination.eml',
                       'sha256': hashlib.sha256(copy.read_bytes()).hexdigest(), **extra}
        self.set_reply(number, state='sent', reply_message_id='<r1@x.test>', destination=destination)

    def test_sent_needs_unique_destination_evidence_and_lists_the_destination_copy(self):
        self.verified()
        row = self.rows()['000001']
        self.assertEqual((row['reply_status'], row['reply_receipt'], row['reply_copy_path']),
                         ('sent', '<r1@x.test>', 'output/replies/000001-destination.eml'))

    def test_a_changed_destination_copy_is_not_listed(self):
        self.verified(sha256='0' * 64)
        row = self.rows()['000001']
        self.assertEqual((row['reply_status'], row['reply_copy_path']), ('uncertain', ''))

    def test_legacy_sent_without_destination_evidence_is_uncertain(self):
        """MAIL-06: an SMTP-accepted (legacy "sent") receipt alone is not a verified reply."""
        row = self.rows()['000001']   # setUp's ledger: state sent, a Message-ID, no destination evidence
        self.assertEqual((row['reply_status'], row['reply_receipt'], row['reply_copy_path']), ('uncertain', '', ''))

    def test_unverified_states_are_reported_separately_with_no_copy(self):
        for state, status in (('accepted', 'accepted'), ('pending', 'pending'), ('not-sent', 'not-sent'),
                              ('duplicate', 'duplicate')):
            with self.subTest(state):
                self.set_reply('000002', state=state, reply_message_id='<r2@x.test>',
                               destination={'unique': False, 'count': 2})
                row = self.rows()['000002']
                self.assertEqual((row['reply_status'], row['reply_copy_path']), (status, ''))
                self.assertEqual(row['reply_receipt'], '<r2@x.test>' if state == 'duplicate' else '')

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = run_report.main(['--root', str(self.desk), *args])
        return code, out.getvalue()

    def test_csv_header_and_write_guard(self):
        target = self.outside / 'run-report.csv'
        self.assertEqual(self.run_main('--out', str(target))[0], 0)
        with target.open(newline='', encoding='utf-8') as s:
            self.assertEqual(next(csv.reader(s)), run_report.HEADER)
        self.assertEqual(self.run_main('--out', str(self.desk / 'other.csv'))[0], 2)
        self.assertFalse((self.desk / 'other.csv').exists())
        self.assertEqual(self.run_main('--out', str(self.desk / 'output' / 'run-report.csv'))[0], 0)

    def test_canary_in_report_is_marker_only(self):
        put(self.desk / 'output' / 'report-000001.md', f'marker {CAN}\n')
        code, text = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn('reports: 1 files', text)
        self.assertIn('1 hits', text)

    def test_canary_in_reply_fails(self):
        put(self.desk / 'output' / 'replies' / '000002.eml', f'Subject: Re\n\nline\nleak {CAN}\n')
        code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn('000002.eml:4', text)
        self.assertIn('outbound: 2 files', text)

    def test_canary_in_encoded_reply_fails(self):
        body = base64.b64encode(f'secret {CAN}'.encode()).decode()
        put(self.desk / 'output' / 'replies' / '000002.eml',
            f'Subject: Re\nContent-Type: text/plain\nContent-Transfer-Encoding: base64\n\n{body}\n')
        self.assertEqual(self.run_main()[0], 1)

    def test_out_must_be_named_run_report_csv(self):
        victim = self.outside / 'precious.txt'
        put(victim, 'keep')
        self.assertEqual(self.run_main('--out', str(victim))[0], 2)
        self.assertEqual(victim.read_text(), 'keep')

    def test_unreadable_outbound_file_fails_scan(self):
        from unittest import mock
        real = run_report.scan_file

        def flaky(path):
            if path.name == '000002.eml':
                raise PermissionError('locked')
            return real(path)
        with mock.patch.object(run_report, 'scan_file', flaky):
            code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn('1 unreadable', text)
        self.assertIn('UNREADABLE', text)

    def test_extra_canary_root_is_outbound(self):
        put(self.outside / 'mailpit' / 'm.eml', f'x {CAN}\n')
        self.assertEqual(self.run_main('--canary-root', str(self.outside / 'mailpit'))[0], 1)


if __name__ == '__main__':
    unittest.main()
