"""One-shot owner run timer: signed duration, exact-run binding, draining, expiry, STOP dominance.

Synthetic only: disposable desks under TMPDIR, a fake Hermes store and a fake gateway; no model,
no live desk, no real owner key or ledger (ETHOS_OWNER_HOME points at a scratch folder).
"""
import asyncio
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import monitor  # noqa: E402
import objectives  # noqa: E402
import owner_controls  # noqa: E402
from test_owner_controls import OwnerControlsBase, WORKER  # noqa: E402

INTAKE = 'local-' + 'b' * 64
OBJECTIVES = HERE.parent / 'objectives.py'
OWNER = {'channel': 'visualizer', 'file': 'fixture.json'}


class SignedTimer(OwnerControlsBase):
    """The owner's signed visualizer control carries the duration inside its signature."""

    def setUp(self):
        super().setUp()
        owner_controls.init_owner_key(self.root, self.home)
        self.apply()  # first sight: the chat cursor is set past history
        self.folder = self.root / '.monitor' / 'owner-controls'

    def sign(self, action='start', minutes=None, now=None):
        return owner_controls.sign_control(self.root, action, self.home, duration_minutes=minutes, now=now)

    def test_a_timed_start_on_an_unheld_desk_runs_with_a_deadline_fixed_at_apply_time(self):
        self.sign(minutes=30)
        applied_at = time.time()
        result = self.apply(now=applied_at)
        self.assertEqual([r['action'] for r in result['applied']], ['start'])
        run = self.run_state()
        self.assertEqual((run['enabled'], run['owner_hold'], run['set_by']), (True, False, 'owner:visualizer'))
        self.assertEqual(run['timer']['minutes'], 30)
        self.assertEqual(run['timer']['started_at'], applied_at)
        self.assertEqual(run['timer']['deadline'], applied_at + 1800)
        self.assertRegex(run['timer']['deadline_utc'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
        self.assertRegex(run['run_id'], r'^[0-9a-f]{32}$')
        self.assertEqual(run['owner_input']['duration_minutes'], 30)
        before = self.run_state()
        self.apply(now=applied_at + 120)  # later cycles never move the deadline
        self.assertEqual(self.run_state(), before)
        self.assertFalse(self.ledger()['stopped'])

    def test_a_timed_start_releases_an_owner_hold(self):
        self.held()
        self.sign(minutes=5)
        self.apply()
        run = self.run_state()
        self.assertEqual((run['enabled'], run['owner_hold'], run['timer']['minutes']), (True, False, 5))
        self.assertFalse(self.ledger()['stopped'])

    def test_an_untimed_start_without_a_hold_or_timer_is_still_refused(self):
        self.sign()
        result = self.apply()
        self.assertEqual(result['refused'][0]['reason'], 'no owner hold in force')
        self.assertFalse(self.run_state()['enabled'])

    def test_invalid_durations_are_refused_when_signing(self):
        for bad in (0, -5, 10081, 1.5, True, '30', 10**9):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'duration-minutes'):
                self.sign(minutes=bad)
        with self.assertRaisesRegex(ValueError, 'only to --action start'):
            self.sign('stop', minutes=10)
        self.assertEqual(list(self.folder.glob('*.json')), [])
        self.sign(minutes=10080)  # one week is the ceiling, inclusive

    def test_cli_rejects_a_non_integer_duration(self):
        script = HERE.parent / 'owner_controls.py'
        for bad in ('1.5', 'ten', ''):
            done = subprocess.run([sys.executable, '-B', str(script), '--root', str(self.root), '--hermes-home',
                                   str(self.home), 'sign-control', '--action', 'start', '--duration-minutes', bad],
                                  capture_output=True, text=True, env=dict(os.environ))
            self.assertNotEqual(done.returncode, 0)
        done = subprocess.run([sys.executable, '-B', str(script), '--root', str(self.root), '--hermes-home',
                               str(self.home), 'sign-control', '--action', 'start', '--duration-minutes', '0'],
                              capture_output=True, text=True, env=dict(os.environ))
        self.assertEqual(done.returncode, 1)
        self.assertIn('whole number from 1 to 10080', done.stderr)
        done = subprocess.run([sys.executable, '-B', str(script), '--root', str(self.root), '--hermes-home',
                               str(self.home), 'sign-control', '--action', 'start', '--duration-minutes', '45'],
                              capture_output=True, text=True, env=dict(os.environ))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)['duration_minutes'], 45)

    def reject(self, path, reason):
        result = self.apply()
        self.assertEqual(result['applied'], [])
        self.assertEqual(result['refused'][-1]['reason'], reason)
        self.assertTrue((self.folder / 'rejected' / path.name).exists())

    def test_the_duration_cannot_be_changed_added_or_removed_after_signing(self):
        cases = (lambda d: d.update(duration_minutes=600),  # extended
                 lambda d: d.pop('duration_minutes'),  # timer removed: indefinite
                 )
        for change in cases:
            path = self.sign(minutes=30)
            data = json.loads(path.read_text())
            change(data)
            path.write_text(json.dumps(data))
            self.reject(path, 'bad signature')
            self.assertFalse(self.run_state()['enabled'])
        self.held()
        path = self.sign()  # an untimed start given a duration afterwards
        data = json.loads(path.read_text())
        data['duration_minutes'] = 5
        path.write_text(json.dumps(data))
        self.reject(path, 'bad signature')
        self.assertTrue(self.run_state()['owner_hold'])

    def test_a_correctly_signed_but_invalid_duration_or_timed_stop_is_refused(self):
        key = owner_controls.default_key_path(self.root).read_bytes()
        desk = owner_controls.desk_id(self.root)
        self.folder.mkdir(parents=True, exist_ok=True)
        for n, (action, minutes, reason) in enumerate((('start', 0, 'invalid run duration'),
                                                       ('start', 99999, 'invalid run duration'),
                                                       ('stop', 5, 'a run duration is only valid on a start'))):
            nonce, issued = f'{n:032x}', time.time()
            record = {'action': action, 'desk_id': desk, 'issued_at': issued, 'nonce': nonce,
                      'duration_minutes': minutes,
                      'mac': owner_controls.control_mac(key, action, desk, issued, nonce, minutes)}
            path = self.folder / f'{time.time_ns()}.json'
            path.write_text(json.dumps(record))
            self.reject(path, reason)
        self.assertFalse(self.run_state()['owner_hold'])
        self.assertFalse(self.run_state()['enabled'])

    def test_a_newer_run_replaces_the_run_id_so_the_old_deadline_does_nothing(self):
        t0 = time.time()
        self.sign(minutes=10)
        self.apply(now=t0)
        run_a = self.run_state()
        self.sign()  # Run B, indefinite, signed before A expires
        self.apply(now=t0 + 60)
        run_b = self.run_state()
        self.assertNotEqual(run_b['run_id'], run_a['run_id'])
        self.assertNotIn('timer', run_b)
        self.assertIsNone(objectives.expire_timer(self.root, run_a['run_id'], t0 + 10 * 60 + 5))
        self.assertEqual(self.run_state(), run_b)
        self.assertEqual(objectives.timer_state(run_b, t0 + 99999)['state'], 'none')
        # Run C, timed again: A's id still does nothing; C's own deadline governs.
        self.sign(minutes=20)
        self.apply(now=t0 + 120)
        run_c = self.run_state()
        late = t0 + 120 + 20 * 60 + 1
        self.assertIsNone(objectives.expire_timer(self.root, run_a['run_id'], late))
        self.assertIsNone(objectives.expire_timer(self.root, run_c['run_id'], late - 2))  # not yet
        expired = objectives.expire_timer(self.root, run_c['run_id'], late)['run']
        self.assertEqual((expired['enabled'], expired['owner_hold'], expired['set_by'], expired['reason']),
                         (False, False, f"timer:{run_c['run_id']}", 'timer expired'))

    def test_an_owner_chat_start_during_a_timed_run_makes_it_indefinite(self):
        self.sign(minutes=10)
        self.apply()
        timed = self.run_state()
        self.desktop('start')
        self.assertEqual([r['action'] for r in self.apply()['applied']], ['start'])
        run = self.run_state()
        self.assertNotEqual(run['run_id'], timed['run_id'])
        self.assertNotIn('timer', run)
        self.assertEqual(run['set_by'], 'owner:hermes-desktop:worker-chat')

    def test_after_expiry_only_a_new_owner_start_runs_again_and_the_ledger_never_saw_a_stop(self):
        t0 = time.time()
        self.sign(minutes=1)
        self.apply(now=t0)
        run_id = self.run_state()['run_id']
        objectives.expire_timer(self.root, run_id, t0 + 61)
        self.apply(now=t0 + 62)
        self.assertFalse(self.ledger()['stopped'], 'expiry is not adopted as an owner STOP')
        self.assertFalse(self.run_state()['owner_hold'])
        with self.assertRaisesRegex(ValueError, 'timer expired'):
            objectives.resume(self.root, 'carry on', WORKER, None)
        self.sign()  # an untimed owner start after expiry: allowed, since it replaces a timed run
        self.apply(now=t0 + 70)
        run = self.run_state()
        self.assertEqual((run['enabled'], run['owner_hold']), (True, False))
        self.assertNotEqual(run['run_id'], run_id)
        self.assertNotIn('timer', run)

    def test_stop_dominates_in_every_phase(self):
        for phase in ('running', 'draining', 'expired'):
            with self.subTest(phase=phase):
                t0 = time.time()
                self.sign(minutes=1)  # a timed start also releases the previous phase's STOP
                self.apply(now=t0)
                run_id = self.run_state()['run_id']
                self.assertTrue(self.run_state()['enabled'])
                if phase == 'draining':
                    objectives.set_task(self.root, 'taken', None, 'open', [], [], False)
                    self.assertEqual(objectives.timer_state(self.run_state(), t0 + 61)['state'], 'draining')
                    self.assertIsNone(objectives.expire_timer(self.root, run_id, t0 + 61), 'open task drains')
                if phase == 'expired':
                    self.assertIsNotNone(objectives.expire_timer(self.root, run_id, t0 + 61))
                self.desktop('stop')
                self.assertEqual([r['action'] for r in self.apply()['applied']], ['stop'])
                run = self.run_state()
                self.assertEqual((run['enabled'], run['owner_hold']), (False, True))
                self.assertNotIn('timer', run)
                self.assertTrue(self.ledger()['stopped'])
                # The old timer never touches the STOP, at or long after its deadline.
                for later in (t0 + 60, t0 + 61, t0 + 10**6):
                    self.assertIsNone(objectives.expire_timer(self.root, run_id, later))
                self.assertEqual(objectives.timer_state(self.run_state(), t0 + 10**6), {'state': 'none'})
                self.apply()
                self.assertTrue(self.run_state()['owner_hold'])
                self.assertTrue(self.ledger()['stopped'])
                if phase == 'draining':  # the task stays recorded under the STOP; close it for the next phase
                    objectives.set_task(self.root, 'taken', None, None, [], [], True, no_order=True)

    def test_a_start_recovered_after_a_crash_keeps_the_deadline_it_was_first_given(self):
        self.held()
        self.sign(minutes=15)
        applied_at = time.time()
        with patch.object(owner_controls.objectives, 'owner_release', side_effect=OSError('crash')):
            with self.assertRaises(OSError):
                self.apply(now=applied_at)
        self.assertEqual(self.ledger()['pending_start']['duration_minutes'], 15)
        self.apply(now=applied_at + 500)
        self.assertEqual(self.run_state()['timer']['deadline'], applied_at + 900)

    def test_an_unheld_start_recovered_after_a_crash_keeps_its_run_and_deadline(self):
        self.sign(minutes=15)
        applied_at = time.time()
        with patch.object(owner_controls.objectives, 'owner_start_unheld', side_effect=OSError('crash')):
            with self.assertRaises(OSError):
                self.apply(now=applied_at)  # crash before the desk write
        pending = self.ledger()['pending_start']
        self.assertEqual((pending['applied_at'], pending['duration_minutes']), (applied_at, 15))
        self.assertIn(pending['nonce'], self.ledger()['nonces'])
        self.assertFalse(self.run_state()['enabled'])
        result = self.apply(now=applied_at + 500)
        self.assertTrue(result['applied'][0]['recovered'])
        self.assertEqual(self.run_state()['timer']['deadline'], applied_at + 900)
        self.assertNotIn('pending_start', self.ledger())

        # A crash after the desk write but before the receipt is recorded: not applied a second time.
        later = applied_at + 600
        self.sign(minutes=20, now=later)
        real = objectives.owner_start_unheld

        def write_then_crash(*args, **kwargs):
            real(*args, **kwargs)
            raise OSError('crash')

        with patch.object(owner_controls.objectives, 'owner_start_unheld', side_effect=write_then_crash):
            with self.assertRaises(OSError):
                self.apply(now=later)
        written = self.run_state()
        self.assertEqual(written['timer']['deadline'], later + 1200)
        self.apply(now=later + 300)
        self.assertEqual(self.run_state(), written, 'same run id and deadline after recovery')
        starts = [r for r in self.ledger()['applied'] if r.get('action') == 'start']
        self.assertEqual(len(starts), 2)
        self.assertNotIn('pending_start', self.ledger())

    def test_a_stop_after_a_crashed_unheld_start_wins(self):
        self.sign(minutes=15)
        with patch.object(owner_controls.objectives, 'owner_start_unheld', side_effect=OSError('crash')):
            with self.assertRaises(OSError):
                self.apply()
        objectives.stop(self.root, 'owner STOP by hand')
        result = self.apply()
        self.assertIn('superseded', result['refused'][0]['reason'])
        self.assertTrue(self.run_state()['owner_hold'])
        self.assertNotIn('pending_start', self.ledger())

    def test_status_commands_show_the_timer(self):
        self.sign(minutes=30)
        self.apply()
        env = dict(os.environ)
        out = subprocess.run([sys.executable, '-B', str(OBJECTIVES), '--root', str(self.root), 'status'],
                             capture_output=True, text=True, check=True, env=env)
        timer = json.loads(out.stdout)['run_timer']
        self.assertEqual((timer['state'], timer['minutes']), ('running', 30))
        self.assertTrue(1700 < timer['remaining_seconds'] <= 1800)
        out = subprocess.run([sys.executable, '-B', str(HERE.parent / 'owner_controls.py'), '--root',
                              str(self.root), '--hermes-home', str(self.home), 'status'],
                             capture_output=True, text=True, check=True, env=env)
        self.assertEqual(json.loads(out.stdout)['run_timer']['state'], 'running')


