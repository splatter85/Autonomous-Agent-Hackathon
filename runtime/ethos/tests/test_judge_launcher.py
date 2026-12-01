"""Start Agent Desk (Hermes).cmd and setup/judge.py: the Hermes prompts, the prerequisite page, READY only on
real readiness, a safe stop with one next step, step times, and a second launch that sends and creates nothing twice.

Hermes, Docker, the gateway, Mailpit and the Viewer are fakes (test_judge_start's FakeHermes and Processes);
objectives.py and owner_controls.py run for real against a disposable desk and a disposable owner folder.
No key is read or written anywhere.
"""
import argparse
import importlib.util
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'setup'))
sys.path.insert(0, str(REPO / 'runtime' / 'ethos'))
import test_judge_start as base  # noqa: E402  (its fakes; imported as a module so its tests are not collected twice)

spec = importlib.util.spec_from_file_location('judge_under_test', REPO / 'setup' / 'judge.py')
judge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(judge)
import bootstrap  # noqa: E402  (the modules judge.py itself uses)
import inbox  # noqa: E402
import launch  # noqa: E402
import monitor  # noqa: E402
import objectives  # noqa: E402
import start  # noqa: E402

ROLES = start.ROLES
INTAKE = start.INTAKE_PROFILE


class GuardedProcesses(base.Processes):
    """As test_judge_start's, and the monitor child records a guarded cycle, as the real one does."""

    def spawn(self, name, argv):
        pid = super().spawn(name, argv)
        if name == 'monitor':
            path = monitor.dir_state(self.desk) / monitor.CHILD
            start.write_json(path, dict(monitor.read_json(path, {}), guarded=True), replace=True)
        return pid


class Checks:
    """Prerequisites that all pass (the real class is tested on its own below)."""
    image_missing = False

    def run_all(self):
        return True

    def lines(self):
        return ['  ok    Hermes           v0.23.4 (the tested version)', '  ok    Hermes provider  openrouter']

    def first_gap(self):
        return None


def judge_args(desk, **change):
    values = dict(desk=desk, desk_given=False, provider='openrouter', model='deepseek/deepseek-v4.1-flash',
                  reasoning='high', timeout=6, port=launch.VIEWER_PORT, allow_other_hermes=False, no_prompt=False,
                  no_window=False)
    values.update(change)
    return argparse.Namespace(**values)


