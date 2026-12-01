"""Setup.cmd --start (setup/start.py): order, single instances, STOP kept, failures, no key in the output.

No Hermes, Docker, gateway, model or background process is used: enroll.py, the `hermes` config reads,
the gateway, the Hermes stores and the spawned processes are replaced by fakes. objectives.py and
owner_controls.py really run against a disposable desk and a disposable owner folder.
"""
import argparse
import asyncio
import contextlib
import importlib.util
import io
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
ETHOS = REPO / 'runtime' / 'ethos'
sys.path.insert(0, str(ETHOS))
import monitor  # noqa: E402
import objectives  # noqa: E402
import owner_controls  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(f'{name}_start_under_test', REPO / 'setup' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bootstrap, start = load('bootstrap'), load('start')
ROLES = start.ROLES
SIDS = {role: 'local-' + f'{i + 40:064x}' for i, role in enumerate(ROLES)}
PROFILE = {role: ('default' if role != 'intake' else start.INTAKE_PROFILE) for role in ROLES}
FULL = {'file': ['patch', 'read_file', 'search_files', 'write_file'], 'terminal': ['terminal'], 'web': ['web_search']}


class FakeHermes:
    """The two profiles' stores (real SQLite files) and a gateway per profile that admits and settles turns."""

    def __init__(self, home: Path, desk: Path):
        self.home, self.desk = home, desk
        self.submits, self.outcome, self.raise_on_submit, self.busy = [], {}, set(), {}
        self.settings = {}
        for profile in ('default', start.INTAKE_PROFILE):
            db = self.db(profile)
            db.parent.mkdir(parents=True, exist_ok=True)
            with contextlib.closing(sqlite3.connect(db)) as con, con:
                con.execute('create table sessions (id text, last_activity_at real, user_id text)')
                con.execute('create table state_meta (key text primary key, value text)')
                con.execute('create table session_admissions (seq integer primary key, admission_id text, '
                            'target_session_id text, request_id text, status text, outcome text, generation int, '
                            'principal_id text, payload_json text)')
                con.execute('create table messages (id integer primary key, session_id text, role text, content text, '
                            'active int default 1, timestamp real, platform_message_id text, display_kind text, '
                            'display_metadata text)')
                for role in ROLES:
                    if PROFILE[role] == profile:
                        con.execute('insert into sessions values (?, ?, ?)', (SIDS[role], time.time(), 'sid:owner'))

    def db(self, profile):
        return self.home / 'state.db' if profile == 'default' else self.home / 'profiles' / profile / 'state.db'

    def role_of(self, sid):
        return next(role for role in ROLES if SIDS[role] == sid)

    def info(self, role):
        tools = {'file': FULL['file']} if role == 'intake' else FULL
        cwd = self.desk if role == 'worker' else self.desk / 'roles' / role
        return {'provider': 'openrouter', 'model': 'deepseek/deepseek-v4.1-flash', 'reasoning_effort': 'high',
                'title': f'title-{role}', 'cwd': str(cwd), 'tools': tools, 'source': 'cli'}

    def gateway(self, profile):
        fake = self

        class Gateway:
            transport_failed = False

            async def rpc(self, method, timeout=30.0, **params):
                sid = params['session_id']
                role = fake.role_of(sid)
                assert PROFILE[role] == profile, (role, profile)
                if method == 'session.info':
                    return fake.info(role), None
                if method == 'session.resume':
                    busy = fake.busy.get(role, {})
                    return {'session_id': sid, 'running': busy.get('running', False), 'pending': [],
                            'prompts': busy.get('prompts', []), 'open_requests': []}, None
                assert method == 'prompt.submit', method
                fake.submits.append((role, params['input_id'], params['text']))
                if role in fake.raise_on_submit:
                    raise ConnectionResetError('transport lost')
                outcome = fake.outcome.get(role, 'completed')
                with contextlib.closing(sqlite3.connect(fake.db(profile))) as con, con:
                    con.execute('insert into session_admissions (admission_id, target_session_id, request_id, status, '
                                'outcome, generation) values (?, ?, ?, ?, ?, ?)',
                                (f'adm-{len(fake.submits)}', sid, params['input_id'], 'terminal', outcome, 1))
                    con.execute('insert into state_meta (key, value) values (?, ?)',
                                (f'gateway.admission.result.v1.adm-{len(fake.submits)}',
                                 json.dumps({'result': {'final_response': f'{role}: enrolled. No access problem.'}})))
                    # A different transcript line must not count for this admission.
                    con.execute('insert into messages (session_id, role, content, timestamp) values (?, ?, ?, ?)',
                                (sid, 'assistant', 'An unrelated later transcript message.', time.time()))
                return {'admission_id': f'adm-{len(fake.submits)}'}, None

            async def close(self):
                return None
        return Gateway()


class Processes:
    """The watcher and monitor locks as a spawn would leave them; nothing really starts."""

    def __init__(self, desk: Path):
        self.desk, self.spawned, self.monitor_live, self.watcher_live = desk, [], False, False

    def spawn(self, name, argv):
        self.spawned.append((name, argv))
        if name == 'monitor':
            self.monitor_live = True
            if '--manage-inbox' in argv:
                self.watcher_live = True
            directory = monitor.dir_state(self.desk)
            owner = owner_controls.apply_safely(self.desk, Path(os.environ['HERMES_HOME']))
            start.write_json(directory / monitor.SUPERVISOR, {'supervisor_pid': 4242, 'child_pid': 4343,
                              'manages_inbox': '--manage-inbox' in argv, 'state': 'running'}, replace=True)
            start.write_json(directory / monitor.CHILD, {'state': 'running', 'guarded': True, 'at': time.time(), 'records': {},
                                                          'owner_controls': owner}, replace=True)
        else:
            self.watcher_live = True
        return 1000 + len(self.spawned)

    def owners(self, directory):
        return self.monitor_live, self.monitor_live

    def watcher(self, root):
        return {'watcher': {'pid': 5151} if self.watcher_live else None, 'live': self.watcher_live, 'stale': False}


class StartTest(unittest.TestCase):
    def setUp(self):
        scratch = Path(os.environ.get('TMPDIR') or tempfile.gettempdir()).resolve()
        self.assertFalse(scratch.is_relative_to(REPO))
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.desk = base / 'judge-desk'
        self.home = base / 'hermes-home'
        self.owner = base / 'owner-private'
        bootstrap.prepare_desk(self.desk, dry_run=False)
        env = mock.patch.dict(os.environ, {'HERMES_HOME': str(self.home), 'ETHOS_OWNER_HOME': str(self.owner)})
        env.start()
        self.addCleanup(env.stop)
        self.hermes = FakeHermes(self.home, self.desk)
        self.procs = Processes(self.desk)
        self.enroll_calls = []
        self.enroll_fail = 0
        self.settings = {(start.INTAKE_PROFILE, 'plugins.entries.ethos-intake-scope.settings'):
                         {'desk_root': self.desk.as_posix(), 'session_id': SIDS['intake']},
                         (start.INTAKE_PROFILE, 'plugins.enabled'): ['ethos-intake-scope'],
                         ('default', 'approvals.mode'): 'smart', (start.INTAKE_PROFILE, 'approvals.mode'): 'smart'}

    def fake_enroll(self, instance, extra):
        self.enroll_calls.append(list(extra))
        if self.enroll_fail:
            self.enroll_fail -= 1
            return 1
        if not (self.desk / 'current-objectives.json').exists():
            objectives.prepare(self.desk, 'Process authorized synthetic receiving work.', 'rolling')
        rows = {role: {'session_id': SIDS[role], 'profile': PROFILE[role], 'title': f'title-{role}',
                       'cwd': (self.desk if role == 'worker' else self.desk / 'roles' / role).as_posix(),
                       'provider': 'openrouter', 'model': 'deepseek/deepseek-v4.1-flash', 'reasoning': 'high'}
                for role in ROLES}
        (self.desk / 'role-bindings.json').write_text(json.dumps({'roles': rows}), encoding='utf-8')
        for role in ROLES:
            folder = self.desk if role == 'worker' else self.desk / 'roles' / role
            folder.mkdir(parents=True, exist_ok=True)
            (folder / 'AGENTS.md').write_text(f'{role} qualified notes\n', encoding='utf-8')
        (self.desk / 'operator' / 'TASK_BOUNDARY_RECEIPT.json').write_text('{}', encoding='utf-8')
        return 0

    def args(self, **change):
        values = dict(permissions='full', provider='openrouter', model='deepseek/deepseek-v4.1-flash',
                      reasoning='high', timeout=6)
        values.update(change)
        return argparse.Namespace(**values)

    def run_start(self, **change):
        test = self

        async def gateway(instance, profile):
            return test.hermes.gateway(profile)

        async def no_wait(_seconds):
            return None
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(start.Start, 'run_enroll', new=lambda s, extra: self.fake_enroll(s, extra)), \
                mock.patch.object(start.Start, 'hermes_json', new=lambda s, p, k: self.settings.get((p, k))), \
                mock.patch.object(start.Start, 'config_set',
                                  new=lambda s, p, k, v: self.settings.__setitem__((p, k), json.loads(v)) is None), \
                mock.patch.object(start.Start, 'gateway', new=gateway), \
                mock.patch.object(start.Start, 'spawn', new=lambda s, n, a: self.procs.spawn(n, a)), \
                mock.patch.object(start.Start, 'sleep', new=lambda s, x: None), \
                mock.patch.object(start.monitor, 'process_owners', side_effect=self.procs.owners), \
                mock.patch.object(start.inbox, 'watcher_state', side_effect=self.procs.watcher), \
                mock.patch.object(start.asyncio, 'sleep', new=no_wait), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = start.main(self.desk, self.args(**change), 'Setup.cmd --start --desk "D"',
                              out=lambda text: print(text))
        return code, out.getvalue() + err.getvalue()

    def report(self):
        return json.loads((self.desk / '.start' / 'start-report.json').read_bytes())

    def test_fresh_desk_runs_every_step_in_order_and_reports_ready_with_run_off(self):
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        steps = [line.split('] ', 1)[1] for line in out.splitlines() if line.startswith('[start ')]
        self.assertEqual([s.split()[0].rstrip(':') for s in steps],
                         ['Owner', 'Enroll', 'Owner', 'Run', 'Read', 'Permissions', 'Inbox', 'Send', 'Ready'])
        self.assertEqual(self.enroll_calls, [[]])
        self.assertEqual([name for name, _ in self.procs.spawned], ['monitor'])
        self.assertIn('--manage-inbox', self.procs.spawned[0][1])
        monitor_argv = dict(self.procs.spawned)['monitor']
        self.assertIn('--supervise', monitor_argv)
        self.assertEqual([role for role, _, _ in self.hermes.submits], list(ROLES))
        self.assertIn('READY: four roles enrolled', out)
        self.assertIn('sign-control --action start', out)
        self.assertIn('Run is OFF: the desk is held until you sign start', out)
        run = objectives.load(self.desk)['run']
        self.assertEqual((run['enabled'], run['owner_hold'], run['reason']), (False, True, start.SETUP_HOLD))
        report = self.report()
        self.assertTrue(report['ready'])
        self.assertEqual(set(report['enrollment']), set(ROLES))
        self.assertTrue(all(e['native_outcome'] == 'completed' for e in report['enrollment'].values()))
        self.assertIn('not applied to this desk', report['permissions_readback']['role_guard'])
        # The monitor's first owner-controls pass adopted the setup hold into the external ledger.
        self.assertTrue(owner_controls.ledger_stopped(self.desk))

    def test_recovery_waits_for_managed_orphan_and_preserves_the_process_stop_boundary(self):
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        directory = monitor.dir_state(self.desk)
        monitor.write_json(directory / monitor.CHILD, {'supervised': True}, replace=True)
        runner = start.Start(self.desk, self.args(), 'again')
        self.procs.spawned.clear()
        original = (self.desk / 'role-bindings.json').read_bytes()
        with (mock.patch.object(runner, 'sleep') as sleep,
              mock.patch.object(runner, 'spawn', side_effect=self.procs.spawn),
              mock.patch.object(monitor, 'process_owners', side_effect=[(False, True), (False, False), (True, True)]),
              mock.patch.object(start.inbox, 'watcher_state', side_effect=self.procs.watcher)):
            runner.processes(recovery=True)
        sleep.assert_called_once_with(0.5)
        self.assertIn('--preserve-process-stop', self.procs.spawned[0][1])
        self.assertEqual((self.desk / 'role-bindings.json').read_bytes(), original)
        self.assertTrue(owner_controls.ledger_stopped(self.desk))

    def test_recovery_refuses_a_role_replacement_or_a_report_for_another_desk(self):
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        rows, permissions = start.recovery_setup(self.desk)
        self.assertEqual((rows['worker']['session_id'], permissions), (SIDS['worker'], 'full'))
        report_path = self.desk / '.start' / 'start-report.json'
        report = self.report()
        monitor.write_json(report_path, dict(report, desk=(self.desk.parent / 'other').as_posix()), replace=True)
        with self.assertRaisesRegex(ValueError, 'matching completed setup receipt'):
            start.recovery_setup(self.desk)
        monitor.write_json(report_path, report, replace=True)
        bindings = self.desk / 'role-bindings.json'
        rows = json.loads(bindings.read_bytes())
        rows['roles']['worker']['session_id'] = SIDS['director']
        monitor.write_json(bindings, rows, replace=True)
        with self.assertRaisesRegex(ValueError, 'worker differs'):
            start.recovery_setup(self.desk)

    def test_recovery_rechecks_saved_permission_mode_without_enrolling_or_starting_run(self):
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        report_path = self.desk / '.start' / 'start-report.json'
        monitor.write_json(report_path, dict(self.report(), permissions='standard'), replace=True)
        runner = start.Start(self.desk, self.args(permissions='full'), 'again')
        before = (self.desk / 'current-objectives.json').read_bytes()
        with (mock.patch.object(runner, 'readback', new_callable=mock.AsyncMock),
              mock.patch.object(runner, 'permissions') as verify,
              mock.patch.object(runner, 'processes') as processes,
              mock.patch.object(runner, 'enroll') as enroll):
            runner.recover_existing()
        self.assertEqual(runner.args.permissions, 'standard')
        verify.assert_called_once()
        processes.assert_called_once_with(recovery=True)
        enroll.assert_not_called()
        self.assertEqual((self.desk / 'current-objectives.json').read_bytes(), before)

    def test_the_owner_key_is_created_outside_the_desk_and_never_printed(self):
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        key_path = owner_controls.default_key_path(self.desk)
        self.assertTrue(key_path.is_file())
        self.assertTrue(key_path.is_relative_to(self.owner))
        key = key_path.read_bytes()
        self.assertEqual(len(key), 32)
        written = b''.join(p.read_bytes() for p in self.desk.rglob('*') if p.is_file())
        for shown in (key.hex(), key.hex().upper(), repr(key)):
            self.assertNotIn(shown, out)
            self.assertNotIn(shown.encode(), written)
        self.assertNotIn(key, written)
        # A second run keeps the same key.
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual(key_path.read_bytes(), key)
        self.assertIn('kept the existing key', out)

    def test_enrollment_ack_supports_exact_intake_hold_and_rejects_ambiguity(self):
        hold = ('No access problem - Run is off, no item is opened, and I am ending my turn '
                'without starting work.')
        header = ('Role: ETHOS Work Intake (v15) - my notes do name the work-orders folder (desk/work-orders) '
                  'and the review-pile folder (desk/review-pile).')
        for reply in (header + '\n' + hold, header + ' ' + hold, 'No access problem'):
            self.assertTrue(start.confirms_enrollment_access('intake', reply), reply)
        for reply in ('Not confirmed: ' + hold, hold + ' or so I hope.',
                      'ACCESS PROBLEM: missing notes\n' + hold, 'access problem: missing notes\n' + hold,
                      'Task instruction says there is "No access problem"', header.replace('Intake', 'Director') + ' ' + hold):
            self.assertFalse(start.confirms_enrollment_access('intake', reply), reply)
        self.assertFalse(start.confirms_enrollment_access('director', hold))

    def test_only_matching_completed_native_result_qualifies_not_transcript_or_other_admission(self):
        self.assertEqual(self.run_start()[0], 0)
        runner = start.Start(self.desk, self.args(), 'retry')
        rows = runner.bindings()
        state = runner.load_state()
        sid = rows['intake']['session_id']
        aid = state['roles']['intake']['admission_id']
        req = state['roles']['intake']['input_id']
        self.assertIn('No access problem', runner.last_reply('intake', rows))
        db = self.hermes.db(start.INTAKE_PROFILE)
        with contextlib.closing(sqlite3.connect(db)) as con, con:
            con.execute("update session_admissions set outcome='failed' where admission_id=?", (aid,))
        self.assertIsNone(runner.last_reply('intake', rows))
        with contextlib.closing(sqlite3.connect(db)) as con, con:
            con.execute("update session_admissions set outcome='completed', request_id=? where admission_id=?",
                        ('different-request', aid))
        self.assertIsNone(runner.last_reply('intake', rows))
        with contextlib.closing(sqlite3.connect(db)) as con, con:
            con.execute("update session_admissions set request_id=?, target_session_id=? where admission_id=?",
                        (req, sid + '-different', aid))
        self.assertIsNone(runner.last_reply('intake', rows))

    def test_a_second_run_resumes_without_a_second_monitor_watcher_enrollment_or_message(self):
        self.assertEqual(self.run_start()[0], 0)
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.procs.spawned), 2)
        self.assertIn('monitor already running', out)
        self.assertIn('inbox watcher already running', out)
        self.assertEqual(self.enroll_calls, [[]])
        self.assertIn('existing enrollment reused', out)
        self.assertEqual(len(self.hermes.submits), 4)
        self.assertIn('READY', out)
        # The dedicated Intake profile gets token controls; the user's default stays as found.
        for key, value in start.enroll.CONTEXT_LIMITS:
            self.assertEqual(self.settings[(start.INTAKE_PROFILE, key)], json.loads(value))
            self.assertNotIn(('default', key), self.settings)
        self.assertIn(f'context limits set: {start.INTAKE_PROFILE} compression.proactive_prune_tokens', out)
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertIn('context limits already in place', out)

    def test_an_owner_stop_is_kept_exactly_as_found(self):
        self.assertEqual(self.run_start()[0], 0)
        stopped = owner_controls.sign_control(self.desk, 'start', self.home)
        owner_controls.apply_owner_inputs(self.desk, self.home)
        self.assertTrue(objectives.load(self.desk)['run']['enabled'])
        self.assertFalse(stopped.exists())
        objectives.stop(self.desk, 'owner stop')
        before = (self.desk / 'current-objectives.json').read_bytes()
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual((self.desk / 'current-objectives.json').read_bytes(), before)
        self.assertIn('Owner STOP is in force and was left as found', out)
        self.assertIn("reason 'owner stop'", out)
        self.assertEqual(len(self.hermes.submits), 4)  # no second enrollment message

    def test_run_on_is_left_on(self):
        self.assertEqual(self.run_start()[0], 0)
        owner_controls.sign_control(self.desk, 'start', self.home)
        owner_controls.apply_owner_inputs(self.desk, self.home)
        before = (self.desk / 'current-objectives.json').read_bytes()
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual((self.desk / 'current-objectives.json').read_bytes(), before)
        self.assertIn('Run was left as found: Run ON', out)

    def test_a_live_monitor_on_a_fresh_desk_is_refused_not_doubled(self):
        self.procs.monitor_live = True
        code, out = self.run_start()
        self.assertEqual(code, 1, out)
        self.assertIn('START FAILED at step "Inbox watcher and monitor supervisor', out)
        self.assertIn('refusing to start a second one', out)
        self.assertEqual(self.procs.spawned, [])
        self.assertEqual(self.hermes.submits, [])

    def test_an_enroll_failure_names_the_step_and_the_rerun_resumes_it(self):
        self.enroll_fail = 1
        code, out = self.run_start()
        self.assertEqual(code, 1, out)
        self.assertIn('START FAILED at step "Enroll the four roles', out)
        self.assertIn('Next: fix what enroll names, then run again: Setup.cmd --start --desk "D"', out)
        # enroll got past its preflight (it writes the owner sender policy only after it): finish with --resume
        (self.desk / 'owner').mkdir(exist_ok=True)
        (self.desk / 'owner' / 'sender-policy.json').write_text('{}', encoding='utf-8')
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.enroll_calls, [[], ['--resume']])

    def test_a_preflight_refusal_is_not_turned_into_resume_by_a_rerun(self):
        # e.g. enroll refused an existing Intake profile: nothing written, so the rerun repeats that check
        self.enroll_fail = 2
        self.assertEqual(self.run_start()[0], 1)
        self.assertEqual(self.run_start()[0], 1)
        self.assertEqual(self.enroll_calls, [[], []])

    def test_a_rerun_after_three_failed_turns_tries_again_once_the_key_is_fixed(self):
        self.hermes.outcome = {'intake': 'failed'}
        self.assertEqual(self.run_start()[0], 1)
        self.hermes.outcome = {}
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual([r for r, _, _ in self.hermes.submits].count('intake'), start.SEND_TRIES + 1)
        self.assertIn('READY: four roles enrolled', out)

    def test_a_partial_enrollment_finished_by_a_rerun_is_held(self):
        calls = []
        whole = self.fake_enroll

        def partial(instance, extra):
            calls.append(extra)
            code = whole(instance, extra)
            if len(calls) == 1:  # bindings written, then enroll stopped before the notes
                for role in ROLES:
                    ((self.desk if role == 'worker' else self.desk / 'roles' / role) / 'AGENTS.md').unlink()
                return 1
            return code
        self.fake_enroll = partial
        self.assertEqual(self.run_start()[0], 1)
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual(calls[1], ['--resume'])
        self.assertIn('placed the setup hold', out)
        run = objectives.load(self.desk)['run']
        self.assertEqual((run['enabled'], run['owner_hold'], run['reason']), (False, True, start.SETUP_HOLD))

    def test_an_enrollment_that_failed_after_its_notes_is_held_on_rerun(self):
        whole = self.fake_enroll
        calls = []

        def late_failure(instance, extra):
            calls.append(extra)
            code = whole(instance, extra)
            return 1 if len(calls) == 1 else code  # notes published, then the last step (refresh) failed
        self.fake_enroll = late_failure
        self.assertEqual(self.run_start()[0], 1)
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertIn('placed the setup hold', out)
        run = objectives.load(self.desk)['run']
        self.assertEqual((run['enabled'], run['owner_hold'], run['reason']), (False, True, start.SETUP_HOLD))

    def held_notes(self):
        for role in ROLES:
            folder = self.desk if role == 'worker' else self.desk / 'roles' / role
            (folder / 'AGENTS.md').write_text('Remain in standby.\n', encoding='utf-8')

    def test_held_notes_under_an_owner_stop_are_left_as_found(self):
        self.assertEqual(self.run_start()[0], 0)
        owner_controls.sign_control(self.desk, 'start', self.home)
        owner_controls.apply_owner_inputs(self.desk, self.home)
        objectives.stop(self.desk, 'owner stop')
        self.held_notes()
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.enroll_calls, [[]])
        self.assertIn('its notes are held (standby) and were left as found', out)
        self.assertEqual((self.desk / 'AGENTS.md').read_text(encoding='utf-8'), 'Remain in standby.\n')

    def test_held_notes_under_the_setup_hold_are_switched_to_qualified(self):
        self.assertEqual(self.run_start()[0], 0)
        self.held_notes()
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.enroll_calls, [[], ['--resume']])
        self.assertEqual((self.desk / 'AGENTS.md').read_text(encoding='utf-8'), 'worker qualified notes\n')

    def test_no_enrollment_message_reaches_a_desk_with_run_on(self):
        self.hermes.raise_on_submit = {'director'}  # director's delivery stays uncertain
        self.assertEqual(self.run_start(timeout=0)[0], 1)
        state_file = self.desk / '.monitor' / start.STATE_FILE
        state = json.loads(state_file.read_bytes())
        state['roles']['director']['at'] = time.time() - start.UNKNOWN_GRACE - 1  # now provably unsent
        state_file.write_text(json.dumps(state), encoding='utf-8')
        self.hermes.raise_on_submit = set()
        owner_controls.sign_control(self.desk, 'start', self.home)
        owner_controls.apply_owner_inputs(self.desk, self.home)
        self.assertTrue(objectives.load(self.desk)['run']['enabled'])
        sent = len(self.hermes.submits)
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.hermes.submits), sent)
        self.assertIn('no enrollment message is sent to a working desk', out)
        self.assertIn('no enrollment message sent (working desk)', out)

    def test_an_access_problem_line_is_not_reported_as_ready(self):
        self.assertEqual(start.access_problem('worker\n- ACCESS PROBLEM: cannot run objectives.py'),
                         'ACCESS PROBLEM: cannot run objectives.py')
        self.assertEqual(start.access_problem('**ACCESS PROBLEM:** no read'), 'ACCESS PROBLEM:** no read')
        for fine in ('worker. No access problem', 'I was asked for "No access problem" or "ACCESS PROBLEM:" ...',
                     'There is no ACCESS PROBLEM: all good', None, ''):
            self.assertIsNone(start.access_problem(fine))
        with mock.patch.object(start.Start, 'last_reply',
                               new=lambda s, role, rows: f'{role}\nACCESS PROBLEM: cannot read X' if role == 'worker'
                               else f'{role}\nNo access problem'):
            code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertIn('READY WITH WARNINGS', out)
        self.assertNotIn('READY: four roles', out)
        self.assertIn('worker: ACCESS PROBLEM: cannot read X', out)
        report = self.report()
        self.assertFalse(report['ready'])
        self.assertTrue(report['ready_with_warnings'])

    def test_an_uncertain_delivery_is_never_resent(self):
        self.hermes.raise_on_submit = {'director'}
        code, out = self.run_start(timeout=0)
        self.assertEqual(code, 1, out)
        self.assertIn('delivery of the enrollment message to director is uncertain', out)
        state = json.loads((self.desk / '.monitor' / start.STATE_FILE).read_bytes())
        self.assertEqual(state['roles']['director']['state'], 'unknown')
        sent = [r for r, _, _ in self.hermes.submits]
        self.hermes.raise_on_submit = set()
        code, out = self.run_start(timeout=0)
        self.assertEqual(code, 1, out)
        self.assertEqual([r for r, _, _ in self.hermes.submits], sent)  # nothing resent to anyone
        # Once the grace period has passed and the session still exists, the absent request never arrived.
        state['roles']['director']['at'] = time.time() - start.UNKNOWN_GRACE - 1
        (self.desk / '.monitor' / start.STATE_FILE).write_text(json.dumps(state), encoding='utf-8')
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertEqual([r for r, _, _ in self.hermes.submits], sent + ['director'])

    def test_a_failed_turn_is_tried_again_then_named_with_the_key_command(self):
        self.hermes.outcome = {'intake': 'failed'}
        code, out = self.run_start()
        self.assertEqual(code, 1, out)
        self.assertEqual([r for r, _, _ in self.hermes.submits].count('intake'), start.SEND_TRIES)
        self.assertIn('the intake enrollment message was tried 3 times and its turn ended failed', out)
        self.assertIn(f'hermes -p {start.INTAKE_PROFILE} model', out)

    def test_an_open_approval_holds_readiness_and_is_never_answered(self):
        self.hermes.busy = {'worker': {'prompts': [{'id': 'approve-1'}]}}
        code, out = self.run_start(timeout=0)
        self.assertEqual(code, 1, out)
        self.assertIn('an approval or question is open', out)
        self.assertNotIn('READY', out)
        self.assertNotIn('worker', [r for r, _, _ in self.hermes.submits])

    def test_permissions_full_refuses_a_role_guard_bound_to_this_desk_and_standard_requires_it(self):
        bound = {'desk_root': self.desk.as_posix(), 'worker_session_id': SIDS['worker'],
                 'director_session_id': SIDS['director'], 'continuity_session_id': SIDS['continuity']}
        self.settings[('default', 'plugins.entries.ethos-role-scope.settings')] = bound
        self.settings[('default', 'plugins.enabled')] = ['ethos-role-scope']
        code, out = self.run_start()
        self.assertEqual(code, 1, out)
        self.assertIn('the optional role guard ethos-role-scope is enabled for this desk', out)
        self.assertIn('hermes plugins disable ethos-role-scope', out)
        code, out = self.run_start(permissions='standard')
        self.assertEqual(code, 0, out)
        self.assertIn('enabled for this desk (allow-list)', out)
        self.settings[('default', 'plugins.enabled')] = []
        code, out = self.run_start(permissions='standard')
        self.assertEqual(code, 1, out)
        self.assertIn('--role-guard', out)

    def test_the_enrollment_messages_are_operational_and_ask_for_access_problems(self):
        worker = start.enrollment_text('worker', self.desk)
        for needed in (f'{self.desk.as_posix()}/current-objectives.json', 'operator/SKILLS.md', 'AGENTS.md',
                       'ACCESS PROBLEM:', 'grants no authorization', 'do not turn Run on', 'signs start'):
            self.assertIn(needed, worker)
        intake = start.enrollment_text('intake', self.desk)
        self.assertIn('Do not use tools', intake)
        self.assertIn('not an inbox item', intake)
        for role in ROLES:
            text = start.enrollment_text(role, self.desk, held=False)
            self.assertNotIn('signs start', text)
            for forbidden in ('reply.py', 'inbox/', 'originals', 'owner_controls', 'Turn Run on', 'set Run on'):
                self.assertNotIn(forbidden, text)

    def test_a_working_desk_without_a_setup_record_gets_no_enrollment_message(self):
        self.fake_enroll(None, [])
        objectives.resume(self.desk, 'owner said go', None, 'owner reference')
        code, out = self.run_start()
        self.assertEqual(code, 0, out)
        self.assertIn('no enrollment message is sent to a working desk', out)
        self.assertEqual(self.hermes.submits, [])
        self.assertTrue(objectives.load(self.desk)['run']['enabled'])


