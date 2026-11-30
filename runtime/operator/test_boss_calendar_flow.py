"""Booking helper -> disposable desk -> production HTTP handler (in memory, no socket or harness)."""
import io
import json
import sys
from pathlib import Path

from test_calendar import CalendarDesk, DeskError, invite

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import desk_view


def meeting(uid, title, start, end):
    # All dates, people and work orders are synthetic; no outbound action is invoked.
    return ('\r\n'.join(('BEGIN:VCALENDAR', 'VERSION:2.0', 'METHOD:REQUEST', 'BEGIN:VEVENT',
                          f'UID:{uid}@example.invalid', 'DTSTAMP:20270101T000000Z',
                          f'DTSTART:20270215T{start}Z', f'DTEND:20270215T{end}Z',
                          f'SUMMARY:{title}', 'END:VEVENT', 'END:VCALENDAR', ''))).encode('ascii')


class BossCalendarFlow(CalendarDesk):
    def setUp(self):
        super().setUp()
        view = desk_view.DeskView(self.root, None, 'view-1234567890')
        self.handler = desk_view.make_handler(view, self.root.parent, [8777])

    def get(self, path):
        incoming = io.BytesIO(f'GET {path} HTTP/1.0\r\nHost: 127.0.0.1:8777\r\n\r\n'.encode('ascii'))
        outgoing = io.BytesIO()

        class InMemory(self.handler):
            # Replace only network transport; keep the actual HTTP parser, router, views and headers.
            def setup(self):
                self.rfile, self.wfile = incoming, outgoing

            def finish(self):
                pass

        InMemory(None, ('127.0.0.1', 1), None)
        headers, body = outgoing.getvalue().split(b'\r\n\r\n', 1)
        self.assertEqual(headers.split(b'\r\n')[0].split()[1], b'200', (path, headers, body[:150]))
        return body

    def test_booking_replay_duplicate_conflict_and_source_readback(self):
        original, duplicate, conflicting = '000161', '000162', '000163'
        first = meeting('original-meeting', 'Packaging review', '100000', '110000')
        self.order(original, data=first, email=False)
        self.order(duplicate, data=first, email=False)
        self.order(conflicting, data=meeting('different-meeting', 'Design review', '103000', '113000'),
                   email=False)
        self.assertEqual(self.inspect(original)['status'], 'bookable')
        booked = invite.book(self.root, order=original)
        self.assertEqual(booked['event']['order_id'], original)
        calendar = self.root / 'output' / 'calendar' / 'calendar.json'
        stored = calendar.read_bytes()

        self.assertEqual(invite.book(self.root, order=original)['status'], 'already-booked')
        self.assertEqual(calendar.read_bytes(), stored)
        duplicate_check = self.inspect(duplicate)
        self.assertEqual((duplicate_check['status'], duplicate_check['duplicate_of']), ('duplicate', original))
        with self.assertRaisesRegex(DeskError, 'duplicate'):
            invite.book(self.root, order=duplicate)
        self.assertEqual(calendar.read_bytes(), stored)
        conflict_check = self.inspect(conflicting)
        self.assertEqual((conflict_check['status'], conflict_check['action']), ('conflict', 'ask'))
        self.assertEqual([e['order_id'] for e in conflict_check['conflicts']], [original])
        with self.assertRaisesRegex(DeskError, 'conflict'):
            invite.book(self.root, order=conflicting)
        self.assertEqual(calendar.read_bytes(), stored)

        snapshot = json.loads(self.get('/api/desk-calendar'))
        self.assertEqual(snapshot['status'], 'ready', snapshot)
        event, = snapshot['events']
        fields = ('order_id', 'title', 'start_utc', 'end_utc', 'timezone')
        self.assertEqual(tuple(event[k] for k in fields),
                         (original, 'Packaging review', '2027-02-15T10:00:00Z', '2027-02-15T11:00:00Z', 'UTC'))
        self.assertEqual(self.get('/desk-file/{}/order'.format(event['order_id'])),
                         (self.root / 'work-orders' / original / 'order.md').read_bytes())
        self.assertEqual(calendar.read_bytes(), stored, 'reading the desk must not rewrite the calendar')

        data = json.loads(stored)
        data['events'][0]['title'] = 'Team \U0001f469\u200d\U0001f4bb\u202e review'
        calendar.write_text(json.dumps(data), encoding='utf-8')
        after = json.loads(self.get('/api/desk-calendar'))
        self.assertEqual(after['status'], 'ready')
        self.assertEqual(after['events'][0]['title'], 'Team \U0001f469\u200d\U0001f4bb review')


if __name__ == '__main__':
    import unittest
    unittest.main()