class JudgeFlowTest(unittest.TestCase):
    def setUp(self):
        scratch = Path(os.environ.get('TMPDIR') or tempfile.gettempdir()).resolve()
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.desk = root / 'judge-desk'
        self.home = root / 'hermes-home'
        env = mock.patch.dict(os.environ, {'HERMES_HOME': str(self.home), 'ETHOS_OWNER_HOME': str(root / 'owner')})
        env.start()
        self.addCleanup(env.stop)
        self.hermes = base.FakeHermes(self.home, self.desk)
        self.procs = GuardedProcesses(self.desk)
        self.enroll_calls, self.mailpit_calls, self.viewers, self.prompts = [], [], [], []
        self.viewer_up = True
        self.settings = {(INTAKE, 'plugins.entries.ethos-intake-scope.settings'):
                         {'desk_root': self.desk.as_posix(), 'session_id': base.SIDS['intake']},
                         (INTAKE, 'plugins.enabled'): ['ethos-intake-scope'],
                         ('default', 'approvals.mode'): 'smart', (INTAKE, 'approvals.mode'): 'smart',
                         ('default', 'model.provider'): 'openrouter', (INTAKE, 'model.provider'): 'openrouter'}

    # --- fakes ------------------------------------------------------------------------------------------

    def fake_enroll(self, _instance, extra):
        self.enroll_calls.append(list(extra))
        objectives.prepare(self.desk, 'Process authorized synthetic receiving work.', 'rolling')
        rows = {role: {'session_id': base.SIDS[role], 'profile': base.PROFILE[role], 'title': f'title-{role}',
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

    def fake_mailpit(self, smtp, http, project, desk, explicit_project=False):
        self.mailpit_calls.append((smtp, http, project, explicit_project))
        return {'smtp': f'127.0.0.1:{smtp or 41025}', 'http': f'127.0.0.1:{http or 41026}'}

    def fake_viewer(self, desk, port, mailpit, log, **selection):
        self.viewer_selection = selection
        self.viewers.append(mailpit)
        return 'started' if len(self.viewers) == 1 else 'reused'

    def answer(self, text):
        self.prompts.append(text)
        return ''

    def run_judge(self, checks=None, page=None, **change):
        test = self

        async def gateway(_instance, profile):
            return test.hermes.gateway(profile)

        async def no_wait(_seconds):
            return None
        out = io.StringIO()
        page = page or judge.Page(prompt=True, stream=out, answer=self.answer)
        clock = judge.Clock(page)
        with mock.patch.object(start.Start, 'run_enroll', new=lambda s, extra: self.fake_enroll(s, extra)), \
                mock.patch.object(start.Start, 'hermes_json', new=lambda s, p, k: self.settings.get((p, k))), \
                mock.patch.object(start.Start, 'config_set',
                                  new=lambda s, p, k, v: self.settings.__setitem__((p, k), json.loads(v)) is None), \
                mock.patch.object(start.Start, 'gateway', new=gateway), \
                mock.patch.object(start.Start, 'spawn', new=lambda s, n, a: self.procs.spawn(n, a)), \
                mock.patch.object(start.Start, 'sleep', new=lambda s, x: None), \
                mock.patch.object(start.asyncio, 'sleep', new=no_wait), \
                mock.patch.object(monitor, 'process_owners', side_effect=self.procs.owners), \
                mock.patch.object(monitor, 'guard_held', return_value=True), \
                mock.patch.object(inbox, 'watcher_state', side_effect=self.procs.watcher), \
                mock.patch.object(inbox, 'lock_held', return_value=True), \
                mock.patch.object(launch, 'viewer_answers', side_effect=lambda port: self.viewer_up), \
                mock.patch.object(bootstrap, 'start_mailpit', side_effect=self.fake_mailpit), \
                mock.patch.object(bootstrap, 'make_shortcuts', return_value='made Launch Desk.lnk, Stop Desk.lnk'):
            try:
                code = judge.judge(judge_args(self.desk, **change), page, clock, checks=checks or Checks(),
                                   opener=lambda url, desk: 'edge', viewer=self.fake_viewer,
                                   mail_check=lambda desk: [])
                error = None
            except judge.NotReady as err:
                code, error = 1, err
            finally:
                clock.save(self.desk, 'test')
        return code, out.getvalue(), error

    # --- the flow ---------------------------------------------------------------------------------------

    def test_a_first_setup_prompts_for_hermes_then_says_ready_only_after_the_viewer_and_checks(self):
        code, out, error = self.run_judge()
        self.assertIsNone(error, out)
        self.assertEqual(code, 0)
        order = [out.index(mark) for mark in ('STEP 1 of 4', 'STEP 2 of 4', 'STEP 3 of 4', 'Viewer started',
                                              'READY:', 'STEP 4 of 4')]
        self.assertEqual(order, sorted(order))
        self.assertEqual(out.count('READY:'), 1)
        self.assertLess(out.index('Viewer started'), out.index('shortcuts:'))
        self.assertNotIn('READY: four roles enrolled', out)  # start.py's own page is not shown
        self.assertNotIn('NOT READY', out)
        self.assertEqual(len(self.prompts), 1)  # use the ready Intake profile without asking for credentials
        for text in ('hermes gateway ensure', 'does not ask for, read or store credentials',
                     'model-free Viewer preview of saved work'):
            self.assertIn(text, out)
        self.assertEqual(self.enroll_calls, [[]])
        self.assertEqual([role for role, _, _ in self.hermes.submits], list(ROLES))
        self.assertEqual([name for name, _ in self.procs.spawned], ['monitor'])
        self.assertEqual(self.mailpit_calls, [(None, None, judge.COMPOSE_PROJECT, True)])
        mail = json.loads((self.desk / 'mail.json').read_text(encoding='utf-8'))
        self.assertTrue(judge.loopback_only(mail))
        self.assertIn('sign-control --action start', out)  # the setup hold: the owner signs start
        self.assertIn('Run: OFF: held by setup until you sign start', out)
        self.assertNotIn('stopped by owner', out)
        self.assertIn('Paste exactly this:', out)
        run = objectives.load(self.desk)['run']
        self.assertEqual((run['enabled'], run['owner_hold']), (False, True))

    def test_an_isolated_judge_preserves_mail_project_and_fixed_export(self):
        export = str(self.desk.parent / 'verified-viewer')
        code, _, error = self.run_judge(compose_project='agentdesk-isolated-qa', viewer=export)
        self.assertEqual(code, 0, error)
        self.assertEqual(self.mailpit_calls[0][2], 'agentdesk-isolated-qa')
        self.assertEqual(self.viewer_selection, {'viewer': export, 'viewer_current': None})
        self.assertEqual(judge.setup_args(judge_args(self.desk, compose_project='agentdesk-isolated-qa')).compose_project,
                         'agentdesk-isolated-qa')

    def test_a_second_launch_reuses_everything_and_sends_and_creates_nothing_twice(self):
        self.assertEqual(self.run_judge()[0], 0)
        bindings = (self.desk / 'role-bindings.json').read_bytes()
        state = (monitor.dir_state(self.desk) / start.STATE_FILE).read_bytes()
        code, out, error = self.run_judge()
        self.assertIsNone(error, out)
        self.assertEqual(code, 0)
        self.assertEqual(len(self.prompts), 1)  # no new wait: both existing routes are ready
        self.assertIn('already enrolled: not waiting', out)
        self.assertEqual(self.enroll_calls, [[]])  # no second enrollment, so no second set of sessions
        self.assertEqual((self.desk / 'role-bindings.json').read_bytes(), bindings)
        self.assertEqual(len(self.hermes.submits), 4)  # no enrollment message sent twice
        self.assertEqual(len(self.procs.spawned), 1)  # one supervisor owns both processes
        self.assertIn('existing enrollment reused', out)
        self.assertIn('Viewer reused', out)
        self.assertEqual(out.count('READY:'), 1)
        later = json.loads((monitor.dir_state(self.desk) / start.STATE_FILE).read_bytes())
        self.assertEqual({r: e['input_id'] for r, e in later['roles'].items()},
                         {r: e['input_id'] for r, e in json.loads(state)['roles'].items()})

    def test_a_second_copy_while_one_runs_starts_nothing(self):
        self.desk.mkdir(parents=True)
        held = launch.acquire_lock(self.desk)
        try:
            code, out, error = self.run_judge()
        finally:
            held.close()
        self.assertEqual(code, judge.BUSY)
        self.assertIn('nothing was started', out)
        self.assertEqual((self.enroll_calls, self.mailpit_calls, self.hermes.submits), ([], [], []))

    def test_the_live_desk_is_refused_by_its_mailpit_ports_before_anything_is_made(self):
        self.desk.mkdir(parents=True)
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_host': '127.0.0.1', 'smtp_port': launch.LIVE_PORTS[0],
                                                         'mailpit_http': 'http://127.0.0.1:41026'}), encoding='utf-8')
        code, out, error = self.run_judge()
        self.assertEqual((code, error.step), (1, 'Desk'))
        self.assertEqual((self.enroll_calls, self.mailpit_calls), ([], []))
        self.assertFalse((self.desk / 'inbox').exists())

    def test_a_viewer_that_does_not_answer_is_not_ready_with_one_next_step(self):
        self.viewer_up = False
        code, out, error = self.run_judge()
        self.assertEqual(code, 1)
        self.assertNotIn('READY:', out)
        self.assertEqual(error.step, 'Readiness')
        self.assertIn('the Viewer does not answer', error.problem)
        self.assertIn('viewer.log', error.action)
        self.assertNotIn('shortcuts:', out, 'do not replace a working shortcut on failed verification')

    def test_failed_prerequisites_stop_before_the_desk_exists(self):
        class Missing(Checks):
            def run_all(self):
                return False

            def first_gap(self):
                return ('Hermes provider', 'Hermes names no model provider yet', 'run `hermes model`')
        code, out, error = self.run_judge(checks=Missing())
        self.assertEqual(code, 1)
        self.assertEqual(error.step, 'Hermes provider')
        self.assertIn('hermes model', error.action)
        self.assertIn('run "Start Agent Desk (Hermes).cmd" --compose-project agentware-judge', error.action)
        self.assertFalse(self.desk.exists())
        self.assertEqual((self.enroll_calls, self.mailpit_calls), ([], []))

    def test_an_intake_profile_without_the_route_provider_stops_before_any_message(self):
        self.settings[(INTAKE, 'model.provider')] = None
        code, out, error = self.run_judge()
        self.assertEqual(code, 1)
        self.assertIn('sign in through Hermes itself', error.action)
        self.assertEqual(self.hermes.submits, [])
        self.assertNotIn('READY:', out)
        # Fixed in Hermes, the same double click goes on from there and asks again.
        self.settings[(INTAKE, 'model.provider')] = 'openrouter'
        code, out, error = self.run_judge()
        self.assertIsNone(error, out)
        self.assertEqual(self.enroll_calls, [[]])
        self.assertEqual(len(self.hermes.submits), 4)

    def test_no_answer_in_the_window_is_a_safe_stop(self):
        def closed(_text):
            raise EOFError
        page = judge.Page(prompt=True, stream=io.StringIO(), answer=closed)
        code, out, error = self.run_judge(page=page)
        self.assertEqual((code, error.step), (1, 'Hermes'))
        self.assertFalse(self.desk.exists())

    def test_step_times_are_logged_and_the_judge_s_own_time_is_kept_apart(self):
        def slow(text):  # the judge takes a moment in Hermes at each prompt
            time.sleep(0.05)
            return self.answer(text)
        page = judge.Page(prompt=True, stream=io.StringIO(), answer=slow)
        self.assertEqual(self.run_judge(page=page)[0], 0)
        log = (self.desk / launch.LAUNCH_DIR / 'launch.log').read_text(encoding='utf-8')
        for name in ('setup/Desk folders', 'setup/Mailpit', 'setup/Start steps', 'setup/Viewer', 'setup/Readiness'):
            self.assertRegex(log, rf'time {name}[^:]*: \d+\.\d s ok')
        run = json.loads((self.desk / launch.LAUNCH_DIR / judge.TIMING_FILE).read_bytes())['runs'][-1]
        self.assertEqual([w['what'] for w in run['judge_waits']], ['hermes and provider'])
        self.assertGreaterEqual(run['totals']['judge'], 0.05)
        self.assertEqual(set(run['totals']), {'prerequisites', 'setup', 'judge', 'wall'})

    def test_the_agent_prompt_is_bounded_and_read_only(self):
        prompt = judge.agent_prompt(self.desk)
        for text in ('Read-only', 'Do not edit, create, send, sign, start, stop or approve anything',
                     'sample.py', '--check', 'monitor.py', '--status', 'at most six lines', 'Stop after that answer'):
            self.assertIn(text, prompt)
        self.assertEqual(prompt.count(' --desk ') + prompt.count(' --root '), 2)
        self.assertIn(f'"{(REPO / "setup" / "sample.py").as_posix()}"', prompt)  # absolute: a new chat's folder is unknown
        self.assertIn(f'"{self.desk.resolve().as_posix()}"', prompt)


