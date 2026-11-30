"""Synthetic-only: prove demo invite bytes survive feeder delivery preparation and exercise the real skill."""
import importlib.util
import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from email import policy
from email.parser import BytesParser
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
import feed
import make_jobs
import inbox as capture

spec = importlib.util.spec_from_file_location('demo_invite', ROOT / 'runtime/operator/calendar/invite.py')
invite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(invite)


class CalendarDemoJobs(unittest.TestCase):
    def make(self, mode, count=8):
        return make_jobs.make_jobs(42, count, 'kestrel-fasteners.test', 'receiving@agentware.test',
                                   '0123456789abcdef', mode, date(2026, 11, 30))

    def test_mixed_reproducible_order_and_times(self):
        jobs, expected = self.make('mixed')
        self.assertEqual((jobs, expected), self.make('mixed'))
        kinds = [json.loads(files['job.json']).get('kind', 'receiving') for files in jobs.values()]
        self.assertEqual(set(kinds[:2]), {'calendar', 'receiving'})
        all_jobs, _ = self.make('receiving')
        self.assertTrue(all('po' in json.loads(f['job.json']) for f in all_jobs.values()))
        dates = [meta['start_utc'] for meta in self.make('calendar', 99)[1]['jobs'].values()]
        self.assertEqual(len(dates), len(set(dates)))
        self.assertTrue(all(d > '2026-11-30T23:59:59Z' for d in dates))

    def test_demo_story_physical_then_mail(self):
        jobs, expected = self.make('demo-story', 2)
        self.assertEqual(expected['jobs']['job-01']['situation'], 'exact-match')
        self.assertIn('desk-drop/ticket.md', jobs['job-01'])
        self.assertNotIn('mail/message.eml', jobs['job-01'])
        self.assertEqual(expected['jobs']['job-01']['route'], 'drop')
        self.assertEqual(expected['jobs']['job-02']['route'], 'smtp')
        msg = BytesParser(policy=policy.default).parsebytes(jobs['job-02']['mail/message.eml'])
        self.assertIn(b'METHOD:REQUEST', next(msg.iter_attachments()).get_payload(decode=True))
        with self.assertRaises(make_jobs.JobError):
            self.make('demo-story', 3)

    def test_story_feeder_dry_run_stop_and_restart(self):
        jobs, expected = self.make('demo-story', 2)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            desk, fixtures, sched, log = base / 'desk', base / 'jobs', base / 'schedule.json', base / 'run.jsonl'
            make_jobs.write(fixtures, base / 'key.json', desk, jobs, expected)
            desk.mkdir()
            (desk / 'mail.json').write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': 21025,
                                                        'mailpit_http': 'http://127.0.0.1:28025'}))
            (desk / '.inbox-watch.json').write_text(json.dumps({'mailbox': 'receiving@agentware.test'}))
            state = desk / 'current-objectives.json'
            sched.write_text(json.dumps({'items': [{'kind': 'job', 'job': key, 'label': key, 'at_seconds': 0}
                                                   for key in jobs]}))
            messages = []
            def capture(host, port, sender, recipients, raw):
                self.assertTrue((desk / 'desk-drop/job-01.ready/ticket.md').is_file())
                self.assertEqual((host, recipients), ('127.0.0.1', ['receiving@agentware.test']))
                messages.append(BytesParser(policy=policy.default).parsebytes(raw))
                return {}
            with patch.object(feed.transport, 'smtp_deliver', capture), contextlib.redirect_stdout(io.StringIO()):
                state.write_text(json.dumps({'run': {'enabled': True, 'owner_hold': True}}))
                self.assertEqual(feed.run(desk, sched, log, False, jobs=fixtures), 2)
                self.assertFalse(log.exists())
                state.write_text(json.dumps({'run': {'enabled': True, 'owner_hold': False}}))
                self.assertEqual(feed.run(desk, sched, log, True, jobs=fixtures), 0)
                self.assertFalse(log.exists())
                self.assertEqual(messages, [])
                for _ in range(2):
                    self.assertEqual(feed.run(desk, sched, log, False, jobs=fixtures), 0)
                self.assertEqual(len(messages), 1)
                self.assertEqual(next(messages[0].iter_attachments()).get_content_type(), 'text/calendar')
                self.assertFalse((desk / invite.CALENDAR).exists())

    def test_captured_message_books_and_replays_once(self):
        jobs, expected = self.make('calendar', 1)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            desk, fixtures = base / 'desk', base / 'jobs'
            make_jobs.write(fixtures, base / 'key.json', desk, jobs, expected)
            loaded = feed.load_job(fixtures, 'job-01')
            self.assertEqual(feed.records_plan(desk, {}, {'job-01': loaded}), [])
            self.assertFalse(desk.exists())
            raw = feed.fresh_headers(loaded['mail'], 'demo', 'receiving@agentware.test')[2]
            message = BytesParser(policy=policy.default).parsebytes(raw)
            attachments = list(message.iter_attachments())
            self.assertEqual([a.get_content_type() for a in attachments], ['text/calendar'])
            order = desk / 'work-orders/000001'
            order.mkdir(parents=True)
            # Use the watcher's actual capture, with in-memory Mailpit responses rather than a network service.
            source = '/api/v1/message/demo'
            response = {source + '/raw': raw,
                        source: json.dumps({'Attachments': [{'PartID': '2', 'FileName': 'meeting.ics',
                                                             'ContentType': 'text/calendar'}]}).encode(),
                        source + '/part/2': attachments[0].get_payload(decode=True)}
            watcher = capture.Mailpit('http://127.0.0.1:28025', 'receiving@agentware.test')
            with patch.object(watcher, 'get', side_effect=response.__getitem__):
                saved = watcher.save(capture.Submission('mailpit', 'demo', datetime.now(timezone.utc)), order)
            self.assertEqual(len(saved), 1)
            sender = str(message['From'])
            (order / 'order.md').write_text('# Work order 000001\n\nWork requested: Yes.\n'
                                            'Work type: Synthetic calendar\n\n'
                                            f'From: {sender}\nMessage-ID: {message["Message-ID"]}\n'
                                            'Book the requested time if available.\n\nEND OF ORDER\n', encoding='utf8')
            (desk / 'output').mkdir()
            (desk / 'sender-records').mkdir()
            (desk / 'sender-records' / '000001.json').write_text(json.dumps(
                {'schema': 'ethos.sender-record.v1', 'number': '000001', 'source': 'mailpit',
                 'from': sender, 'message_id': str(message['Message-ID']), 'sender_kind': 'known_external'}))
            (desk / 'mail.json').write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': 1025,
                                                        'mailpit_http': 'http://127.0.0.1:28025'}))
            state_file = desk / 'current-objectives.json'
            state = {'schema': 'ethos.current-objectives.v1', 'run': {'enabled': True, 'owner_hold': False},
                     'current_task': {'state': 'open', 'order': 'work-orders/000001/order.md'}}
            state_file.write_text(json.dumps(state))
            result = expected['jobs']['job-01']
            expect = {'date': result['start_utc'][:10], 'start': result['start_utc'][11:16],
                      'end': result['end_utc'][11:16], 'zone': 'UTC'}
            self.assertEqual(invite.inspect(desk, order='000001')['status'], 'bookable')
            with self.assertRaises(invite.DeskError):
                invite.book(desk, order='000001', expect=expect, demo=True)
            marked = base / 'desk-work' / 'demo-desk.json'
            marked.parent.mkdir()
            marked.write_text(json.dumps({'demo': True, 'desk': str(desk.resolve())}))
            state['run']['owner_hold'] = True
            state_file.write_text(json.dumps(state))
            with self.assertRaisesRegex(invite.DeskError, 'STOP'):
                invite.book(desk, order='000001', expect=expect, demo=True)
            self.assertFalse((desk / invite.CALENDAR).exists())
            state['run']['owner_hold'] = False
            state_file.write_text(json.dumps(state))
            event = invite.book(desk, order='000001', expect=expect, demo=True)['event']
            for field in ('title', 'start_utc', 'end_utc', 'timezone'):
                self.assertEqual(event[field], expected['jobs']['job-01'][field])
            self.assertEqual(invite.book(desk, order='000001', expect=expect, demo=True)['status'], 'already-booked')
            self.assertEqual(len(json.loads((desk / invite.CALENDAR).read_text())['events']), 1)


if __name__ == '__main__':
    unittest.main()