class RoleCannotTouchTheTimer(OwnerControlsBase):
    """The Worker's own commands keep the owner's run id and deadline; none can set or extend one."""

    def timed(self, minutes=10, applied_at=None):
        self.apply()
        objectives.owner_start_unheld(self.root, OWNER, minutes, time.time() if applied_at is None else applied_at)
        return self.run_state()

    def test_objectives_cli_run_has_no_duration(self):
        done = subprocess.run([sys.executable, '-B', str(OBJECTIVES), '--root', str(self.root), 'run',
                               '--reason', 'x', '--session', WORKER, '--duration-minutes', '600'],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 2)
        self.assertIn('unrecognized arguments', done.stderr)

    def test_role_run_pause_and_idle_resume_keep_the_deadline(self):
        run = self.timed()
        resumed = objectives.resume(self.root, 'more work', WORKER, None)['run']
        self.assertEqual((resumed['run_id'], resumed['timer']), (run['run_id'], run['timer']))
        self.assertTrue(resumed['set_by'].startswith('role:worker:'))
        paused = objectives.pause(self.root, 'nothing to do', WORKER)
        self.assertEqual((paused['run']['run_id'], paused['run']['timer']), (run['run_id'], run['timer']))
        back = objectives.idle_resume(self.root, paused['revision'], 'new work')
        self.assertEqual((back['run']['run_id'], back['run']['timer']), (run['run_id'], run['timer']))
        operator_ref = objectives.resume(self.root, 'operator ref', None, 'owner said go')['run']
        self.assertEqual(operator_ref['timer'], run['timer'])

    def test_after_the_deadline_no_idle_resume_new_task_or_parked_task(self):
        run = self.timed(minutes=1, applied_at=time.time() - 120)
        self.assertEqual(objectives.timer_state(run)['state'], 'draining')
        with self.assertRaisesRegex(ValueError, 'no new task'):
            objectives.set_task(self.root, 'new', None, 'open', [], [], False)
        paused = objectives.pause(self.root, 'idle', WORKER)
        self.assertIsNone(objectives.idle_resume(self.root, paused['revision'], 'new mail'))

    def test_work_already_taken_may_finish_after_the_deadline(self):
        self.timed(minutes=1)
        objectives.set_task(self.root, 'taken', None, 'open', [], [], False)
        data = objectives.load(self.root)
        data['run']['timer']['deadline'] -= 3600  # the deadline passes while the task is open
        (self.root / objectives.RECORD).write_text(json.dumps(data))
        objectives.checkpoint(self.root, 'taken', 'save the report', WORKER)
        objectives.set_task(self.root, 'taken', None, 'waiting', [], ['reply'], False)
        objectives.set_task(self.root, 'taken', None, None, [], [], True, no_order=True)
        with self.assertRaisesRegex(ValueError, 'no new task'):
            objectives.set_task(self.root, 'next', None, 'open', [], [], False)

    def test_an_open_task_cannot_take_a_new_order_after_the_deadline(self):
        self.timed(minutes=1)
        archived_order(self.root, '000001')
        objectives.set_task(self.root, 'taken', 'work-orders/000001/order.md', 'open', [], [], False)
        data = objectives.load(self.root)
        data['run']['timer']['deadline'] -= 3600
        (self.root / objectives.RECORD).write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'different work order'):
            objectives.set_task(self.root, 'taken', 'work-orders/000002/order.md', 'open', [], [], False)
        with self.assertRaisesRegex(ValueError, 'different work order'):
            objectives.set_task(self.root, 'taken', '000002', None, [], [], True)
        self.assertEqual(objectives.load(self.root)['current_task']['order'], 'work-orders/000001/order.md')
        objectives.set_task(self.root, 'taken', '000001', 'waiting', [], ['reply'], False)  # same order
        objectives.set_task(self.root, 'taken', 'work-orders/000001/order.md', None, [], [], True)

    def test_draining_ends_at_the_grace_cap_and_leaves_the_task_open(self):
        run = self.timed(minutes=1)
        objectives.set_task(self.root, 'taken', None, 'open', [], [], False)  # taken before the deadline
        cap = run['timer']['deadline'] + objectives.TIMER_DRAIN_GRACE_SECONDS
        self.assertEqual(objectives.TIMER_DRAIN_GRACE_SECONDS, 1800)
        self.assertIsNone(objectives.expire_timer(self.root, run['run_id'], cap - 0.001))
        self.assertIsNone(objectives.expire_timer(self.root, 'e' * 32, cap), 'only the exact run')
        expired = objectives.expire_timer(self.root, run['run_id'], cap)
        self.assertEqual((expired['run']['enabled'], expired['run']['owner_hold'], expired['run']['set_by']),
                         (False, False, f"timer:{run['run_id']}"))
        self.assertEqual(expired['current_task']['state'], 'open', 'nothing is lost')

    def test_the_grace_cap_never_touches_a_hold(self):
        run = self.timed(minutes=1)
        objectives.set_task(self.root, 'taken', None, 'open', [], [], False)
        objectives.stop(self.root, 'owner STOP')
        self.assertIsNone(objectives.expire_timer(self.root, run['run_id'], 10**9))
        self.assertTrue(self.run_state()['owner_hold'])

    def test_a_non_finite_deadline_is_no_timer(self):
        run = self.timed(minutes=1)
        for bad in (float('inf'), float('-inf'), float('nan'), 1e20, 253402300799, -5):
            with self.subTest(bad=bad):
                data = objectives.load(self.root)
                data['run']['timer']['deadline'] = bad
                (self.root / objectives.RECORD).write_text(json.dumps(data))
                state = self.run_state()
                self.assertEqual(objectives.timer_state(state), {'state': 'none'})
                self.assertFalse(objectives.timer_blocks_new_work(state))
                self.assertIsNone(objectives.expire_timer(self.root, run['run_id']))
                self.assertEqual(owner_controls.desk_timer(self.root), {'state': 'none'})

    def test_clock_edges(self):
        run = self.timed(minutes=1, applied_at=1000.0)
        deadline = run['timer']['deadline']
        self.assertEqual(deadline, 1060.0)
        self.assertEqual(objectives.timer_state(run, deadline - 0.001)['state'], 'running')
        self.assertEqual(objectives.timer_state(run, deadline)['state'], 'draining')  # exactly at the deadline
        self.assertIsNone(objectives.expire_timer(self.root, run['run_id'], deadline - 0.001))
        self.assertIsNotNone(objectives.expire_timer(self.root, run['run_id'], deadline))
        self.assertIsNone(objectives.expire_timer(self.root, run['run_id'], deadline + 1), 'expires once')
        self.assertEqual(objectives.timer_state(self.run_state(), deadline + 1)['state'], 'expired')

    def test_a_hand_edited_timer_on_a_held_desk_means_nothing(self):
        self.held()
        data = objectives.load(self.root)
        data['run'].update(run_id='f' * 32, timer={'minutes': 1, 'deadline': 0})
        (self.root / objectives.RECORD).write_text(json.dumps(data))
        self.assertEqual(objectives.timer_state(self.run_state()), {'state': 'none'})
        self.assertIsNone(objectives.expire_timer(self.root, 'f' * 32))
        self.assertTrue(self.run_state()['owner_hold'])


