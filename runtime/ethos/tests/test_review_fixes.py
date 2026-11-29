"""Regression tests for the 2026-11-27 review fixes.

Covers the three defects that made the desk silently stall:
  1. a wake whose turn had already ended blocked the same item forever (deadlock),
  2. every role read the default profile's store, so intake had no turn accounting,
  3. an un-ingested published drop was reported as 'no work' instead of the spool being down,
plus the supervisor/stop honesty fix.
"""
import asyncio
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import monitor  # noqa: E402
from monitor_policy import Observation, choose  # noqa: E402

SESSION = 'local-' + 'a' * 64


def observation(**over):
    base = dict(role='intake', run=True, owner_hold=False, current_work=True, route_verified=True,
                execution='idle', pending_head=None, approval_open=False, turn_end='none', turn_id=None,
                attempts_started_or_refused=1, delivery_unknown=False, prior_wake_started=True,
                idle_seconds=None, completed_tool_items=None, trigger_id='000002')
    base.update(over)
    return Observation(**base)


class WakeRetry(unittest.TestCase):
    def test_ended_wake_does_not_block_a_waiting_item(self):
        """The bug: intake got one wake, declined, and was never woken for that item again."""
        self.assertEqual(choose(observation(prior_wake_finished=True)).action, 'propose_wake')

    def test_live_wake_still_blocks_a_second_submission(self):
        decision = choose(observation(prior_wake_finished=False))
        self.assertEqual(decision.action, 'wait')
        self.assertIn('has not ended', decision.reason)

    def test_ten_attempts_per_item_exhausts_once(self):
        self.assertEqual(choose(observation(prior_wake_finished=True,
                                            attempts_started_or_refused=10)).action, 'notify_exhausted')
        self.assertEqual(choose(observation(prior_wake_finished=True, attempts_started_or_refused=10,
                                            already_notified=True)).action, 'wait')

    def test_un_ingested_drop_is_reported_not_called_no_work(self):
        decision = choose(observation(current_work=False, trigger_id=None, ingest_backlog=2,
                                      prior_wake_started=False))
        self.assertEqual(decision.action, 'wait')
        self.assertIn('spool', decision.reason)
        self.assertIn('2', decision.reason)

    def test_nothing_un_ingested_keeps_the_plain_reason(self):
        decision = choose(observation(current_work=False, trigger_id=None, prior_wake_started=False))
        self.assertEqual(decision.reason, 'no confirmed eligible work')


