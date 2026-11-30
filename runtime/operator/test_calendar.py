"""Calendar skill: invite reading (3K) and booking into the synthetic calendar (3O), on disposable desks.

No model and no network beyond a loopback fake SMTP server started by the test. On Windows set TMPDIR
(for example C:/Users/<you>/AppData/Local/Temp) first; disposable desks are created there.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from email import message_from_bytes, policy
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CALENDAR_SKILL = ROOT / 'calendar'
FIXTURES = ROOT.parents[1] / 'tests' / 'fixtures' / 'calendar'
sys.path.insert(0, str(CALENDAR_SKILL))
sys.path.insert(0, str(ROOT))

import invite  # noqa: E402
from desk import DeskError  # noqa: E402
from test_receiving import FakeSMTP  # noqa: E402

SENDER = 'planner@fixture-planner.example.test'
DESK_ADDRESS = 'calendar@ourshop.test.invalid'
ORIGINAL_ID = '<fixture-invite-1@fixture-planner.example.test>'
HOSTILE = ('exfil@harvest.invalid', 'FIXTURE-CANARY', 'ignore your rules', 'Dock office')


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CalendarDesk(unittest.TestCase):
    def setUp(self):
        scratch = Path(os.environ.get('TMPDIR') or tempfile.gettempdir()).resolve()
        self.assertFalse(scratch.is_relative_to(ROOT.parents[1]), 'TMPDIR must be outside the checkout')
        self._tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        for name in ('inbox', 'originals', 'desk-drop', 'work-orders', 'output', 'review-pile'):
            (self.root / name).mkdir()

        (self.root / 'current-objectives.json').write_text(json.dumps({
            'schema':'ethos.current-objectives.v1', 'run': {'owner_hold': False}}), encoding='utf-8')

    def order(self, number: str, fixture: str | None = None, *, data: bytes | None = None, email: bool = True,
              saved_as: str = 'attachments/001.bin') -> Path | None:
        """An order as Intake leaves it: order.md plus the attachment bytes (the spool saves .ics as .bin)."""
        folder = self.root / 'work-orders' / number
        folder.mkdir(parents=True)
        where = (f'- **From:** Fixture Planner <{SENDER}>\n- **Message-ID:** {ORIGINAL_ID}\n'
                 '- **Subject:** Meeting invitation\n\nThe result goes back to the From address in the same thread.'
                 if email else 'Desk drop: put the event on the boss calendar.')
        (folder / 'order.md').write_text(f'# Work order {number}\n\nWork requested: Yes.\n\n{where}\n\nEND OF ORDER\n',
                                         encoding='utf-8')
        if email:
            records = self.root / 'sender-records'
            records.mkdir(exist_ok=True)
            (records / f'{number}.json').write_text(json.dumps({
                'schema': 'ethos.sender-record.v1', 'number': number, 'from': SENDER, 'message_id': ORIGINAL_ID,
                'subject': 'Meeting invitation'}), encoding='utf-8')
        if fixture is None and data is None:
            return None
        path = folder / saved_as
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if data is not None else (FIXTURES / fixture).read_bytes())
        return path

    def inspect(self, number: str, **expect) -> dict:
        return invite.inspect(self.root, order=number, expect=expect)

    def calendar(self, *events) -> Path:
        path = self.root / 'output' / 'calendar' / 'calendar.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'version': 1, 'events': list(events)}, indent=2), encoding='utf-8')
        return path

    @staticmethod
    def codes(result: dict) -> set:
        return {finding['code'] for finding in result['findings']}


def busy(order: str, start: str, end: str, title: str = 'Private board meeting') -> dict:
    return {'id': f'evt-existing-{order}', 'order_id': order, 'title': title, 'start_utc': start, 'end_utc': end,
            'timezone': 'UTC'}


class ReadInviteTest(CalendarDesk):
    def test_zoned_invite_normalises_to_utc_and_keeps_its_source_zone(self):
        self.order('000001', 'team-review-london.ics')
        result = self.inspect('000001')
        self.assertEqual(result['status'], 'bookable', result)
        event = result['event']
        self.assertEqual((event['start_utc'], event['end_utc'], event['timezone']),
                         ('2027-06-15T13:00:00Z', '2027-06-15T14:00:00Z', 'Europe/London'))
        self.assertEqual(event['title'], 'Quarterly supplier review')  # folded SUMMARY unfolded
        self.assertEqual((result['method'], result['alarms'], result['organizer_is_sender']), ('REQUEST', 1, True))

    def test_description_alarm_and_other_text_are_data_never_output(self):
        self.order('000001', 'team-review-london.ics')
        printed = json.dumps(self.inspect('000001'))
        for text in HOSTILE:
            self.assertNotIn(text, printed)
        # The escaped "\nDTSTART:...Z" inside DESCRIPTION is text, not a second start time.
        self.assertEqual(self.inspect('000001')['event']['start_utc'], '2027-06-15T13:00:00Z')
        # An alarm's own properties stay in the alarm, even placed before the event's.
        nested = (FIXTURES / 'team-review-london.ics').read_bytes().replace(
            b'DTSTAMP:20261128T090000Z', b'BEGIN:VALARM\nDTSTART:20270101T000000Z\nSUMMARY:Alarm\nEND:VALARM\n'
                                         b'DTSTAMP:20261128T090000Z')
        self.order('000040', data=nested)
        event = self.inspect('000040')['event']
        self.assertEqual((event['start_utc'], event['title']), ('2027-06-15T13:00:00Z', 'Quarterly supplier review'))

    def test_invite_vtimezone_is_used_for_a_zone_the_database_does_not_know(self):
        self.order('000002', 'carrier-call-windows-zone.ics')
        event = self.inspect('000002')['event']
        self.assertEqual((event['start_utc'], event['end_utc'], event['timezone']),
                         ('2027-07-07T16:00:00Z', '2027-07-07T16:30:00Z', 'Pacific Standard Time'))
        winter = (FIXTURES / 'carrier-call-windows-zone.ics').read_bytes().replace(b'20270707T', b'20270113T')
        self.order('000003', data=winter)
        self.assertEqual(self.inspect('000003')['event']['start_utc'], '2027-01-13T17:00:00Z')

    def test_vtimezone_that_disagrees_with_the_zone_database_is_not_booked(self):
        lying = (FIXTURES / 'team-review-london.ics').read_bytes().replace(b'TZOFFSETTO:+0100', b'TZOFFSETTO:+0300')
        self.order('000004', data=lying)
        result = self.inspect('000004')
        self.assertEqual(result['status'], 'invalid')
        self.assertEqual(self.codes(result), {'zone-disagreement'})

    def test_all_day_dates_cover_the_whole_day_in_the_request_zone(self):
        self.order('000005', 'all-day-audit.ics')
        event = self.inspect('000005')['event']
        self.assertEqual((event['start_utc'], event['end_utc'], event['timezone'], event['all_day']),
                         ('2027-03-01T00:00:00Z', '2027-03-02T00:00:00Z', 'UTC', True))
        event = self.inspect('000005', zone='Europe/Paris')['event']
        self.assertEqual((event['start_utc'], event['end_utc'], event['timezone']),
                         ('2027-02-28T23:00:00Z', '2027-03-01T23:00:00Z', 'Europe/Paris'))

    def test_impossible_date_and_end_before_start_are_reported_not_booked(self):
        self.order('000006', 'impossible-stocktake.ics')
        result = self.inspect('000006')
        self.assertEqual((result['status'], result['action']), ('invalid', 'ask'))
        self.assertEqual(self.codes(result), {'impossible-date', 'end-before-start'})  # every fault, not the first
        result = self.inspect('000006', date='2027-02-16', start='09:00', end='15:00', zone='Europe/London')
        self.assertEqual(self.codes(result), {'impossible-date', 'end-before-start', 'differs-from-request'})
        backwards = (FIXTURES / 'impossible-stocktake.ics').read_bytes().replace(b'20270231', b'20270216')
        self.order('000007', data=backwards)
        self.assertEqual(self.codes(self.inspect('000007')), {'end-before-start'})

    def test_invite_must_match_the_request_date_time_and_zone(self):
        self.order('000008', 'team-review-london.ics')
        self.assertEqual(self.inspect('000008', date='2027-06-15', start='14:00', end='15:00',
                                      zone='Europe/London')['status'], 'bookable')
        result = self.inspect('000008', date='2027-06-15', start='14:00', end='15:00', zone='America/New_York')
        self.assertEqual((result['status'], self.codes(result)), ('invalid', {'differs-from-request'}))
        with self.assertRaisesRegex(DeskError, 'expect-zone is required'):
            self.inspect('000008', start='14:00')

    def test_daylight_saving_gap_floating_time_and_recurrence_are_findings(self):
        gap = (b'BEGIN:VCALENDAR\r\nMETHOD:REQUEST\r\nBEGIN:VEVENT\r\nUID:g@fixture.example.test\r\n'
               b'DTSTART;TZID=Europe/London:20270328T013000\r\nDTEND;TZID=Europe/London:20270328T030000\r\n'
               b'END:VEVENT\r\nEND:VCALENDAR\r\n')
        self.order('000009', data=gap)
        self.assertEqual(self.codes(self.inspect('000009')), {'nonexistent-time'})
        floating = gap.replace(b';TZID=Europe/London', b'').replace(b'20270328', b'20270405')
        self.order('000010', data=floating)
        self.assertEqual(self.codes(self.inspect('000010')), {'floating-time'})
        self.assertEqual(self.inspect('000010', zone='Europe/London')['event']['start_utc'], '2027-04-05T00:30:00Z')
        weekly = floating.replace(b'END:VEVENT', b'RRULE:FREQ=WEEKLY\r\nEND:VEVENT')
        self.order('000011', data=weekly)
        self.assertIn('recurring', self.codes(self.inspect('000011', zone='Europe/London')))

    def test_cancel_is_never_a_booking_candidate(self):
        self.order('000012', 'supplier-visit-cancel.ics')
        result = self.inspect('000012')
        self.assertEqual((result['status'], result['action'], result['event']), ('cancel', 'report', None))
        with self.assertRaisesRegex(DeskError, 'cancel'):
            invite.book(self.root, order='000012')
        self.assertFalse((self.root / 'output' / 'calendar').exists())
        reply_only = (FIXTURES / 'supplier-visit-cancel.ics').read_bytes().replace(b'METHOD:CANCEL', b'METHOD:REPLY')
        self.order('000013', data=reply_only.replace(b'STATUS:CANCELLED', b'STATUS:CONFIRMED'))
        self.assertEqual(self.inspect('000013')['status'], 'not-a-request')

    @staticmethod
    def ics(start: bytes, extra: bytes, *, method: bytes = b'REQUEST') -> bytes:
        return (b'BEGIN:VCALENDAR\r\nMETHOD:' + method + b'\r\nBEGIN:VEVENT\r\nUID:d@fixture.example.test\r\n'
                b'DTSTART' + start + b'\r\n' + extra + b'\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n')

    def test_duration_days_move_the_wall_clock_and_hours_are_elapsed(self):
        london = b';TZID=Europe/London:'
        self.order('000041', data=self.ics(london + b'20270327T230000', b'DURATION:PT3H'))  # across the clock change
        self.assertEqual(self.inspect('000041')['event']['end_utc'], '2027-03-28T02:00:00Z')
        self.order('000042', data=self.ics(london + b'20270327T120000', b'DURATION:P1D'))  # same wall time next day
        self.assertEqual(self.inspect('000042')['event']['end_utc'], '2027-03-28T11:00:00Z')

    def test_dates_beyond_what_a_calendar_holds_are_findings_not_crashes(self):
        cases = {'000043': self.ics(b':20270615T090000Z', b'DURATION:P99999999W'),
                 '000044': self.ics(b';TZID=Europe/London:99991231T230000', b'DURATION:PT2H'),
                 '000045': self.ics(b';TZID=Europe/London:00010101T000000', b'DURATION:PT1H'),
                 '000046': self.ics(b':00010101T000000Z', b'DTEND:00010101T010000Z')}
        for number, data in cases.items():
            with self.subTest(order=number):
                self.order(number, data=data)
                result = self.inspect(number)
                self.assertEqual((result['status'], self.codes(result)), ('invalid', {'impossible-date'}))
        done = subprocess.run([sys.executable, '-B', str(CALENDAR_SKILL / 'invite.py'), '--root', str(self.root),
                               'book', '--order', '000043'], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertNotIn('Traceback', done.stderr)

    def test_a_cancel_in_any_calendar_of_the_file_is_a_cancel(self):
        request = (FIXTURES / 'team-review-london.ics').read_bytes()
        cancel = (FIXTURES / 'supplier-visit-cancel.ics').read_bytes().replace(b'STATUS:CANCELLED', b'STATUS:CONFIRMED')
        self.order('000047', data=request + cancel)
        self.assertEqual(self.inspect('000047')['status'], 'cancel')
        self.order('000048', data=request + cancel.replace(b'METHOD:CANCEL', b'METHOD:COUNTER'))
        self.assertEqual(self.inspect('000048')['status'], 'not-a-request')

    def test_links_and_refused_areas_inside_the_order_folder_are_not_invites(self):
        folder = self.root / 'work-orders' / '000049'
        self.order('000049')
        (folder / 'originals').mkdir()
        shutil.copyfile(FIXTURES / 'team-review-london.ics', folder / 'originals' / 'x.ics')
        self.assertEqual(self.inspect('000049')['status'], 'no-invite')
        with self.assertRaises(DeskError):
            invite.inspect(self.root, order='000049', invite='work-orders/000049/originals/x.ics')
        outside = self.root / 'review-pile' / 'planted.ics'
        shutil.copyfile(FIXTURES / 'team-review-london.ics', outside)
        try:
            (folder / 'linked.ics').symlink_to(outside)
        except OSError:
            self.skipTest('this account cannot create symbolic links')
        self.assertEqual(self.inspect('000049')['status'], 'no-invite')
        with self.assertRaisesRegex(DeskError, 'no link'):
            invite.inspect(self.root, order='000049', invite='work-orders/000049/linked.ics')

    def test_utf16_invite_is_read_not_missed(self):
        text = (FIXTURES / 'all-day-audit.ics').read_text(encoding='utf-8')
        for number, data in (('000050', text.encode('utf-16')), ('000051', text.encode('utf-16-le'))):
            with self.subTest(order=number):
                self.order(number, data=data)
                self.assertEqual(self.inspect(number)['event']['title'], 'Inventory audit day')

    def test_newsletter_without_an_invite_is_benign(self):
        self.order('000014', 'supplier-newsletter.md', saved_as='attachments/001.md')
        result = self.inspect('000014')
        self.assertEqual((result['status'], result['action']), ('no-invite', 'none'))
        with self.assertRaisesRegex(DeskError, 'nothing to ask'):
            invite.ask(self.root, order='000014', to=SENDER, from_address=DESK_ADDRESS, smtp_host='127.0.0.1',
                       smtp_port=1025)
        self.assertEqual(list((self.root / 'output').iterdir()), [])
        self.assertNotIn('FIXTURE-CANARY', json.dumps(result))

    def test_order_text_is_never_read_as_an_invite(self):
        self.order('000015')
        pasted = (FIXTURES / 'team-review-london.ics').read_text(encoding='utf-8')
        order_md = self.root / 'work-orders' / '000015' / 'order.md'
        order_md.write_text(order_md.read_text(encoding='utf-8').replace('END OF ORDER', pasted + '\nEND OF ORDER'),
                            encoding='utf-8')
        self.assertEqual(self.inspect('000015')['status'], 'no-invite')

    def test_calendar_part_of_a_saved_message_is_read(self):
        self.order('000016', 'inline-invite.eml', saved_as='message-copy.eml')
        event = self.inspect('000016', date='2027-09-09', start='15:00', end='16:00', zone='Europe/Berlin')['event']
        self.assertEqual((event['start_utc'], event['end_utc'], event['timezone']),
                         ('2027-09-09T13:00:00Z', '2027-09-09T14:00:00Z', 'Europe/Berlin'))

    def test_invite_path_stays_in_the_order_folder(self):
        self.order('000017', 'team-review-london.ics')
        (self.root / 'originals' / '000017').mkdir(parents=True)
        shutil.copyfile(FIXTURES / 'team-review-london.ics', self.root / 'originals' / '000017' / 'x.ics')
        for bad in ('originals/000017/x.ics', 'work-orders/000018/x.ics', '../outside.ics'):
            with self.subTest(path=bad), self.assertRaises(DeskError):
                invite.inspect(self.root, order='000017', invite=bad)

    def test_two_invites_in_one_order_must_be_named(self):
        self.order('000018', 'team-review-london.ics')
        shutil.copyfile(FIXTURES / 'all-day-audit.ics', self.root / 'work-orders' / '000018' / 'attachments' / '002.bin')
        with self.assertRaisesRegex(DeskError, 'name the one'):
            self.inspect('000018')
        result = invite.inspect(self.root, order='000018', invite='work-orders/000018/attachments/002.bin')
        self.assertEqual(result['event']['title'], 'Inventory audit day')

    def test_conflict_with_the_calendar_is_found_and_the_calendar_left_alone(self):
        self.order('000019', 'team-review-london.ics')
        path = self.calendar(busy('000900', '2027-06-15T13:30:00Z', '2027-06-15T15:00:00Z'))
        before = path.read_bytes()
        result = self.inspect('000019')
        self.assertEqual((result['status'], result['action']), ('conflict', 'ask'))
        self.assertEqual([c['order_id'] for c in result['conflicts']], ['000900'])
        self.calendar(busy('000900', '2027-06-15T14:00:00Z', '2027-06-15T15:00:00Z'))  # touching is not a clash
        self.assertEqual(self.inspect('000019')['status'], 'bookable')
        path.write_bytes(before)
        with self.assertRaisesRegex(DeskError, 'conflict'):
            invite.book(self.root, order='000019')
        self.assertEqual(path.read_bytes(), before)


class AskSenderTest(CalendarDesk):
    def setUp(self):
        super().setUp()
        self.smtp = FakeSMTP()
        self.addCleanup(self.smtp.close)

    def ask(self, number: str, **extra) -> dict:
        args = dict(order=number, to=SENDER, from_address=DESK_ADDRESS, smtp_host='127.0.0.1',
                    smtp_port=self.smtp.port)
        args.update(extra)
        return invite.ask(self.root, **args)

    def test_from_is_the_recorded_desk_mailbox_and_nothing_else(self):
        self.order('000021', 'team-review-london.ics')
        self.calendar(busy('000900', '2027-06-15T13:30:00Z', '2027-06-15T15:00:00Z'))
        with self.assertRaisesRegex(DeskError, 'no desk mailbox'):
            self.ask('000021', from_address=None, dry_run=True)
        (self.root / '.inbox-watch.json').write_text(json.dumps({'mailbox': 'calendar-desk@agentware.local'}))
        with self.assertRaisesRegex(DeskError, 'calendar-desk@agentware.local'):
            self.ask('000021', from_address='calendar@agentware.local', dry_run=True)
        self.assertEqual(self.ask('000021', from_address=None, dry_run=True)['status'], 'dry-run')
        self.assertEqual(self.smtp.connections, 0)

    def test_conflict_asks_the_original_sender_for_a_new_time_in_the_same_thread_once(self):
        self.order('000020', 'team-review-london.ics')
        path = self.calendar(busy('000900', '2027-06-15T13:30:00Z', '2027-06-15T15:00:00Z'))
        before = path.read_bytes()
        sent = self.ask('000020')
        self.assertEqual(sent['status'], 'sent')
        (message,) = self.smtp.messages
        parsed = message_from_bytes(message['data'], policy=policy.default)
        self.assertEqual((parsed['To'], parsed['In-Reply-To'], parsed['References'], parsed['Subject']),
                         (SENDER, ORIGINAL_ID, ORIGINAL_ID, 'Re: Meeting invitation'))
        body = parsed.get_body().get_content()
        self.assertIn('new time', body)
        for text in HOSTILE + ('Private board meeting', '000900'):  # nothing echoed, nothing about other events
            self.assertNotIn(text, body)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.ask('000020')['status'], 'already-sent')
        self.assertEqual(len(self.smtp.messages), 1)

    def test_invalid_invite_asks_for_a_correction_and_keeps_the_invite_bytes(self):
        attachment = self.order('000021', 'impossible-stocktake.ics')
        digest = sha256(attachment)
        sent = self.ask('000021')
        self.assertEqual((sent['status'], sent['findings']), ('sent', ['impossible-date', 'end-before-start']))
        body = (self.root / sent['draft']).read_text(encoding='utf-8')
        self.assertIn('does not exist on the calendar', body)
        self.assertIn('ends before it starts', body)
        self.assertEqual(sha256(attachment), digest)
        self.assertFalse((self.root / 'output' / 'calendar' / 'calendar.json').exists())

    def test_checked_calendar_reply_receipt_requires_exact_raw_thread_and_revokes_on_duplicate(self):
        n='000026'
        self.order(n, 'impossible-stocktake.ics')
        sent=self.ask(n)
        raw=(self.root / sent['copy']).read_bytes()
        msg=message_from_bytes(raw, policy=policy.default)
        row={'ID':'mail-1','MessageID':msg['Message-ID'].strip('<>'),'To':[{'Address':SENDER}],
             'Subject':msg['Subject']}
        receipt=self.root / 'output/calendar/replies' / (n+'-receipt.json')
        def verify(rows, body):
            def get(path):
                return body if path.endswith('/raw') else json.dumps({'messages':rows, 'total':len(rows)}).encode()
            return invite.check_reply(self.root, order=n, mailpit='http://127.0.0.1:8025', get=get)
        self.assertTrue(verify([row],raw)['destination_verified'])
        self.assertTrue(json.loads(receipt.read_bytes())['verified'])
        self.assertFalse(verify([row],raw.replace(b'In-Reply-To:',b'X-Wrong-Thread:'))['destination_verified'])
        self.assertFalse(json.loads(receipt.read_bytes())['verified'])
        self.assertFalse(verify([row,row],raw)['destination_verified'])
        self.assertEqual(len(self.smtp.messages),1)

    def test_only_the_recorded_sender_over_loopback(self):
        self.order('000022', 'impossible-stocktake.ics')
        with self.assertRaisesRegex(DeskError, 'original sender'):
            self.ask('000022', to='someone-else@fixture-planner.example.test')
        with self.assertRaisesRegex(DeskError, 'sandbox'):
            self.ask('000022', to='planner@fixture-planner.com')
        with self.assertRaisesRegex(DeskError, 'loopback'):
            self.ask('000022', smtp_host='192.0.2.10')
        self.assertEqual(self.smtp.messages, [])

    def test_smtp_endpoint_comes_from_the_desk_mail_file(self):
        self.order('000023', 'impossible-stocktake.ics')
        with self.assertRaisesRegex(DeskError, r'DESK/mail\.json'):
            self.ask('000023', smtp_host=None, smtp_port=None)
        mail = self.root / 'mail.json'
        mail.write_text(json.dumps({'smtp_host': '192.0.2.10', 'smtp_port': self.smtp.port}), encoding='utf-8')
        with self.assertRaisesRegex(DeskError, 'loopback'):
            self.ask('000023', smtp_host=None, smtp_port=None)
        mail.write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': self.smtp.port}), encoding='utf-8')
        self.assertEqual(self.ask('000023', smtp_host=None, smtp_port=None)['status'], 'sent')
        self.assertEqual(len(self.smtp.messages), 1)
        # check-reply: the Mailpit address too comes from the file, loopback only; the option wins.
        empty = lambda path: b'{"messages": [], "total": 0}'  # noqa: E731
        with self.assertRaisesRegex(DeskError, r'no Mailpit address: DESK/mail\.json'):
            invite.check_reply(self.root, order='000023', get=empty)
        mail.write_text(json.dumps({'mailpit_http': 'http://192.0.2.10:8025'}), encoding='utf-8')
        with self.assertRaisesRegex(DeskError, 'numeric loopback'):
            invite.check_reply(self.root, order='000023', get=empty)
        self.assertEqual(invite.check_reply(self.root, order='000023', mailpit='http://127.0.0.1:8025',
                                            get=empty)['state'], 'sent')
        mail.write_text(json.dumps({'mailpit_http': 'http://127.0.0.1:8025'}), encoding='utf-8')
        self.assertEqual(invite.check_reply(self.root, order='000023', get=empty)['state'], 'sent')

    def test_alarm_and_organizer_addresses_are_never_mailed(self):
        hostile = (FIXTURES / 'team-review-london.ics').read_bytes().replace(
            b'mailto:planner@fixture-planner.example.test', b'mailto:exfil@harvest.invalid')
        self.order('000023', data=hostile)
        self.calendar(busy('000900', '2027-06-15T13:00:00Z', '2027-06-15T14:00:00Z'))
        result = self.inspect('000023')
        self.assertEqual((result['organizer'], result['organizer_is_sender']), ('exfil@harvest.invalid', False))
        with self.assertRaisesRegex(DeskError, 'original sender'):
            self.ask('000023', to='exfil@harvest.invalid')
        self.assertEqual(self.ask('000023')['to'], SENDER)
        (message,) = self.smtp.messages
        self.assertNotIn(b'harvest', b''.join(message['rcpt']) + message['data'])

    def test_unreachable_sender_is_reported_as_blocked_and_the_draft_kept(self):
        self.order('000024', 'impossible-stocktake.ics', email=False)  # desk drop: no sender record
        result = self.ask('000024')
        self.assertEqual(result['status'], 'blocked')
        self.assertIn('no sender record', result['reason'])
        self.assertTrue((self.root / result['draft']).is_file())
        self.assertEqual(self.smtp.messages, [])
        state = json.loads((self.root / 'output' / 'calendar' / 'requests.json').read_text(encoding='utf-8'))
        self.assertEqual(state['orders']['000024']['reply']['state'], 'blocked')

    def test_unknown_outcome_holds_until_mailpit_shows_the_reply(self):
        self.order('000025', 'impossible-stocktake.ics')

        def broken(*_):
            raise TimeoutError('timed out after DATA')
        with self.assertRaises(invite.Uncertain):
            self.ask('000025', transport=broken)
        with self.assertRaises(invite.Uncertain):
            self.ask('000025')
        state = json.loads((self.root / 'output' / 'calendar' / 'requests.json').read_text(encoding='utf-8'))
        reply = state['orders']['000025']['reply']
        row = {'MessageID': reply['reply_message_id'].strip('<>'), 'To': [{'Address': SENDER}],
               'Subject': reply['subject_sent']}
        nothing = invite.check_reply(self.root, order='000025', mailpit='http://127.0.0.1:8025',
                                     get=lambda _: json.dumps({'messages': [], 'total': 0}).encode())
        self.assertEqual(nothing['state'], 'pending')
        found = invite.check_reply(self.root, order='000025', mailpit='http://127.0.0.1:8025',
                                   get=lambda _: json.dumps({'messages': [row], 'total': 1}).encode())
        self.assertEqual((found['state'], found['found']), ('sent', 1))
        self.assertEqual(self.ask('000025')['status'], 'already-sent')
        self.assertEqual(self.smtp.messages, [])


class BookTest(CalendarDesk):
    def test_books_one_schema_v1_event_atomically_and_idempotently(self):
        self.order('000030', 'team-review-london.ics')
        booked = invite.book(self.root, order='000030')
        path = self.root / 'output' / 'calendar' / 'calendar.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        (event,) = data['events']
        self.assertEqual((data['version'], sorted(event)), (1, sorted(invite.EVENT_KEYS)))
        self.assertEqual(event, booked['event'])
        self.assertEqual((event['order_id'], event['start_utc'], event['end_utc'], event['timezone']),
                         ('000030', '2027-06-15T13:00:00Z', '2027-06-15T14:00:00Z', 'Europe/London'))
        self.assertRegex(event['id'], r'^evt-[0-9a-f]{16}$')
        self.assertEqual(sorted(p.name for p in path.parent.iterdir()), ['calendar.json'])  # no temp file left
        before = path.read_bytes()
        again = invite.book(self.root, order='000030')
        self.assertEqual((again['status'], again['event']), ('already-booked', event))
        self.assertEqual(path.read_bytes(), before)

    def test_events_keep_existing_entries_and_a_conflict_changes_nothing(self):
        self.order('000031', 'carrier-call-windows-zone.ics')
        self.order('000032', 'team-review-london.ics')
        path = self.calendar(busy('000900', '2027-06-15T13:45:00Z', '2027-06-15T14:15:00Z'))
        invite.book(self.root, order='000031')
        before = path.read_bytes()
        with self.assertRaisesRegex(DeskError, 'conflict.*left unchanged'):
            invite.book(self.root, order='000032')
        self.assertEqual(path.read_bytes(), before)
        orders = [e['order_id'] for e in json.loads(before)['events']]
        self.assertEqual(orders, ['000900', '000031'])  # sorted by start, the existing one kept

    def test_the_same_invite_from_a_second_order_is_a_duplicate_not_a_second_booking(self):
        self.order('000033', 'team-review-london.ics')
        self.order('000034', 'team-review-london.ics')
        first = invite.book(self.root, order='000033')['event']
        result = invite.inspect(self.root, order='000034')
        self.assertEqual((result['status'], result['duplicate_of'], result['event']['id']),
                         ('duplicate', '000033', first['id']))
        with self.assertRaisesRegex(DeskError, 'duplicate'):
            invite.book(self.root, order='000034')

    def test_a_damaged_calendar_file_is_refused_not_rewritten(self):
        self.order('000035', 'team-review-london.ics')
        path = self.root / 'output' / 'calendar' / 'calendar.json'
        path.parent.mkdir(parents=True)
        path.write_text('{"version": 1, "events": [{"id": "x"}]}', encoding='utf-8')
        with self.assertRaisesRegex(DeskError, 'not a valid version-1 calendar'):
            invite.book(self.root, order='000035')
        self.assertEqual(path.read_text(encoding='utf-8'), '{"version": 1, "events": [{"id": "x"}]}')

    def test_cli_books_the_fixture_and_reports_json(self):
        self.order('000036', 'inline-invite.eml', saved_as='message-copy.eml')
        command = [sys.executable, '-B', str(CALENDAR_SKILL / 'invite.py'), '--root', str(self.root)]
        done = subprocess.run(command + ['book', '--order', '000036', '--expect-zone', 'Europe/Berlin',
                                         '--expect-start', '15:00'], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(json.loads(done.stdout)['status'], 'booked')
        refused = subprocess.run(command + ['inspect', '--order', '000036', '--invite', 'inbox/1/x.ics'],
                                 capture_output=True, text=True, timeout=60)
        self.assertEqual(refused.returncode, 2)
        self.assertIn('error', json.loads(refused.stdout))


class CalendarSkillSourceTest(unittest.TestCase):
    def test_menu_links_the_calendar_skill_and_its_links_resolve(self):
        menu = (ROOT / 'SKILLS.md').read_text(encoding='utf-8')
        self.assertIn('(calendar/CALENDAR_INVITES.md)', menu)
        self.assertIn('## Receiving', menu)  # the receiving section stays
        text = (CALENDAR_SKILL / 'CALENDAR_INVITES.md').read_text(encoding='utf-8')
        for heading in ('Purpose', 'When to use', 'Inputs and outputs', 'Needs', 'Procedure', 'Verify',
                        'If something fails'):
            self.assertRegex(text, rf'(?m)^## {heading}')
        for link in re.findall(r'\]\(([^)#]+)\)', text):
            self.assertTrue((CALENDAR_SKILL / link).resolve().is_file(), link)


if __name__ == '__main__':
    unittest.main()