class TimerMonitor(unittest.TestCase):
    """The monitor reads the deadline from the desk every cycle: draining, then expiry, never new work."""

    def setUp(self):
        temp = Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve()
        scratch = tempfile.TemporaryDirectory(dir=temp)
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        owner = tempfile.TemporaryDirectory(dir=temp)
        self.addCleanup(owner.cleanup)
        env = patch.dict(os.environ, {'ETHOS_OWNER_HOME': owner.name})
        env.start()
        self.addCleanup(env.stop)
        build_fixture(self.root)
        self.home = self.root / 'home'
        self.db = self.home / 'state.db'

    def timed(self, minutes, applied_at):
        return objectives.owner_start_unheld(self.root, OWNER, minutes, applied_at)['run']

    def once(self, role='worker', gw=None, dry_run=False):
        gw = gw or Gateway()
        return gw, asyncio.run(monitor.run_once(self.root, role, gw, self.home, dry_run=dry_run))

    def test_while_running_new_work_is_still_offered(self):
        self.timed(10, time.time())
        item(self.root, '000001')
        gw, record = self.once('intake')
        self.assertTrue(record['submitted'])
        self.assertEqual(record['run_timer']['state'], 'running')

    def test_draining_offers_no_new_item_or_order_but_wakes_the_open_task_then_expires(self):
        run = self.timed(1, time.time() - 120)  # deadline passed while a task taken earlier is open
        data = objectives.load(self.root)
        data['current_task'] = {'id': 'taken', 'state': 'open', 'order': None}
        (self.root / objectives.RECORD).write_text(json.dumps(data))
        item(self.root, '000002')
        archived_order(self.root, '000003')
        gw, record = self.once('intake')
        self.assertEqual((record['action'], record['reason'], gw.submits), ('wait', 'no confirmed eligible work', []))
        self.assertEqual(record['run_timer']['state'], 'draining')
        with patch.object(monitor, 'turn_end', return_value=('completed', 'adm-9')):
            gw, record = self.once('worker')
        self.assertTrue(record['submitted'], record)
        self.assertEqual(record['identity'], 'worker:task:taken')
        self.assertIn("run timer has reached its deadline", gw.submits[0][1]['text'])
        self.assertEqual(record['run_timer']['state'], 'draining')
        self.assertTrue(objectives.load(self.root)['run']['enabled'])
        # The Worker closes the task; the next Worker cycle expires the run and offers nothing new.
        settle(self.db, gw.submits[0][1]['input_id'], 'adm-1')
        objectives.set_task(self.root, 'taken', None, None, [], [], True, no_order=True)
        gw, record = self.once('worker')
        self.assertEqual(gw.submits, [])
        self.assertEqual(record['run_timer']['state'], 'expired')
        after = objectives.load(self.root)['run']
        self.assertEqual((after['enabled'], after['owner_hold'], after['set_by'], after['reason']),
                         (False, False, f"timer:{run['run_id']}", 'timer expired'))
        for role in ('intake', 'worker'):
            gw, record = self.once(role)
            self.assertEqual(gw.submits, [])
            self.assertIn('run is off', record['reason'])

    def test_a_running_worker_turn_is_not_cut_off_by_expiry(self):
        self.timed(1, time.time() - 120)
        gw, record = self.once('worker', gw=Gateway(running=True))
        self.assertEqual(record['run_timer']['state'], 'draining')
        self.assertIn('waiting_for', record['run_timer'])
        self.assertTrue(objectives.load(self.root)['run']['enabled'])
        gw, record = self.once('worker')
        self.assertEqual(record['run_timer']['state'], 'expired')

    def test_the_grace_cap_expires_past_an_open_task_and_an_active_turn(self):
        run = self.timed(1, time.time() - 2 * 3600)
        data = objectives.load(self.root)
        data['current_task'] = {'id': 'taken', 'state': 'open', 'order': None}
        (self.root / objectives.RECORD).write_text(json.dumps(data))
        gw, record = self.once('worker', gw=Gateway(running=True))
        self.assertEqual(gw.submits, [])
        self.assertEqual(record['run_timer']['state'], 'expired')
        after = objectives.load(self.root)
        self.assertEqual((after['run']['enabled'], after['run']['set_by']), (False, f"timer:{run['run_id']}"))
        self.assertEqual(after['current_task']['state'], 'open')

    def test_dry_run_reports_but_never_expires(self):
        self.timed(1, time.time() - 120)
        _, record = self.once('worker', dry_run=True)
        self.assertTrue(record['run_timer']['would_expire'])
        self.assertTrue(objectives.load(self.root)['run']['enabled'])
        self.assertFalse((self.root / '.monitor' / 'state.json').exists())

    def test_an_admission_boundary_refuses_new_work_if_the_deadline_passes_mid_cycle(self):
        self.timed(10, time.time())
        item(self.root, '000004')
        real = objectives.timer_blocks_new_work
        calls = []

        def passes_at_boundary(run, now=None):
            calls.append(1)
            return len(calls) > 2 or real(run, now)  # two observations see it running; the boundary does not

        with patch.object(monitor.objectives, 'timer_blocks_new_work', side_effect=passes_at_boundary):
            gw, record = self.once('intake')
        self.assertEqual(gw.submits, [])
        self.assertIn('admission boundary', record['reason'])

    def test_a_restarted_monitor_after_long_downtime_expires_without_waking_new_work(self):
        run = self.timed(1, time.time() - 6 * 3600)
        item(self.root, '000005')
        archived_order(self.root, '000006')
        for role in ('intake', 'worker'):
            fresh = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '--isolated-cycle',
                                    str(self.root), role], capture_output=True, text=True, timeout=30,
                                   env=dict(os.environ))
            self.assertEqual(fresh.returncode, 0, fresh.stderr)
            out = json.loads(fresh.stdout)
            self.assertEqual(out['submits'], 0, out)
            self.assertEqual(out['record']['reason'], 'no confirmed eligible work', out)  # never even offered
        self.assertEqual(out['record']['run_timer']['state'], 'expired')
        self.assertEqual(objectives.load(self.root)['run']['set_by'], f"timer:{run['run_id']}")

    def test_monitor_status_shows_the_timer(self):
        self.timed(5, time.time())
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            monitor.status(self.root)
        timer = json.loads(out.getvalue())['run_timer']
        self.assertEqual((timer['state'], timer['minutes']), ('running', 5))