class ProfileStore(unittest.TestCase):
    def test_each_role_reads_its_own_profile_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, home = Path(tmp), Path(tmp) / 'home'
            (root / 'role-bindings.json').write_text(json.dumps({'roles': {
                'intake': {'session_id': SESSION, 'profile': 'agentware-v15-work-intake'},
                'worker': {'session_id': 'local-' + 'b' * 64, 'profile': 'default'}}}), encoding='utf-8')
            self.assertEqual(monitor.role_db(root, 'intake', home),
                             home / 'profiles' / 'agentware-v15-work-intake' / 'state.db')
            self.assertEqual(monitor.role_db(root, 'worker', home), home / 'state.db')

    def test_wake_is_finished_only_on_a_terminal_admission(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'state.db'
            con = sqlite3.connect(db)
            con.execute('create table session_admissions (admission_id text, status text, outcome text)')
            con.executemany('insert into session_admissions values (?,?,?)',
                            [('queued-one', 'queued', None), ('live-one', 'started', None),
                             ('done-one', 'terminal', 'completed')])
            con.commit()
            con.close()
            self.assertFalse(monitor.wake_finished('queued-one', db), 'an accepted wake is not a started turn')
            self.assertFalse(monitor.wake_finished('live-one', db))
            self.assertTrue(monitor.wake_finished('done-one', db))
            self.assertFalse(monitor.wake_finished(None, db))
            self.assertFalse(monitor.wake_finished('missing', db))


class IngestBacklog(unittest.TestCase):
    def test_only_stale_drops_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, drop = Path(tmp), Path(tmp) / 'desk-drop'
            drop.mkdir()
            fresh, stale = drop / 'fresh.ready', drop / 'stale.ready'
            fresh.mkdir()
            stale.mkdir()
            old = time.time() - 600
            os.utime(stale, (old, old))
            self.assertEqual(monitor.ingest_backlog(root), 1)
            (drop / 'not-a-drop.txt').write_text('x', encoding='utf-8')
            self.assertEqual(monitor.ingest_backlog(root), 1)

    def test_missing_drop_folder_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(monitor.ingest_backlog(Path(tmp)), 0)

    def test_a_recorded_drop_is_not_counted_as_backlog(self):
        """The spool leaves the published directory behind, so its record is what proves consumption."""
        with tempfile.TemporaryDirectory() as tmp:
            root, drop = Path(tmp), Path(tmp) / 'desk-drop'
            drop.mkdir()
            published = drop / 'p1-wake-abc.ready'
            published.mkdir()
            old = time.time() - 600
            os.utime(published, (old, old))
            self.assertEqual(monitor.ingest_backlog(root), 1, 'unrecorded drop must be visible')
            archive = root / 'originals' / '000002'
            archive.mkdir(parents=True)
            (archive / 'source.json').write_text(json.dumps({'source_id': 'p1-wake-abc.ready'}),
                                                 encoding='utf-8')
            self.assertEqual(monitor.ingest_backlog(root), 0, 'a recorded drop is consumed')

    def test_a_drop_filed_as_no_work_is_not_counted_as_backlog(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, drop = Path(tmp), Path(tmp) / 'desk-drop'
            published = drop / 'no-work-drop.ready'
            published.mkdir(parents=True)
            old = time.time() - 600
            os.utime(published, (old, old))
            filed = root / 'no-work' / '000003'
            filed.mkdir(parents=True)
            (filed / 'source.json').write_text(json.dumps({'source_id': 'no-work-drop.ready'}), encoding='utf-8')
            self.assertEqual(monitor.ingest_backlog(root), 0)


class StopHonesty(unittest.TestCase):
    def test_stop_only_sets_the_flag_and_reports_an_active_owner(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / '.monitor'
            directory.mkdir()
            (directory / 'supervisor.json').write_text(
                json.dumps({'state': 'running', 'supervisor_pid': 987654}), encoding='utf-8')
            with patch.object(monitor, 'alive', return_value=True), \
                    patch.object(monitor.subprocess, 'run') as command:
                code = monitor.stop(root)
            command.assert_not_called()
            self.assertTrue((directory / 'stop.flag').exists())
            self.assertEqual(code, 5)
            self.assertEqual(json.loads((directory / 'supervisor.json').read_text())['state'], 'running')

    def test_operating_system_guard_refuses_a_second_admission_writer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / '.monitor').mkdir()
            with monitor.process_guard(root / '.monitor', monitor.WATCH_GUARD):
                with self.assertRaises(monitor.MonitorBusy):
                    with monitor.process_guard(root / '.monitor', monitor.WATCH_GUARD):
                        self.fail('second writer acquired the guard')
            with monitor.process_guard(root / '.monitor', monitor.WATCH_GUARD):
                pass

    def run_supervisor(self, child_seconds):
        """Drive supervise_locked with fake children and a fake clock; returns (exit code, children run)."""
        from unittest.mock import patch
        clock = [1000.0]
        runs = []
        with tempfile.TemporaryDirectory(dir=Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve()) as tmp:
            root = Path(tmp)
            directory = root / '.monitor'
            directory.mkdir()

            class Child:
                pid = 4242

                def __init__(self, *_args, **_kwargs):
                    pass

                def wait(self):
                    seconds = child_seconds[len(runs)] if len(runs) < len(child_seconds) else None
                    runs.append(seconds)
                    if seconds is None:
                        (directory / monitor.STOP).touch()
                        return 0
                    clock[0] += seconds
                    return 1

            def sleep(seconds):
                clock[0] += seconds

            with patch.object(monitor.subprocess, 'Popen', Child), \
                    patch.object(monitor.time, 'monotonic', lambda: clock[0]), \
                    patch.object(monitor.time, 'sleep', sleep):
                code = monitor.supervise_locked(root, directory, 'worker', root / 'home')
        return code, len(runs)

    def test_supervisor_restart_count_resets_after_a_healthy_run(self):
        code, children = self.run_supervisor([monitor.HEALTHY_SECONDS + 1] * 9)
        self.assertEqual((code, children), (0, 10), 'long-lived children never exhaust the supervisor')

    def test_supervisor_still_gives_up_on_quick_repeated_failures(self):
        code, children = self.run_supervisor([1] * 9)
        self.assertEqual((code, children), (4, monitor.MAX_RESTARTS + 1))

    def test_supervisor_dry_run_flag_is_rejected_before_start(self):
        from unittest.mock import patch
        with patch.object(sys, 'argv', ['monitor.py', '--root', 'unused', '--supervise', '--dry-run']), \
                patch.object(monitor, 'main_async') as main_async:
            with self.assertRaises(SystemExit) as error:
                monitor.main()
        self.assertEqual(error.exception.code, 2)
        main_async.assert_not_called()


class RpcBounds(unittest.TestCase):
    def test_a_silent_gateway_returns_an_error_instead_of_hanging(self):
        class SilentWS:
            async def send(self, *_args, **_kwargs):
                return None

            async def recv(self):
                await asyncio.sleep(30)
                return '{}'

        gateway = monitor.Gateway(SilentWS())
        result, error = asyncio.run(gateway.rpc('session.resume', timeout=0.05, session_id='x'))
        self.assertIsNone(result)
        self.assertIn('no response', error)

    def test_a_stalled_send_shares_the_same_request_deadline(self):
        class BlockedWS:
            async def send(self, *_args):
                await asyncio.sleep(30)

        async def request():
            return await asyncio.wait_for(monitor.Gateway(BlockedWS()).rpc('session.resume', timeout=0.02), 0.25)

        result, error = asyncio.run(request())
        self.assertIsNone(result)
        self.assertIn('no response', error)

    def test_unsolicited_frames_do_not_extend_the_request_deadline(self):
        class ChattyWS:
            async def send(self, *_args):
                pass

            async def recv(self):
                await asyncio.sleep(0.01)
                return '{"event":"progress"}'

        async def request():
            return await asyncio.wait_for(monitor.Gateway(ChattyWS()).rpc('session.resume', timeout=0.08), 0.5)

        result, error = asyncio.run(request())
        self.assertIsNone(result)
        self.assertIn('no response', error)

    def test_a_broken_socket_returns_an_error(self):
        class BrokenWS:
            async def send(self, *_args, **_kwargs):
                raise OSError('gateway went away')

            async def recv(self):
                return '{}'

        result, error = asyncio.run(monitor.Gateway(BrokenWS()).rpc('session.resume', session_id='x'))
        self.assertIsNone(result)

    def test_a_matching_response_is_returned(self):
        class AnsweringWS:
            async def send(self, *_args, **_kwargs):
                return None

            async def recv(self):
                return json.dumps({'id': 1, 'result': {'running': False}})

        result, error = asyncio.run(monitor.Gateway(AnsweringWS()).rpc('session.resume', session_id='x'))
        self.assertEqual(result, {'running': False})
        self.assertIsNone(error)


if __name__ == '__main__':
    unittest.main()
