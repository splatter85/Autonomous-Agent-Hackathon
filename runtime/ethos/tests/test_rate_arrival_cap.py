from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import redirect_stdout
import io
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
import feed


class FixedRateArrivalCapTests(unittest.TestCase):
    def run_rate(self, result, release=False):
        temp = Path(self.enterContext(TemporaryDirectory()))
        log = temp / 'feed.jsonl'
        time = 1000
        sent = []
        items = [{'at_seconds': i*15, 'kind': 'job', 'label': f'synthetic-{i}'}
                 for i in range(5)]
        built = {row['label']: None for row in items}

        def clock():
            return time

        def sleep(delay):
            nonlocal time
            time += delay

        def send(_desk, event_log, item, *_args, **kwargs):
            sent.append((item['label'], kwargs['dispatch_at']))
            feed.append(event_log, event='attempt', label=item['label'], result=result)

        def workload(_desk):
            # Intake never imports these sends into inbox or work order folders.
            # One confirmed terminal may release capacity, but only once.
            return (0, 1 if release and time >= 1030 else 0)

        with (patch.object(feed.feed_state, 'workload', workload),
              patch.object(feed, 'stop_state', return_value=None),
              patch.object(feed, 'send', send), redirect_stdout(io.StringIO())):
            result = feed.feed_locked(temp, temp / 'schedule.json', log, items,
                                      built, [], [], '127.0.0.1', 1, clock, sleep,
                                      1, backlog_cap=2)
        return result, sent, feed.read_log(log)

    def test_delivered_but_not_imported_and_uncertain_send_both_reserve_capacity(self):
        for outcome in ('sent', 'dropped', 'uncertain'):
            with self.subTest(outcome=outcome):
                result, sent, logged = self.run_rate(outcome)
                self.assertEqual(result, feed.CAPPED)
                self.assertEqual([at for _, at in sent], [1000, 1015])
                self.assertEqual([r['event'] for r in logged].count('backlog-capped'), 1)

    def test_refused_send_releases_capacity_without_retiming_or_resending(self):
        result, sent, _ = self.run_rate('refused')
        self.assertEqual(result, 0)
        self.assertEqual([at for _, at in sent], [1000, 1015, 1030, 1045, 1060])
        self.assertEqual(len(set(label for label, _ in sent)), 5)

    def test_terminal_release_does_not_pause_catch_up_or_erase_other_reservations(self):
        result, sent, _ = self.run_rate('sent', release=True)
        self.assertEqual(result, feed.CAPPED)
        self.assertEqual([at for _, at in sent], [1000, 1015, 1030])