# --- fixtures ------------------------------------------------------------------------------------

class Gateway:
    def __init__(self, running=False):
        self.calls, self.running, self.transport_failed = [], running, False

    async def rpc(self, method, **params):
        self.calls.append((method, params))
        if method == 'session.resume':
            return {'session_id': params['session_id'], 'running': self.running, 'pending': [],
                    'open_requests': [], 'prompts': []}, None
        if method == 'prompt.submit':
            return {'admission_id': f'adm-{len(self.calls)}'}, None
        return None, {'message': 'invalid_params'}

    async def close(self):
        pass

    @property
    def submits(self):
        return [c for c in self.calls if c[0] == 'prompt.submit']


def build_fixture(root: Path) -> None:
    (root / 'role-bindings.json').write_text(json.dumps(
        {'schema': 'ethos.role-bindings.v1',
         'roles': {'worker': {'session_id': WORKER}, 'intake': {'session_id': INTAKE},
                   'director': {'session_id': 'local-' + 'c' * 64},
                   'continuity': {'session_id': 'local-' + 'd' * 64}}}))
    objectives.prepare(root, 'Synthetic timer fixture.', 'rolling')
    home = root / 'home'
    home.mkdir()
    with closing(sqlite3.connect(home / 'state.db')) as conn, conn:
        conn.executescript('''
            CREATE TABLE session_admissions (seq INTEGER PRIMARY KEY, admission_id TEXT,
                request_id TEXT, target_session_id TEXT, status TEXT, outcome TEXT, generation INTEGER);
            CREATE TABLE sessions (id TEXT, last_activity_at REAL);
            CREATE TABLE messages (session_id TEXT, role TEXT);
        ''')