class BootstrapStartFlagsTest(unittest.TestCase):
    def test_prepare_only_stays_the_default_and_start_flags_need_start(self):
        with mock.patch.object(bootstrap, 'start_desk') as started, \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit):
            bootstrap.main(['--permissions', 'standard'])
        started.assert_not_called()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            bootstrap.main(['--start', '--smtp-port', '80'])

    def test_the_rerun_command_repeats_the_choices_with_an_absolute_desk(self):
        args = argparse.Namespace(smtp_port=21125, provider='custom', model='m', reasoning=None, permissions='standard',
                                  no_mailpit=True, timeout=900)
        line = bootstrap.rerun_command(Path('C:/x/desk'), args)
        self.assertEqual(line, 'Setup.cmd --start --desk "C:\\x\\desk" --smtp-port 21125 --provider custom --model m '
                               '--permissions standard --no-mailpit' if os.name == 'nt' else line)
        self.assertIn('--smtp-port 21125', line)

    def test_the_timeout_must_be_finite_and_positive(self):
        for bad in ('0', '-5', 'nan', 'inf'):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                bootstrap.main(['--start', '--timeout', bad])

    def test_a_running_mailpit_is_reused_never_recreated_and_another_smtp_port_is_refused(self):
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            port = cmd[-1] if 'port' in cmd else None
            out = {'1025': '127.0.0.1:21125\n', '8025': '127.0.0.1:49200\n'}.get(port, '')
            return mock.Mock(returncode=0, stdout=out, stderr='')
        with mock.patch.object(bootstrap.subprocess, 'run', side_effect=fake_run):
            with self.assertRaises(bootstrap.SetupError) as refused:
                bootstrap.start_mailpit(21126)
            self.assertIn('already runs with SMTP on 127.0.0.1:21125', refused.exception.problem)
            self.assertEqual(bootstrap.start_mailpit(21125), {'http': '127.0.0.1:49200', 'smtp': '127.0.0.1:21125'})
            self.assertEqual(bootstrap.start_mailpit(None)['smtp'], '127.0.0.1:21125')
        self.assertFalse([c for c in calls if 'up' in c])  # never `docker compose up` over a running one

    def test_compose_pins_the_ports_only_when_asked(self):
        compose = (ETHOS / 'compose.yaml').read_text(encoding='utf-8')
        self.assertIn("'127.0.0.1:${AGENTWARE_SMTP_PORT:-}:1025'", compose)
        self.assertIn("'127.0.0.1:${AGENTWARE_HTTP_PORT:-}:8025'", compose)


