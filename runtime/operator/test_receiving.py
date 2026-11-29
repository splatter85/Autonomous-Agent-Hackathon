"""Prompt 3 receiving skills: helper behaviour on synthetic desks, and the skill menu's source contract.

No model, no network beyond a loopback fake SMTP server started by the test itself. On Windows set
TMPDIR (for example C:/Users/<you>/AppData/Local/Temp) first; disposable desks are created there.
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from email import message_from_bytes, policy
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECEIVING = ROOT / 'receiving'
CASE = ROOT.parents[1] / 'checks/operator/quote-case'
PROMPT = ROOT.parents[1] / 'setup/PROMPT_03_BUILD_SKILLS_V0_10.md'
sys.path.insert(0, str(RECEIVING))

import desk  # noqa: E402
import ledger  # noqa: E402
import reconcile  # noqa: E402
import reply  # noqa: E402

SENDER = 'fixture-supplier@example.test.invalid'
DESK_ADDRESS = 'receiving@ourshop.test.invalid'
ORIGINAL_ID = '<op3-slip-1@example.test.invalid>'


class FakeSMTP:
    """A loopback SMTP sink that records each accepted message, enough for smtplib."""

    def __init__(self):
        self.messages, self.connections = [], 0
        self.sock = socket.socket()
        self.sock.bind(('127.0.0.1', 0))
        self.sock.listen()
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        while not self.stopped.is_set():
            try:
                conn, _ = self.sock.accept()
            except (socket.timeout, OSError):
                continue
            self.connections += 1
            with conn:
                conn.settimeout(5)
                stream = conn.makefile('rb')
                conn.sendall(b'220 fake\r\n')
                envelope = {'rcpt': []}
                for line in stream:
                    verb = line[:4].upper()
                    if verb == b'MAIL':
                        envelope = {'from': line, 'rcpt': []}
                    elif verb == b'RCPT':
                        envelope['rcpt'].append(line)
                    if verb == b'DATA':
                        conn.sendall(b'354 go\r\n')
                        data = []
                        for body in stream:
                            if body == b'.\r\n':
                                break
                            data.append(body[1:] if body.startswith(b'..') else body)
                        self.messages.append(dict(envelope, data=b''.join(data)))
                        conn.sendall(b'250 queued\r\n')
                    elif verb == b'QUIT':
                        conn.sendall(b'221 bye\r\n')
                        break
                    else:
                        conn.sendall(b'250 ok\r\n')

    def close(self):
        self.stopped.set()
        self.thread.join(2)
        self.sock.close()


class DeskCase(unittest.TestCase):
    def setUp(self):
        scratch = Path(os.environ.get('TMPDIR') or tempfile.gettempdir()).resolve()
        self.assertFalse(scratch.is_relative_to(ROOT.parents[1]), 'TMPDIR must be outside the checkout')
        self._tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.root = Path(self._tmp.name).resolve()
        for name in ('inbox', 'originals', 'desk-drop', 'work-orders', 'output', 'review-pile'):
            (self.root / name).mkdir()
        records = self.root / 'records' / 'PO-OP2-731'
        records.mkdir(parents=True)
        for name in ('purchase-order.csv', 'dock-count.csv'):
            shutil.copyfile(CASE / 'owner-records' / name, records / name)

    def tearDown(self):
        self._tmp.cleanup()

    def order(self, number: str, slip: bytes | None = None, *, email: bool = False,
              message_id: str = ORIGINAL_ID, complete: bool = True) -> str:
        folder = self.root / 'work-orders' / number
        folder.mkdir(parents=True)
        (folder / 'packing-slip.csv').write_bytes(
            slip if slip is not None else (CASE / 'desk-drop' / 'packing-slip.csv').read_bytes())
        where = (f'Reply to the From address {SENDER} in the same thread (Message-ID {message_id}).'
                 if email else 'Desk drop: the result goes to output/receiving-report-PO-OP2-731.md.')
        text = f'# Work order {number}\n\nWork requested: Yes.\n\n{where}\n'
        (folder / 'order.md').write_text(text + ('\nEND OF ORDER\n' if complete else ''), encoding='utf-8')
        return f'work-orders/{number}/packing-slip.csv'

    def register(self, number: str, slip_path: str, *, email: bool = False, **extra) -> dict:
        args = dict(order=number, slip=slip_path, po='PO-OP2-731', shipment='SH-OP2-731',
                    route='email' if email else 'desk-drop')
        if email:
            args.update(sender=SENDER, message_id=ORIGINAL_ID, subject='Shipment SH-OP2-731')
        args.update(extra)
        return ledger.register(self.root, **args)

    def reconcile(self, **extra) -> dict:
        args = dict(po='PO-OP2-731', purchase_order='records/PO-OP2-731/purchase-order.csv',
                    dock_count='records/PO-OP2-731/dock-count.csv')
        args.update(extra or {'from_ledger': True})
        return reconcile.reconcile(self.root, **args)


def by_sku(result: dict) -> dict:
    return {line['sku']: line for line in result['lines']}


class ReconcileTest(DeskCase):
    def test_fixture_case_separates_paperwork_and_physical_differences(self):
        self.register('000001', self.order('000001'))
        lines = by_sku(self.reconcile())
        self.assertEqual(lines['TAG-02']['slip_vs_po']['text'], 'short-shipped by 1')
        self.assertIsNone(lines['TAG-02']['dock_vs_slip'])
        self.assertEqual(lines['TRAY-10']['dock_vs_slip']['text'], 'dock short of slip by 2')
        self.assertIsNone(lines['TRAY-10']['slip_vs_po'])
        self.assertEqual(lines['STRAP-03']['slip_vs_po']['text'], 'short-shipped by 3')
        self.assertEqual(lines['STRAP-03']['dock_vs_slip']['text'], 'dock over slip by 3')
        self.assertIsNone(lines['STRAP-03']['dock_vs_po'])
        self.assertEqual(lines['TRAY-10']['counted'], 28)  # the wrapped, quoted scanner labels parsed

    def test_flags_over_short_and_wrong_item_lines(self):
        slip = (b'purchase_order,shipment,sku,shipped_units\r\n'
                b'PO-OP2-731,SH-OP2-731,TAG-02,27\r\n'      # over: 27 shipped, 25 ordered
                b'PO-OP2-731,SH-OP2-731,TRAY-10,30\r\n'
                b'PO-OP2-731,SH-OP2-731,STRAP-03,5\r\n'     # short: 5 shipped, 8 ordered
                b'PO-OP2-731,SH-OP2-731,BOLT-99,4\r\n')     # wrong item: not on the PO
        self.register('000001', self.order('000001', slip))
        lines = by_sku(self.reconcile())
        self.assertEqual((lines['TAG-02']['slip_vs_po']['flag'], lines['TAG-02']['slip_vs_po']['by']), ('over', 2))
        self.assertEqual((lines['STRAP-03']['slip_vs_po']['flag'], lines['STRAP-03']['slip_vs_po']['by']),
                         ('short', 3))
        self.assertEqual(lines['BOLT-99']['slip_vs_po']['flag'], 'wrong-item')
        self.assertEqual(lines['BOLT-99']['dock_vs_slip']['text'], 'dock short of slip by 4')
        self.assertIn('BOLT-99', self.reconcile()['flagged'])

    def test_unreadable_quantity_is_flagged_not_invented(self):
        slip = b'sku,shipped_units\nTAG-02,24\nTRAY-10,thirty\nSTRAP-03,5\n'
        self.register('000001', self.order('000001', slip))
        result = self.reconcile()
        self.assertEqual(by_sku(result)['TRAY-10']['slip_vs_po']['flag'], 'unreadable')
        self.assertTrue(any('thirty' in issue for issue in result['issues']))

    def test_markdown_table_slip_and_report_verification(self):
        slip = (b'Packing slip\n\n| SKU | Quantity |\n| --- | ---: |\n| TAG-02 | 24 |\n'
                b'| TRAY-10 | 30 |\n| STRAP-03 | 5 |\n')
        folder = self.root / 'work-orders' / '000001'
        self.order('000001')
        (folder / 'slip.md').write_bytes(slip)
        self.register('000001', 'work-orders/000001/slip.md')
        result = self.reconcile()
        self.assertEqual(result['flagged'], ['STRAP-03', 'TAG-02', 'TRAY-10'])
        report = self.root / 'output' / 'receiving-report-PO-OP2-731.md'
        report.write_text('# PO-OP2-731 / SH-OP2-731 (order 000001)\n\nTAG-02 and TRAY-10 differ.\n',
                          encoding='utf-8')
        self.assertEqual(reconcile.verify_report(self.root, result, 'output/receiving-report-PO-OP2-731.md'),
                         ['report does not mention STRAP-03'])

    def test_cli_runs_on_the_actual_fixture_case(self):
        self.register('000001', self.order('000001'))
        run = subprocess.run([sys.executable, '-B', str(RECEIVING / 'reconcile.py'), '--root', str(self.root),
                              '--po', 'PO-OP2-731', '--purchase-order', 'records/PO-OP2-731/purchase-order.csv',
                              '--dock-count', 'records/PO-OP2-731/dock-count.csv', '--from-ledger',
                              '--out', 'output/differences-PO-OP2-731.md'], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        written = (self.root / 'output' / 'differences-PO-OP2-731.md').read_text(encoding='utf-8')
        self.assertIn('| TRAY-10 | 30 | 30 | 28 | matches | dock short of slip by 2 | short-received by 2 |',
                      written)


class LedgerTest(DeskCase):
    def test_exact_duplicate_produces_no_new_work_or_reply(self):
        first = self.register('000001', self.order('000001', email=True), email=True)
        self.assertEqual((first['status'], first['work'], first['reply']), ('new', True, 'send'))
        # Same lines through the other route, with different line endings: still the same information.
        lf = (CASE / 'desk-drop' / 'packing-slip.csv').read_bytes().replace(b'\r\n', b'\n')
        again = self.register('000002', self.order('000002', lf))
        self.assertEqual((again['status'], again['duplicate_of'], again['work'], again['reply']),
                         ('duplicate', '000001', False, 'none'))
        self.assertEqual(again['current'], '000001')
        third = self.register('000003', self.order('000003', email=True), email=True)
        self.assertEqual((third['status'], third['reply']), ('duplicate', 'none'))
        with self.assertRaisesRegex(desk.DeskError, 'duplicate of order 000001'):
            reply.send(self.root, order='000003', to=SENDER, from_address=DESK_ADDRESS,
                       body_file='work-orders/000003/order.md', smtp_host='127.0.0.1', smtp_port=1025,
                       transport=lambda *a: self.fail('no reply for a duplicate'))
        self.assertEqual(len(ledger.current(self.root, 'PO-OP2-731')), 1)

    def test_repeat_registration_of_the_same_order_is_a_no_op(self):
        path = self.order('000001')
        self.register('000001', path)
        before = (self.root / desk.LEDGER).read_bytes()
        self.assertEqual(self.register('000001', path)['status'], 'already-registered')
        self.assertEqual((self.root / desk.LEDGER).read_bytes(), before)

    def test_revision_supersedes_without_double_counting(self):
        self.register('000001', self.order('000001'))
        report = 'output/receiving-report-PO-OP2-731.md'
        (self.root / report).write_text(reconcile.markdown(self.reconcile()), encoding='utf-8')
        self.assertEqual(reconcile.verify_report(self.root, self.reconcile(), report), [])
        revised = (b'purchase_order,shipment,sku,shipped_units\r\nPO-OP2-731,SH-OP2-731,TAG-02,25\r\n'
                   b'PO-OP2-731,SH-OP2-731,TRAY-10,28\r\nPO-OP2-731,SH-OP2-731,STRAP-03,8\r\n')
        result = self.register('000002', self.order('000002', revised))
        self.assertEqual((result['status'], result['supersedes'], result['current'], result['work']),
                         ('revision', '000001', '000002', True))
        lines = by_sku(self.reconcile())
        self.assertEqual({k: v['shipped'] for k, v in lines.items()}, {'TAG-02': 25, 'TRAY-10': 28, 'STRAP-03': 8})
        self.assertEqual(self.reconcile()['flagged'], ['TAG-02', 'TRAY-10'])  # dock 24 vs 25; 28 vs PO 30
        self.assertEqual(ledger.current(self.root, 'PO-OP2-731')[0]['superseded'], ['000001'])
        # The report written before the revision no longer verifies until it is rewritten.
        self.assertEqual(reconcile.verify_report(self.root, self.reconcile(), report),
                         ['report does not mention 000002'])
        with self.assertRaisesRegex(desk.DeskError, 'counted twice'):
            self.reconcile(slips=['SH-OP2-731=work-orders/000001/packing-slip.csv',
                                  'SH-OP2-731=work-orders/000002/packing-slip.csv'])

    def test_older_information_arriving_late_does_not_replace_the_current_slip(self):
        newer = b'sku,shipped_units\nTAG-02,25\nTRAY-10,30\nSTRAP-03,8\n'
        self.order('000001')
        self.register('000002', self.order('000002', newer))
        late = self.register('000001', 'work-orders/000001/packing-slip.csv')
        self.assertEqual((late['status'], late['current'], late['work']), ('stale', '000002', False))

    def test_registration_checks_the_order(self):
        path = self.order('000001', complete=False)
        with self.assertRaisesRegex(desk.DeskError, 'incomplete'):
            self.register('000001', path)
        path = self.order('000002', email=True)
        with self.assertRaisesRegex(desk.DeskError, 'does not appear'):
            self.register('000002', path, email=True, sender='someone-else@example.test.invalid')
        with self.assertRaisesRegex(desk.DeskError, 'no sender'):
            self.register('000002', path, sender=SENDER)
        with self.assertRaisesRegex(desk.DeskError, 'no lines for PO-OTHER'):
            self.register('000002', path, email=True, po='PO-OTHER')


class PathGuardTest(DeskCase):
    def test_outside_material_and_outside_paths_are_refused(self):
        (self.root / 'inbox' / 'slip.csv').write_text('sku,qty\nA,1\n')
        for path in ('inbox/slip.csv', 'originals/000001/x.csv', 'desk-drop/A.ready/ticket.md',
                     'Inbox/slip.csv', 'output/../inbox/slip.csv', str(self.root.parent / 'x.csv'), '.'):
            with self.subTest(path=path), self.assertRaises(desk.DeskError):
                desk.inside(self.root, path)
        with self.assertRaisesRegex(desk.DeskError, 'output folder'):
            desk.inside(self.root, 'records/PO-OP2-731/dock-count.csv', write=True)
        with self.assertRaises(desk.DeskError):
            self.register('000001', 'inbox/slip.csv')


class ReplyTest(DeskCase):
    def setUp(self):
        super().setUp()
        self.register('000001', self.order('000001', email=True), email=True)
        (self.root / 'output' / 'body.txt').write_text('Receiving report attached in the desk output.\n')
        self.smtp = FakeSMTP()
        self.addCleanup(self.smtp.close)

    def send(self, **extra):
        args = dict(order='000001', to=SENDER, from_address=DESK_ADDRESS, body_file='output/body.txt',
                    smtp_host='127.0.0.1', smtp_port=self.smtp.port)
        args.update(extra)
        return reply.send(self.root, **args)

    def test_reply_goes_to_the_original_sender_in_the_same_thread_once(self):
        sent = self.send()
        self.assertEqual(sent['status'], 'sent')
        (message,) = self.smtp.messages
        parsed = message_from_bytes(message['data'], policy=policy.default)
        self.assertEqual((parsed['To'], parsed['In-Reply-To'], parsed['References']), (SENDER, ORIGINAL_ID, ORIGINAL_ID))
        self.assertEqual(parsed['Subject'], 'Re: Shipment SH-OP2-731')
        self.assertEqual([line.upper() for line in message['rcpt']], [f'RCPT TO:<{SENDER}>\r\n'.upper().encode()])
        self.assertTrue((self.root / sent['copy']).is_file())
        self.assertEqual(self.send()['status'], 'already-sent')
        self.assertEqual(len(self.smtp.messages), 1)

    def test_refuses_any_address_other_than_the_original_sender(self):
        for other in ('other@example.test.invalid', 'buyer@gmail.com',
                      f'{SENDER}\r\nBcc: x@example.test.invalid'):
            with self.subTest(to=other), self.assertRaises(desk.DeskError):
                self.send(to=other)
        with self.assertRaisesRegex(desk.DeskError, 'sandbox'):
            self.send(from_address='desk@ourshop.com')
        self.assertEqual((self.smtp.connections, self.smtp.messages), (0, []))

    def test_refuses_non_loopback_smtp(self):
        for host in ('smtp.example.com', '10.0.0.5', '192.168.1.20', '0.0.0.0', 'mailpit'):
            with self.subTest(host=host), self.assertRaisesRegex(desk.DeskError, 'loopback'):
                self.send(smtp_host=host, transport=lambda *a: self.fail('must not connect'))
        self.assertEqual(self.send(smtp_host='::1', transport=lambda *a: None)['status'], 'sent')

    def test_desk_drop_orders_produce_no_reply(self):
        result = self.register('000002', self.order('000002', b'sku,shipped_units\nTAG-02,9\n'),
                               shipment='SH-OP2-732')
        self.assertEqual((result['route'], result['work'], result['reply']), ('desk-drop', True, 'none'))
        with self.assertRaisesRegex(desk.DeskError, 'desk drop'):
            self.send(order='000002', transport=lambda *a: self.fail('no reply for a desk drop'))
        self.assertEqual(self.smtp.messages, [])

    def test_unknown_outcome_holds_until_checked_at_the_destination(self):
        def broken(*_):
            raise TimeoutError('connection dropped after DATA')
        with self.assertRaises(reply.Uncertain):
            self.send(transport=broken)
        with self.assertRaises(reply.Uncertain):
            self.send()
        self.assertEqual(self.smtp.messages, [])
        reply_id = ledger.find(ledger.load(self.root), '000001')[1]['reply']['reply_message_id']

        class Page:
            def __init__(self, rows):
                self.body = json.dumps({'messages': rows, 'total': len(rows)}).encode()

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self):
                return self.body

        with self.assertRaisesRegex(desk.DeskError, 'loopback'):
            reply.check(self.root, order='000001', mailpit='http://mail.example.com:8025')
        missing = reply.check(self.root, order='000001', mailpit='http://127.0.0.1:8025',
                              opener=lambda *a, **k: Page([{'MessageID': 'other@x'}]))
        self.assertEqual((missing['found'], missing['state']), (0, 'pending'))
        found = reply.check(self.root, order='000001', mailpit='http://127.0.0.1:8025',
                            opener=lambda *a, **k: Page([{'MessageID': reply_id.strip('<>')}]))
        self.assertEqual((found['found'], found['state']), (1, 'sent'))
        self.assertEqual(self.send()['status'], 'already-sent')

    def test_not_found_pending_reply_can_be_settled_and_sent_once(self):
        with self.assertRaises(reply.Uncertain):
            self.send(transport=lambda *a: (_ for _ in ()).throw(TimeoutError('lost')))
        reply.settle_not_sent(self.root, order='000001')
        self.assertEqual(self.send()['status'], 'sent')
        self.assertEqual(len(self.smtp.messages), 1)


class SkillSourceTest(unittest.TestCase):
    SKILLS = ('MATCH_SHIPMENT.md', 'RECONCILE_AND_REPORT.md', 'DELIVER_RESULT.md')

    def test_domain_section_opens_with_the_owner_paragraph(self):
        prefix = '**Why these skills exist.**'
        (expected,) = [line[2:] for line in PROMPT.read_text(encoding='utf-8').splitlines()
                       if line.startswith('> ' + prefix)]
        menu = (ROOT / 'SKILLS.md').read_text(encoding='utf-8').splitlines()
        heading = next(i for i, line in enumerate(menu) if line.startswith('## Receiving'))
        self.assertEqual(next(line for line in menu[heading + 1:] if line.strip()), expected)

    def test_menu_links_every_receiving_skill_and_their_links_resolve(self):
        menu = (ROOT / 'SKILLS.md').read_text(encoding='utf-8')
        for name in self.SKILLS:
            with self.subTest(skill=name):
                self.assertIn(f'(receiving/{name})', menu)
                text = (RECEIVING / name).read_text(encoding='utf-8')
                for heading in ('Purpose', 'When to use', 'Inputs and outputs', 'Needs', 'Procedure',
                                'Verify', 'If something fails'):
                    self.assertRegex(text, rf'(?m)^## {heading}')
                for link in re.findall(r'\]\(([^)#]+)\)', text):
                    self.assertTrue((RECEIVING / link).resolve().is_file(), link)


if __name__ == '__main__':
    unittest.main()