def settle(db: Path, request: str, admission: str) -> None:
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute('INSERT INTO session_admissions VALUES (NULL, ?, ?, ?, ?, ?, ?)',
                     (admission, request, WORKER, 'terminal', 'completed', 2))


def item(root: Path, number: str) -> None:
    d = root / 'inbox' / number
    d.mkdir(parents=True)
    (d / 'message.eml').write_text('fixture')
    (d / 'source.json').write_text(json.dumps({'number': number, 'source': 'desk-drop', 'source_id': number}))


def archived_order(root: Path, number: str) -> None:
    d = root / 'originals' / number
    d.mkdir(parents=True)
    (d / 'source.json').write_text(json.dumps({'number': number, 'source': 'desk-drop'}))
    order = root / 'work-orders' / number / 'order.md'
    order.parent.mkdir(parents=True)
    order.write_text(f'# Work order {number}\n\nWork requested: Yes.\n\nEND OF ORDER\n')
    record = monitor.publication.package_record(root, number)  # as the spool records it (ECH-6)
    (d / 'package.json').write_text(json.dumps(record))


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--isolated-cycle':
        # A fresh process: nothing carried over in memory, the deadline is read from the desk.
        desk = Path(sys.argv[2]).resolve(strict=True)
        if desk.parent != Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve(strict=True):
            raise ValueError('cycle fixture must be in the test scratch directory')
        gateway = Gateway()
        record = asyncio.run(monitor.run_once(desk, sys.argv[3], gateway, desk / 'home', dry_run=False))
        print(json.dumps({'record': record, 'submits': len(gateway.submits)}))
    else:
        unittest.main()
