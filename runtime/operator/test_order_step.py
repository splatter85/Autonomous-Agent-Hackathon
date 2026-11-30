"""order_step.py: one receiving order in prepare + finish, on synthetic desks (same fixtures as test_receiving).

No model, no network beyond the loopback fake SMTP server the receiving tests use; Mailpit is a stand-in that
serves exactly what the fake SMTP server received. On Windows set TMPDIR outside the checkout first.
"""
import json
import os
import subprocess
import sys
import time
import unittest
from email import message_from_bytes, policy
from pathlib import Path

os.environ['ETHOS_ARCHIVE_SETTLE_SECONDS'] = '0'   # fixtures archive right after writing, as in test_inbox

from runtime.operator.test_receiving import (CASE, DESK_ADDRESS, ORIGINAL_ID, RECEIVING, ROOT, SENDER, DeskCase,
                                             FakeSMTP)

import desk  # noqa: E402  (test_receiving put the receiving folder on sys.path)
import ledger  # noqa: E402
import order_step  # noqa: E402
import reply  # noqa: E402

ETHOS = ROOT.parent / 'ethos'
OBJECTIVES = ETHOS / 'objectives.py'
sys.path.insert(0, str(ETHOS))
import inbox  # noqa: E402

SESSION = 'local-fixture-worker-session'
REPORT = 'output/receiving-report-PO-OP2-731.md'


class OrderStepCase(DeskCase):
    def setUp(self):
        super().setUp()
        for name in ('no-work',):
            (self.root / name).mkdir()
        run = subprocess.run([sys.executable, '-B', str(OBJECTIVES), '--root', str(self.root), 'init',
                              '--objective', 'Synthetic receiving work.', '--mode', 'rolling'],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        (self.root / 'role-bindings.json').write_text(json.dumps(
            {'schema': 'ethos.role-bindings.v1', 'roles': {'worker': {'session_id': SESSION}}}), encoding='utf-8')
        (self.root / '.inbox-watch.json').write_text(json.dumps({'mailbox': DESK_ADDRESS}), encoding='utf-8')
        self.smtp = FakeSMTP()
        self.addCleanup(self.smtp.close)
        (self.root / 'mail.json').write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': self.smtp.port,
                                                         'mailpit_http': 'http://127.0.0.1:8025'}), encoding='utf-8')

    # --- fixtures ---------------------------------------------------------------------------------------
    def admit(self, number):
        """These desks run the real objectives.py: order_step admits the task itself, so no stand-in record."""

    def arrive(self, number: str, *, archive: bool = True, text: str | None = None, **order):
        """Capture an item, let Intake write the order (DeskCase.order) and archive it through the real spool."""
        item = self.root / 'inbox' / number
        item.mkdir(parents=True)
        (item / 'ticket.md').write_text('synthetic ticket', encoding='utf-8')
        (item / 'source.json').write_text(json.dumps({'number': number, 'source': 'desk-drop',
                                                      'source_id': number}), encoding='utf-8')
        self.order(number, **order)
        path = self.root / 'work-orders' / number / 'order.md'
        if text is not None:
            path.write_text(text, encoding='utf-8')
        later = time.time() + 5
        os.utime(path, (later, later))   # written after capture, as the spool requires
        if archive:
            inbox.complete_orders(self.root / 'inbox', self.root / 'work-orders', self.root / 'originals',
                                  self.root / 'no-work')

    def prepare(self, number='000001', **extra):
        return order_step.prepare(self.root, number, objectives=OBJECTIVES, **extra)

    def finish(self, number='000001', **extra):
        extra.setdefault('get', self.mailpit)
        return order_step.finish(self.root, number, objectives=OBJECTIVES, **extra)

    def mailpit(self, path):
        """Mailpit as the fake SMTP server filled it."""
        rows = []
        for index, message in enumerate(self.smtp.messages):
            parsed = message_from_bytes(message['data'], policy=policy.default)
            rows.append({'ID': f'm{index}', 'MessageID': parsed['Message-ID'].strip('<>'),
                         'To': [{'Address': str(parsed['To'])}], 'Subject': str(parsed['Subject'])})
        if path.startswith('/api/v1/messages?'):
            return json.dumps({'messages': rows if 'start=0' in path else [], 'total': len(rows)}).encode()
        for index, message in enumerate(self.smtp.messages):
            if path == f'/api/v1/message/m{index}/raw':
                return message['data']
        raise desk.DeskError('Mailpit returned HTTP 404')

    def status(self):
        run = subprocess.run([sys.executable, '-B', str(OBJECTIVES), '--root', str(self.root), 'status'],
                             capture_output=True, text=True)
        return json.loads(run.stdout)

    def add_prose(self, report=REPORT):
        path = self.root / report
        path.write_text('# Receiving report for PO-OP2-731\n\nWorker prose that must survive.\n\n'
                        + path.read_text(encoding='utf-8'), encoding='utf-8')
        return path.read_text(encoding='utf-8')

    def reply_state(self, number='000001'):
        return ledger.find(ledger.load(self.root), number)[1]['reply']