class BootstrapComposeProjectTest(unittest.TestCase):
    """A disposable desk starts its own Mailpit; the default project is never shared with another desk."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.desk = Path(self.tmp.name) / 'ech8-desk'
        self.desk.mkdir()
        self.calls, self.envs, self.running = [], [], {}
        self.configured = {}  # project -> the host ports its (possibly stopped) Mailpit container was created with

    def tearDown(self):
        self.tmp.cleanup()

    def fake_run(self, cmd, **kwargs):
        self.calls.append(cmd)
        if cmd[:3] == ['docker', 'ps', '-a']:
            [project] = [c.rsplit('=', 1)[1] for c in cmd if c.startswith('label=com.docker.compose.project=')]
            known = project in self.configured or project in self.running
            return mock.Mock(returncode=0, stdout=f'c-{project}\n' if known else '', stderr='')
        if cmd[:2] == ['docker', 'inspect']:
            project = cmd[-1][2:]
            ports = self.configured.get(project) or {k: v.split(':')[1] for k, v in self.running[project].items()}
            body = {f'{inner}/tcp': [{'HostIp': '127.0.0.1', 'HostPort': port}] for inner, port in ports.items()}
            return mock.Mock(returncode=0, stdout=json.dumps(body) + '\n', stderr='')
        project = cmd[cmd.index('-p') + 1]
        if 'up' in cmd:
            env = kwargs['env']
            self.envs.append({k: env[k] for k in ('AGENTWARE_SMTP_PORT', 'AGENTWARE_HTTP_PORT')})
            self.running[project] = {'1025': f'127.0.0.1:{env["AGENTWARE_SMTP_PORT"] or 49101}',
                                     '8025': f'127.0.0.1:{env["AGENTWARE_HTTP_PORT"] or 49100}'}
            return mock.Mock(returncode=0, stdout='', stderr='')
        out = self.running.get(project, {}).get(cmd[-1], '')
        return mock.Mock(returncode=0, stdout=out + '\n' if out else '', stderr='')

    def test_the_default_project_and_random_ports_are_unchanged(self):
        self.assertEqual(bootstrap.PROJECT, 'agentware-v15-ethos')
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('AGENTWARE_COMPOSE_PROJECT', None)
            with mock.patch.object(bootstrap.subprocess, 'run', side_effect=self.fake_run):
                ports = bootstrap.start_mailpit()
        self.assertEqual(ports, {'http': '127.0.0.1:49100', 'smtp': '127.0.0.1:49101'})
        self.assertEqual(self.calls[0][:4], ['docker', 'compose', '-p', 'agentware-v15-ethos'])
        self.assertEqual(self.envs, [{'AGENTWARE_SMTP_PORT': '', 'AGENTWARE_HTTP_PORT': ''}])

    def test_a_named_project_starts_its_own_mailpit_on_the_asked_ports(self):
        self.running['agentware-v15-ethos'] = {'1025': '127.0.0.1:57394', '8025': '127.0.0.1:57395'}
        with mock.patch.object(bootstrap.subprocess, 'run', side_effect=self.fake_run):
            ports = bootstrap.start_mailpit(21025, 28025, 'ech8-mail-a', self.desk)
        self.assertEqual(ports, {'http': '127.0.0.1:28025', 'smtp': '127.0.0.1:21025'})
        self.assertEqual(self.envs, [{'AGENTWARE_SMTP_PORT': '21025', 'AGENTWARE_HTTP_PORT': '28025'}])
        self.assertTrue(all(c[3] == 'ech8-mail-a' for c in self.calls))

    def test_the_running_default_project_is_refused_for_another_desk(self):
        self.running['agentware-v15-ethos'] = {'1025': '127.0.0.1:57394', '8025': '127.0.0.1:57395'}
        with mock.patch.object(bootstrap.subprocess, 'run', side_effect=self.fake_run):
            with self.assertRaises(bootstrap.SetupError) as refused:
                bootstrap.start_mailpit(None, None, bootstrap.PROJECT, self.desk)
            self.assertIn('--compose-project', refused.exception.action)
            # the desk whose mail.json names the running Mailpit may still reuse it
            (self.desk / 'mail.json').write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': 57394,
                                                             'mailpit_http': 'http://127.0.0.1:57395'}))
            self.assertEqual(bootstrap.start_mailpit(None, None, bootstrap.PROJECT, self.desk)['smtp'],
                             '127.0.0.1:57394')
        self.assertFalse([c for c in self.calls if 'up' in c])

    def test_a_stale_mail_json_is_named_when_the_default_project_runs(self):
        self.running['agentware-v15-ethos'] = {'1025': '127.0.0.1:57394', '8025': '127.0.0.1:57395'}
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': 41000,
                                                         'mailpit_http': 'http://127.0.0.1:41001'}))
        with mock.patch.object(bootstrap.subprocess, 'run', side_effect=self.fake_run):
            with self.assertRaises(bootstrap.SetupError) as refused:
                bootstrap.start_mailpit(None, None, bootstrap.PROJECT, self.desk)
        self.assertIn('stale mail.json', refused.exception.problem)

    def test_a_stopped_default_project_is_refused_for_another_desk_without_its_mail_json(self):
        # stopped: `docker compose port` prints nothing, but `up` would revive its volume and mailbox
        with mock.patch.object(bootstrap.subprocess, 'run', side_effect=self.fake_run):
            with self.assertRaises(bootstrap.SetupError) as refused:
                bootstrap.start_mailpit(None, None, bootstrap.PROJECT, self.desk)
            self.assertIn('--compose-project', refused.exception.action)
            self.assertFalse([c for c in self.calls if 'up' in c])
            # the owner may name the default project on purpose (a machine with one desk)
            self.assertEqual(bootstrap.start_mailpit(None, None, bootstrap.PROJECT, self.desk, explicit_project=True),
                             {'http': '127.0.0.1:49100', 'smtp': '127.0.0.1:49101'})
        self.running.clear()
        self.configured[bootstrap.PROJECT] = {'1025': '49101', '8025': '49100'}  # stopped, last ports kept
        self.envs.clear()
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': 49101,
                                                         'mailpit_http': 'http://127.0.0.1:49100'}))
        with mock.patch.object(bootstrap.subprocess, 'run', side_effect=self.fake_run):
            self.assertEqual(bootstrap.start_mailpit(None, None, bootstrap.PROJECT, self.desk)['smtp'], '127.0.0.1:49101')
        # revived on its own last ports, so `up` does not recreate the container on new random ones
        self.assertEqual(self.envs, [{'AGENTWARE_SMTP_PORT': '49101', 'AGENTWARE_HTTP_PORT': '49100'}])

    def test_a_stopped_default_project_needs_a_mail_json_with_its_last_ports(self):
        self.configured[bootstrap.PROJECT] = {'1025': '57394', '8025': '57395'}  # the live desk's, stopped
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': 49101,
                                                         'mailpit_http': 'http://127.0.0.1:49100'}))
        with mock.patch.object(bootstrap.subprocess, 'run', side_effect=self.fake_run):
            with self.assertRaises(bootstrap.SetupError) as refused:
                bootstrap.start_mailpit(None, None, bootstrap.PROJECT, self.desk)
            self.assertIn('stale mail.json', refused.exception.problem)
        self.assertFalse([c for c in self.calls if 'up' in c])

    def live_desk_rerun(self):
        """The machine's own desk (not the default path) re-runs Setup with its mail.json after a stop."""
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': 57394,
                                                         'mailpit_http': 'http://127.0.0.1:57395'}))
        with mock.patch.object(bootstrap.subprocess, 'run', side_effect=self.fake_run):
            ports = bootstrap.start_mailpit(None, None, bootstrap.PROJECT, self.desk)
        # no evidence of another desk: the pre-change behaviour (`up` as before, Docker picks the ports)
        self.assertEqual(self.envs, [{'AGENTWARE_SMTP_PORT': '', 'AGENTWARE_HTTP_PORT': ''}])
        return ports

    def test_the_live_desk_reruns_after_compose_down_removed_its_container(self):
        self.assertEqual(self.live_desk_rerun()['smtp'], '127.0.0.1:49101')  # no container at all

    def test_the_live_desk_reruns_when_its_container_had_docker_picked_ports(self):
        self.configured[bootstrap.PROJECT] = {'1025': '', '8025': ''}  # stopped, HostPort left empty
        self.assertEqual(self.live_desk_rerun()['smtp'], '127.0.0.1:49101')

    def test_the_environment_project_is_not_an_explicit_default(self):
        with mock.patch.dict(os.environ, {'AGENTWARE_COMPOSE_PROJECT': bootstrap.PROJECT}), \
                mock.patch.object(bootstrap, 'start_desk'), \
                mock.patch.object(bootstrap, 'check_hermes', return_value='0.23.4'), \
                mock.patch.object(bootstrap, 'check_docker', return_value='running'), \
                mock.patch.object(bootstrap, 'check_packages', return_value='ok'), \
                mock.patch.object(bootstrap, 'start_mailpit', return_value={'http': '127.0.0.1:1', 'smtp': '127.0.0.1:2'}) as mp, \
                mock.patch.object(bootstrap, 'write_mail_config', return_value='ok'), \
                mock.patch.object(bootstrap, 'make_shortcuts', return_value='made'), \
                contextlib.redirect_stdout(io.StringIO()):
            bootstrap.main(['--desk', str(self.desk)])
        self.assertEqual(mp.call_args.args[2], bootstrap.PROJECT)
        self.assertFalse(mp.call_args.kwargs.get('explicit_project'))

    def test_the_default_desk_still_starts_the_default_project(self):
        with mock.patch.object(bootstrap.subprocess, 'run', side_effect=self.fake_run):
            ports = bootstrap.start_mailpit(None, None, bootstrap.PROJECT, bootstrap.DEFAULT_DESK)
        self.assertEqual(ports['smtp'], '127.0.0.1:49101')

    def test_an_explicit_default_project_is_repeated_in_the_rerun_command(self):
        with mock.patch.object(bootstrap, 'start_desk') as started, \
                mock.patch.object(bootstrap, 'check_hermes', return_value='0.23.4'), \
                mock.patch.object(bootstrap, 'check_docker', return_value='running'), \
                mock.patch.object(bootstrap, 'check_packages', return_value='ok'), \
                mock.patch.object(bootstrap, 'start_mailpit', return_value={'http': '127.0.0.1:1', 'smtp': '127.0.0.1:2'}) as mp, \
                mock.patch.object(bootstrap, 'write_mail_config', return_value='ok'), \
                mock.patch.object(bootstrap, 'make_shortcuts', return_value='made'), \
                contextlib.redirect_stdout(io.StringIO()):
            bootstrap.main(['--desk', str(self.desk), '--compose-project', bootstrap.PROJECT])
        self.assertTrue(mp.call_args.kwargs.get('explicit_project'))
        started.assert_not_called()
        args = argparse.Namespace(smtp_port=None, http_port=None, compose_project=bootstrap.PROJECT,
                                  explicit_project=True, provider=None, model=None, reasoning=None,
                                  permissions='full', no_mailpit=False, timeout=900)
        self.assertIn(f'--compose-project {bootstrap.PROJECT}', bootstrap.rerun_command(self.desk, args))

    def test_another_http_port_than_the_running_one_is_refused(self):
        self.running['ech8-mail-a'] = {'1025': '127.0.0.1:21025', '8025': '127.0.0.1:28025'}
        with mock.patch.object(bootstrap.subprocess, 'run', side_effect=self.fake_run):
            with self.assertRaises(bootstrap.SetupError) as refused:
                bootstrap.start_mailpit(21025, 28026, 'ech8-mail-a', self.desk)
        self.assertIn('HTTP on 127.0.0.1:28025', refused.exception.problem)

    def test_flag_checks_and_printed_commands_name_the_project(self):
        for argv in (['--compose-project', 'Bad Name'], ['--http-port', '80'],
                     ['--smtp-port', '21025', '--http-port', '21025']):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                bootstrap.main(argv)
        args = argparse.Namespace(smtp_port=21025, http_port=28025, compose_project='ech8-mail-a', provider=None,
                                  model=None, reasoning=None, permissions='full', no_mailpit=False, timeout=900)
        line = bootstrap.rerun_command(Path('C:/x/desk'), args)
        self.assertIn('--compose-project ech8-mail-a --smtp-port 21025 --http-port 28025', line)
        self.assertIn('docker compose -p ech8-mail-a ', bootstrap.next_steps(self.desk, None, 'ech8-mail-a'))


if __name__ == '__main__':
    unittest.main()