class PrerequisitesTest(unittest.TestCase):
    def fake(self, provider='"openrouter"', version='Hermes Agent v0.23.4', docker=0, image=0):
        calls = []

        def run(argv, timeout=60):
            calls.append(list(argv))
            tail = argv[3:] if argv[1:3] == ['-p', 'default'] else argv[1:]
            if tail == ['--version']:
                return argparse.Namespace(returncode=0, stdout=version, stderr='')
            if tail[:3] == ['config', 'get', 'model.provider']:
                return argparse.Namespace(returncode=0 if provider else 1, stdout=provider or '', stderr='')
            if argv[:2] == ['docker', 'info']:
                return argparse.Namespace(returncode=docker, stdout='', stderr='')
            if argv[:3] == ['docker', 'image', 'inspect']:
                return argparse.Namespace(returncode=image, stdout='', stderr='')
            return argparse.Namespace(returncode=0, stdout='{}', stderr='')
        return calls, run

    def checks(self, run, allow=False, probe=lambda profile: None):
        args = argparse.Namespace(provider='openrouter', allow_other_hermes=allow)
        found = judge.Prerequisites(args, run=run, which=lambda name: f'C:/bin/{name}.exe', gateway_probe=probe)
        found.packages = lambda install=True: found.add('Python packages', True, 'ok')
        return found

    def test_all_present_passes_and_reads_only_the_provider_name(self):
        calls, run = self.fake()
        checks = self.checks(run)
        self.assertTrue(checks.run_all(), checks.lines())
        flat = ' '.join(' '.join(c) for c in calls)
        for never in ('auth', '.env', 'api_key', 'model --'):
            self.assertNotIn(never, flat)
        self.assertIn(['C:/bin/hermes.exe', '-p', 'default', 'config', 'get', 'model.provider', '--json'], calls)
        self.assertIn(['C:/bin/hermes.exe', '-p', 'default', 'gateway', 'ensure', '--json'], calls)

    def test_no_provider_names_hermes_model_and_skips_the_gateway(self):
        calls, run = self.fake(provider=None, image=1)
        checks = self.checks(run)
        self.assertFalse(checks.run_all())
        self.assertTrue(checks.image_missing)
        name, detail, action = checks.first_gap()
        self.assertEqual(name, 'Hermes provider')
        self.assertIn('signed-in Hermes', action)
        self.assertNotIn(['C:/bin/hermes.exe', '-p', 'default', 'gateway', 'ensure', '--json'], calls)
        self.assertTrue(any('MISS' in line and 'gateway' in line for line in checks.lines()))

    def test_newer_hermes_is_capability_checked_not_locked_out(self):
        for version in ('0.23.5', '0.24.0'):
            calls, run = self.fake(version=f'Hermes Agent v{version}')
            checks = self.checks(run)
            self.assertTrue(checks.run_all(), checks.lines())
            self.assertIn('continuing to live checks', ' '.join(checks.lines()))
            self.assertIn(['C:/bin/hermes.exe', '-p', 'default', 'gateway', 'ensure', '--json'], calls)
            # A higher version number is not itself proof of compatibility.
            broken = self.checks(run, probe=lambda profile: 'gateway RPC unavailable')
            self.assertFalse(broken.run_all())
        _, older = self.fake(version='Hermes Agent v0.23.3')
        self.assertFalse(self.checks(older).run_all())
        override = self.checks(older, allow=True)
        self.assertTrue(override.run_all())
        self.assertIn('UNVERIFIED', ' '.join(override.lines()))

    def test_fresh_hermes_preflight_does_not_probe_docker(self):
        with tempfile.TemporaryDirectory() as desk:
            args = judge.parse(['--desk', desk])
            calls, run = self.fake(docker=1)
            checks = self.checks(run)
            checks.args = args
            self.assertTrue(checks.run_all(), checks.lines())
            self.assertFalse(any(command[0] == 'docker' for command in calls))
            self.assertNotIn('--compose-project', judge.rerun_command(args))

    def test_docker_not_running_and_a_silent_gateway_are_each_named(self):
        _, run = self.fake(docker=1)
        checks = self.checks(run, probe=lambda profile: 'TimeoutError: no answer')
        self.assertFalse(checks.run_all())
        missing = [line for line in checks.lines() if 'MISS' in line]
        self.assertTrue(any('Docker' in line for line in missing))
        self.assertTrue(any('gateway' in line and 'does not answer' in line for line in missing))
        self.assertEqual(checks.first_gap()[0], 'Docker')


