"""Focused no-network tests for the shared owner stop at local SMTP boundaries."""
import json
from unittest.mock import Mock, patch

from test_calendar import CalendarDesk, busy, SENDER as CAL_SENDER, DESK_ADDRESS as CAL_DESK
from test_receiving import DeskCase, SENDER, DESK_ADDRESS
import invite
import ledger
import reply
from desk import DeskError


def set_hold(root, held):
    path = root / reply.OBJECTIVES
    state = json.loads(path.read_text(encoding='utf-8'))
    state['run']['owner_hold'] = held
    path.write_text(json.dumps(state), encoding='utf-8')


class ReceivingStopTest(DeskCase):
    def test_no_smtp_with_hold_already_active_or_newly_active(self):
        self.register('000001', self.order('000001', email=True), email=True)
        self.record_verified_report()
        send = Mock()
        args = dict(order='000001', to=SENDER, from_address=DESK_ADDRESS,
                    smtp_host='127.0.0.1', smtp_port=8025, transport=send)
        set_hold(self.root, True)
        with self.assertRaisesRegex(DeskError, 'owner STOP'):
            reply.send(self.root, **args)
        send.assert_not_called()

        set_hold(self.root, False)
        original = reply.write_bytes

        def write_then_stop(path, data):
            original(path, data)
            set_hold(self.root, True)

        with patch.object(reply, 'write_bytes', write_then_stop):
            with self.assertRaisesRegex(DeskError, 'owner STOP'):
                reply.send(self.root, **args)
        send.assert_not_called()
        _, entry = ledger.find(ledger.load(self.root), '000001')
        self.assertEqual(entry['reply']['state'], 'not-sent')


class CalendarStopTest(CalendarDesk):
    def test_conflict_reply_cannot_send_after_hold(self):
        self.order('000021', 'team-review-london.ics')
        self.calendar(busy('000900', '2027-06-15T13:30:00Z', '2027-06-15T15:00:00Z'))
        set_hold(self.root, True)
        transport = Mock()
        with self.assertRaisesRegex(DeskError, 'owner STOP'):
            invite.ask(self.root, order='000021', to=CAL_SENDER, from_address=CAL_DESK,
                       smtp_host='127.0.0.1', smtp_port=8025, transport=transport)
        transport.assert_not_called()
