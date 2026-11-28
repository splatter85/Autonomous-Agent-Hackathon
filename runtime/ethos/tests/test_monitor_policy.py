import unittest
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from monitor_policy import Observation, choose


class MonitorPolicyTest(unittest.TestCase):
    def setUp(self):
        self.base = Observation(role='worker', run=True, owner_hold=False, current_work=True,
                                route_verified=True, execution='idle', pending_head=None,
                                approval_open=False, turn_end='completed', turn_id='local-fixture-1',
                                attempts_started_or_refused=0, delivery_unknown=False, prior_wake_started=False,
                                idle_seconds=0, completed_tool_items=0)

    def test_gates_refuse_to_wake(self):
        for changes in ({'run': False}, {'owner_hold': True}, {'approval_open': True},
                        {'approval_open': None}, {'route_verified': False}, {'delivery_unknown': True},
                        {'prior_wake_started': True}, {'turn_end': 'unclassified'},
                        {'current_work': False}):
            with self.subTest(changes=changes):
                self.assertEqual(choose(replace(self.base, **changes)).action, 'wait')

    def test_queue_head_has_priority_and_retains_identity(self):
        state = replace(self.base, pending_head='native-a12')
        result = choose(state)
        self.assertEqual((result.action, result.reference), ('schedule_existing', 'native-a12'))

    def test_tenth_seen_attempt_exhausts_without_new_wake(self):
        self.assertEqual(choose(replace(self.base, attempts_started_or_refused=9)).action, 'propose_wake')
        result = choose(replace(self.base, attempts_started_or_refused=10))
        self.assertEqual((result.action, result.reference), ('notify_exhausted', 'local-fixture-1'))

    def test_drift_and_inactivity_are_assessments_not_interrupts(self):
        state = replace(self.base, execution='active', idle_seconds=599, completed_tool_items=299)
        self.assertEqual(choose(state).action, 'wait')
        self.assertEqual(choose(replace(state, idle_seconds=600)).action, 'assess_continuity')
        self.assertEqual(choose(replace(state, completed_tool_items=300)).action, 'assess_continuity')

    def test_wait_for_needed_reply_is_not_an_automatic_wake(self):
        self.assertEqual(choose(replace(self.base, execution='waiting_reply')).action, 'wait')

    def test_intake_can_propose_first_wake_for_a_known_inbox_item(self):
        state = replace(self.base, role='intake', turn_id=None, turn_end='none', current_work=True,
                        trigger_id='000005')
        result = choose(state)
        self.assertEqual((result.action, result.reference), ('propose_wake', '000005'))
        self.assertEqual(choose(replace(state, current_work=False)).action, 'wait')


if __name__ == '__main__':
    unittest.main()