class PiecesTest(unittest.TestCase):
    def test_mailpit_must_be_loopback_only(self):
        self.assertTrue(judge.loopback_only({'smtp_host': '127.0.0.1', 'mailpit_http': 'http://127.0.0.1:41026'}))
        self.assertTrue(judge.loopback_only({'smtp_host': '::1', 'mailpit_http': 'http://[::1]:41026'}))
        self.assertFalse(judge.loopback_only({'smtp_host': '0.0.0.0', 'mailpit_http': 'http://127.0.0.1:41026'}))
        self.assertFalse(judge.loopback_only({'smtp_host': '127.0.0.1', 'mailpit_http': 'http://192.168.1.5:8025'}))
        self.assertFalse(judge.loopback_only({}))

    def test_the_pinned_mailpit_image_is_named_by_digest(self):
        image = judge.mailpit_image()
        self.assertRegex(image, r'^axllent/mailpit@sha256:[0-9a-f]{64}$')

    def test_timed_logs_a_failed_step_too(self):
        lines, rows = [], []
        with self.assertRaises(ValueError):
            with launch.timed(lines.append, 'Mailpit', rows):
                raise ValueError('down')
        self.assertRegex(lines[0], r'^time Mailpit: \d+\.\d s failed$')
        self.assertEqual(rows[0]['status'], 'failed')

    def test_launch_readiness_needs_the_viewer_when_a_port_is_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            desk = Path(tmp)
            objectives.prepare(desk, 'Process authorized synthetic receiving work.', 'rolling')
            with mock.patch.object(launch, 'viewer_answers', return_value=False):
                _, problems = launch.readiness(desk, 8770)
            self.assertIn('the Viewer does not answer on http://127.0.0.1:8770', problems)
            with mock.patch.object(launch, 'viewer_answers', side_effect=AssertionError('not asked')):
                launch.readiness(desk)

    def test_a_not_ready_stop_prints_one_next_step(self):
        out = io.StringIO()
        with mock.patch.object(judge, 'judge', side_effect=judge.NotReady('Docker', 'not running', 'start Docker')), \
                mock.patch('sys.stdout', out), mock.patch.object(judge.os, 'chdir'), \
                tempfile.TemporaryDirectory() as tmp:
            code = judge.main(['--desk', str(Path(tmp) / 'd'), '--no-prompt'])
        self.assertEqual(code, 1)
        self.assertIn('NOT READY at "Docker": not running\nNEXT STEP: start Docker', out.getvalue())
        out = io.StringIO()
        with mock.patch.object(judge, 'judge', side_effect=ConnectionResetError('gateway went away')), \
                mock.patch('sys.stdout', out), mock.patch.object(judge.os, 'chdir'), \
                tempfile.TemporaryDirectory() as tmp:
            code = judge.main(['--desk', str(Path(tmp) / 'd'), '--no-prompt'])
        self.assertEqual(code, 1)
        self.assertIn('NOT READY: ConnectionResetError: gateway went away\nNEXT STEP:', out.getvalue())
        self.assertNotIn('Traceback', out.getvalue())

    def test_root_double_click_selects_guided_setup_with_legacy_cli_retained(self):
        cmd = (REPO / judge.CMD_NAME).read_text(encoding='utf-8')
        self.assertIn(r'setup\judge.py %*', cmd)
        self.assertIn('pause', cmd)
        self.assertIn(r'setup\find_python.cmd', cmd)
        readme = (REPO / 'README.md').read_text(encoding='utf-8')
        root = (REPO / 'Setup.cmd').read_text(encoding='utf-8')
        chooser = (REPO / 'Start Agent Desk Setup.cmd').read_text(encoding='utf-8')
        self.assertIn('Start Agent Desk Setup.cmd', root)
        self.assertIn('Setup.cmd', readme)
        self.assertIn('AGENT_DESK_SETUP_MODE=choose', chooser)
        self.assertIn('Start Agent Desk Setup.cmd', cmd)
        self.assertIn('if "%~1"=="" goto guided', cmd)
        self.assertIn('guided_setup.py', chooser)

    def test_retry_command_preserves_the_isolated_release_selection(self):
        args = judge.parse(['--desk', str(Path.home() / 'qa-desk'), '--compose-project', 'qa-20261130',
                            '--port', '8788', '--viewer', 'C:/qa/verified-viewer'])
        command = judge.rerun_text(args)
        for value in ('--compose-project qa-20261130', '--port 8788', '--viewer C:/qa/verified-viewer', '--desk'):
            self.assertIn(value, command)
        with self.assertRaises(SystemExit):
            judge.parse(['--compose-project', 'a' * 64])

    def test_the_default_desk_is_under_the_user_profile_not_the_repository(self):
        self.assertTrue(judge.DEFAULT_DESK.is_relative_to(Path.home()))
        self.assertFalse(judge.DEFAULT_DESK.resolve().is_relative_to(REPO))


if __name__ == '__main__':
    unittest.main()