class PrepareTest(OrderStepCase):
    def test_desk_drop_happy_path_through_the_command_line(self):
        self.arrive('000001')
        run = subprocess.run([sys.executable, '-B', str(RECEIVING / 'order_step.py'), 'prepare', '--root',
                              str(self.root), '--order', '000001', '--objectives', str(OBJECTIVES)],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        out = json.loads(run.stdout)
        self.assertEqual((out['class'], out['po'], out['shipment'], out['route'], out['report']),
                         ('ready', 'PO-OP2-731', 'SH-OP2-731', 'desk-drop', REPORT))
        self.assertEqual(out['register']['status'], 'new')
        self.assertEqual(set(out['reconcile']['flagged']), {'TAG-02', 'TRAY-10', 'STRAP-03'})
        self.assertEqual(out['admit']['task'], 'task-000001')
        self.assertTrue((self.root / REPORT).is_file())
        self.assertEqual(self.status()['current_task']['order'], 'work-orders/000001/order.md')
        self.add_prose()
        code, done = self.finish()
        self.assertEqual((code, done['class'], done['verify']), (0, 'done', []), done)
        self.assertNotIn('send', done)
        self.assertEqual(self.smtp.connections, 0)
        self.assertIsNone(self.status()['current_task'])
        self.assertEqual(self.status()['closed_tasks'][0]['evidence'], [REPORT, 'output/receiving-ledger.json'])

    def test_no_work_does_nothing(self):
        self.arrive('000001', text='# Work order 000001\n\nWork requested: No.\n\nNothing to do.\n\nEND OF ORDER\n')
        code, out = self.prepare()
        self.assertEqual((code, out['class']), (2, 'no-work'))
        self.assertIsNone(self.status()['current_task'])
        self.assertFalse((self.root / 'output' / 'receiving-ledger.json').exists())

    def test_incomplete_order_is_refused(self):
        self.arrive('000001', archive=False, complete=False)
        code, out = self.prepare()
        self.assertEqual((code, out['class']), (2, 'incomplete'))
        self.assertIsNone(self.status()['current_task'])

    def test_held_admission_does_nothing_further(self):
        self.arrive('000001', archive=False, email=True)          # not archived: objectives holds it
        code, out = self.prepare()
        self.assertEqual((code, out['class']), (2, 'held'), out)
        self.assertIn('not archived', out['admit'])
        self.assertIsNone(self.status()['current_task'])
        self.assertFalse((self.root / 'output' / 'receiving-ledger.json').exists())
        self.assertFalse((self.root / REPORT).exists())
        self.assertNotIn('register', out)
        self.assertEqual(self.smtp.connections, 0)

    def test_a_second_order_while_another_task_is_open_is_held(self):
        self.arrive('000001')
        self.assertEqual(self.prepare()[0], 0)
        self.arrive('000002', slip=(CASE / 'desk-drop' / 'packing-slip.csv').read_bytes())
        code, out = self.prepare('000002')
        self.assertEqual((code, out['class']), (2, 'held'))
        self.assertIn('still open', out['admit'])
        self.assertNotIn('000002', ledger.load(self.root)['orders'])

    def test_wrong_session_is_refused(self):
        self.arrive('000001')
        code, out = self.prepare(session='local-somebody-else')
        self.assertEqual((code, out['class']), (2, 'session'))
        self.assertIsNone(self.status()['current_task'])

    def test_rerun_keeps_an_edited_report(self):
        self.arrive('000001')
        self.assertEqual(self.prepare()[0], 0)
        edited = self.add_prose()
        code, out = self.prepare()
        self.assertEqual((code, out['report_state']['state'], out['admit']['state']), (0, 'kept', 'already-current'))
        self.assertEqual(out['register']['status'], 'already-registered')
        self.assertEqual((self.root / REPORT).read_text(encoding='utf-8'), edited)

    def test_a_report_that_does_not_verify_is_never_overwritten_without_rebuild(self):
        self.arrive('000001')
        self.assertEqual(self.prepare()[0], 0)
        broken = (self.root / REPORT).read_text(encoding='utf-8').replace('| TAG-02 | 25 |', '| TAG-02 | 99 |')
        (self.root / REPORT).write_text('My prose.\n\n' + broken, encoding='utf-8')
        code, out = self.prepare()
        self.assertEqual((code, out['class']), (2, 'report-exists'))
        self.assertTrue(out['verify_problems'])
        self.assertEqual((self.root / REPORT).read_text(encoding='utf-8'), 'My prose.\n\n' + broken)
        code, out = self.prepare(rebuild=True)
        self.assertEqual((code, out['report_state']['state']), (0, 'rebuilt'), out)
        self.assertEqual((self.root / out['report_state']['backup']).read_text(encoding='utf-8'),
                         'My prose.\n\n' + broken)

    def test_a_recorded_report_is_never_rebuilt(self):
        self.arrive('000001')
        self.prepare()
        ledger.record_report(self.root, 'PO-OP2-731', REPORT)
        (self.root / REPORT).write_text('changed by hand\n', encoding='utf-8')
        code, out = self.prepare(rebuild=True)
        self.assertEqual((code, out['class']), (2, 'report-recorded'))
        self.assertEqual((self.root / REPORT).read_text(encoding='utf-8'), 'changed by hand\n')

    def test_po_format_unlike_the_generator_comes_from_labelled_fields(self):
        for po, shipment in (('PO-1', 'SH-1'), ('po4471_b', 'ship 9 / dock 2')):
            with self.subTest(po=po):
                self.tearDown()
                self.setUp()
                records = self.root / 'records' / desk.norm_id(po)
                records.mkdir(parents=True)
                (records / 'purchase-order.csv').write_text('sku,ordered_units\nA1,10\nB2,5\n', encoding='utf-8')
                (records / 'dock-count.csv').write_text('sku,counted_units\nA1,10\nB2,4\n', encoding='utf-8')
                text = (f'# Work order 000001\n\nWork requested: Yes.\n\n- **Purchase order:** {po}\n'
                        f'- **Shipment:** {shipment}\n\nDesk drop: the result goes to the output folder.\n\n'
                        'END OF ORDER\n')
                self.arrive('000001', slip=b'item,qty\nA1,10\nB2,5\n', text=text)
                code, out = self.prepare()
                self.assertEqual((code, out['po'], out['shipment']), (0, desk.norm_id(po), desk.norm_id(shipment)), out)
                self.assertEqual(out['report'], f'output/receiving-report-{desk.norm_id(po)}.md')
                self.assertEqual(list(out['reconcile']['flagged']), ['B2'])
                self.add_prose(out['report'])
                code, done = self.finish()
                self.assertEqual((code, done['class']), (0, 'done'), done)

    def test_a_po_that_cannot_name_a_file_needs_judgment(self):
        """reconcile.py's Sources lines take no spaces, so such a PO could never verify: stop before registering."""
        for po in ('PO 4471/B', 'PO 4471'):
            with self.subTest(po=po):
                self.tearDown()
                self.setUp()
                text = (f'# Work order 000001\n\nWork requested: Yes.\n\n- **Purchase order:** {po}\n'
                        '- **Shipment:** SH-1\n\nEND OF ORDER\n')
                self.arrive('000001', slip=b'item,qty\nA1,10\n', text=text)
                code, out = self.prepare()
                self.assertEqual((code, out['class']), (3, 'needs-judgment'), out)
                self.assertFalse((self.root / 'output' / 'receiving-ledger.json').exists())

    def test_order_and_slip_disagreeing_on_the_po_needs_judgment(self):
        text = ('# Work order 000001\n\nWork requested: Yes.\n\n- **Purchase order:** PO-OTHER-1\n\n'
                'END OF ORDER\n')
        self.arrive('000001', text=text)
        code, out = self.prepare()
        self.assertEqual((code, out['class']), (3, 'needs-judgment'))
        self.assertIn('purchase order differs', out['needs_judgment'][0])
        self.assertFalse((self.root / 'output' / 'receiving-ledger.json').exists())

    def test_sender_record_mismatch_needs_judgment_and_registers_nothing(self):
        self.arrive('000001', email=True)
        self.sender_record('000001', sender='someone-else@example.test.invalid')
        code, out = self.prepare()
        self.assertEqual((code, out['class']), (3, 'needs-judgment'))
        self.assertIn('sender record mismatch', out['needs_judgment'][0])
        self.assertFalse((self.root / 'output' / 'receiving-ledger.json').exists())

    def test_reply_to_in_the_record_is_flagged(self):
        self.arrive('000001', email=True)
        self.sender_record('000001', reply_to='elsewhere@example.test.invalid')
        code, out = self.prepare()
        self.assertEqual(code, 3)
        self.assertIn('reply_to', out['needs_judgment'][0])
        self.assertTrue((self.root / REPORT).is_file())


class FinishTest(OrderStepCase):
    def setUp(self):
        super().setUp()
        self.arrive('000001', email=True)
        code, out = self.prepare()
        self.assertEqual((code, out['route']), (0, 'email'), out)
        self.add_prose()

    def test_email_happy_path_sends_once_to_the_sender_record(self):
        self.arrive('000002', archive=True, slip=(CASE / 'desk-drop' / 'packing-slip.csv').read_bytes())
        code, out = self.finish()
        self.assertEqual((code, out['class'], out['reply_state']), (0, 'done', 'sent'), out)
        (message,) = self.smtp.messages
        parsed = message_from_bytes(message['data'], policy=policy.default)
        self.assertEqual((parsed['To'], parsed['In-Reply-To']), (SENDER, ORIGINAL_ID))
        self.assertEqual(out['evidence'], [REPORT, 'output/replies/000001.eml', 'output/receiving-ledger.json'])
        self.assertEqual(out['next_order'], '000002')
        self.assertIsNone(self.status()['current_task'])

    def test_finish_twice_never_sends_twice(self):
        self.assertEqual(self.finish()[0], 0)
        code, out = self.finish()
        self.assertEqual((code, out['class'], out['closed']), (2, 'not-current', True))
        self.assertEqual(len(self.smtp.messages), 1)

    def test_an_unproven_send_stops_without_closing_and_is_never_resent(self):
        empty = lambda path: b'{"messages": [], "total": 0}'      # Mailpit shows nothing yet
        code, out = self.finish(get=empty)
        self.assertEqual((code, out['class'], out['reply_state']), (3, 'reply-uncertain', 'accepted'), out)
        self.assertEqual(self.status()['current_task']['order'], 'work-orders/000001/order.md')
        code, out = self.finish(get=empty)
        self.assertEqual((out['send']['status'], code), ('not-sent-again', 3))
        self.assertEqual(len(self.smtp.messages), 1)
        code, out = self.finish()                                   # Mailpit now shows the one copy
        self.assertEqual((code, out['reply_state']), (0, 'sent'), out)
        self.assertEqual(len(self.smtp.messages), 1)

    def test_an_uncertain_send_is_not_resent(self):
        def broken(*args):
            raise TimeoutError('connection dropped mid-send')
        code, out = self.finish(transport=broken)
        self.assertEqual((code, out['send']['status'], out['reply_state']), (3, 'uncertain', 'pending'), out)
        code, out = self.finish()
        self.assertEqual((code, out['send']['status']), (3, 'not-sent-again'))
        self.assertEqual(self.smtp.connections, 0)
        self.assertEqual(self.status()['current_task']['state'], 'open')

    def test_a_refused_earlier_attempt_is_not_retried_here(self):
        stored = ledger.load(self.root)
        entry = ledger.find(stored, '000001')[1]
        entry['reply'].update(state='not-sent', reply_message_id='<x@ourshop.test.invalid>')
        ledger.save(self.root, stored)
        code, out = self.finish()
        self.assertEqual((code, out['send']['status']), (3, 'not-sent-again'))
        self.assertEqual(self.smtp.connections, 0)

    def test_reply_goes_only_to_the_sender_record_from(self):
        """The ledger recipient comes from the sender record; if the record later names someone else, nothing goes."""
        self.sender_record('000001', sender='changed@example.test.invalid')
        code, out = self.finish()
        self.assertEqual((code, out['class']), (2, 'send-refused'))
        self.assertEqual(self.smtp.connections, 0)
        self.assertEqual(self.reply_state()['state'], 'none')

    def test_a_report_that_does_not_verify_stops_before_any_send(self):
        path = self.root / REPORT
        path.write_text(path.read_text(encoding='utf-8').replace('| TAG-02 | 25 |', '| TAG-02 | 99 |'),
                        encoding='utf-8')
        code, out = self.finish()
        self.assertEqual((code, out['class']), (3, 'report-problems'))
        self.assertTrue(out['verify'])
        self.assertEqual(self.smtp.connections, 0)

    def test_finish_refuses_an_order_that_is_not_the_current_task(self):
        self.arrive('000002', slip=(CASE / 'desk-drop' / 'packing-slip.csv').read_bytes())
        code, out = self.finish('000002')
        self.assertEqual((code, out['class']), (2, 'not-current'))
        self.assertEqual(self.smtp.connections, 0)


if __name__ == '__main__':
    unittest.main()
