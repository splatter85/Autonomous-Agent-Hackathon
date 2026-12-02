"""Launch Desk (setup/launch.py), its shortcuts and its icon.

Mailpit, the Hermes gateways, the Viewer server, Edge and PowerShell are replaced by fakes. ChildProcessTest
starts short python children in the real call shapes (spawn, enroll capture). Only disposable folders are written.
"""
import argparse
import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO = Path(__file__).resolve().parents[3]


def load(rel, name):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


launch = load('setup/launch.py', 'launch_under_test')
icon = load('tools/make_desk_icon.py', 'make_desk_icon_under_test')


def launch_args(**change):
    args = argparse.Namespace(port=launch.VIEWER_PORT, no_mailpit=False, compose_project='agentware-v15-ethos',
                              explicit_project=False, permissions='full', stop=False)
    vars(args).update(change)
    return args


class LauncherTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.desk = Path(self.tmp.name) / 'desk'
        self.desk.mkdir()
        self.lines = []
        self.log = self.lines.append

    def tearDown(self):
        self.tmp.cleanup()

    # --- arguments and URLs ---------------------------------------------------------------------------

    def test_viewer_command_url_and_window_arguments(self):
        self.assertEqual(launch.viewer_url(8770), 'http://127.0.0.1:8770/prototype/')
        argv = launch.viewer_argv(self.desk, 8770, 'http://127.0.0.1:57395')
        self.assertEqual(argv[1:], ['-B', str(REPO / 'tools' / 'desk_view.py'), '--root', str(self.desk), '--serve',
                                    '--control', '--port', '8770', '--mailpit', 'http://127.0.0.1:57395'])
        self.assertNotIn('--mailpit', launch.viewer_argv(self.desk, 8770, None))
        window = launch.window_argv('msedge.exe', launch.viewer_url(8770), self.desk)
        self.assertEqual(window[:2], ['msedge.exe', '--app=http://127.0.0.1:8770/prototype/'])
        self.assertIn(f'--user-data-dir={self.desk / launch.WINDOW_DIR}', window)

    def test_parse_defaults_and_shortcut_arguments(self):
        args = launch.parse(['--desk', str(self.desk)])
        self.assertEqual((args.port, args.permissions, args.stop, args.explicit_project), (launch.VIEWER_PORT, 'full',
                                                                                           False, False))
        named = launch.parse(['--desk', str(self.desk), '--compose-project', 'other-mail', '--stop'])
        self.assertEqual((named.compose_project, named.explicit_project, named.stop), ('other-mail', True, True))
        line = launch.launcher_arguments(self.desk, compose_project='other-mail', permissions='standard',
                                         no_mailpit=True)
        self.assertEqual(line[:4], ['-B', str(REPO / 'setup' / 'launch.py'), '--desk', str(self.desk)])
        self.assertEqual(line[4:], ['--compose-project', 'other-mail', '--permissions', 'standard', '--no-mailpit'])

    def test_shortcuts_keep_the_fixed_export_and_isolated_port(self):
        export = str(self.desk / 'verified-viewer')
        args = launch.launcher_arguments(self.desk, viewer=export, port=8788)
        self.assertEqual(args[args.index('--viewer') + 1], export)
        self.assertEqual(args[args.index('--port') + 1], '8788')
        with self.assertRaises(ValueError):
            launch.launcher_arguments(self.desk, viewer=export, viewer_current=export)

    def test_user_folder_is_never_shown(self):
        home = os.path.expanduser('~')
        text = launch.scrub(f'{home}\\x and {home.replace(chr(92), "/")}/y and C:\\Users\\someone\\z')
        self.assertNotIn(home, text)
        self.assertNotIn('someone', text)
        self.assertIn('~', text)

    # --- reuse --------------------------------------------------------------------------------------------

    def test_a_running_viewer_of_this_desk_is_reused(self):
        launch.record_path(self.desk).parent.mkdir(parents=True)
        launch.record_path(self.desk).write_text(json.dumps({'pid': 4242, 'port': 8770, 'started': 111}),
                                                 encoding='utf-8')
        spawn = mock.Mock()
        state = launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn, answers=lambda p: True,
                                     started=lambda pid: 111 if pid == 4242 else None,
                                     owns_listener=lambda *_: True, served_desk=lambda *_: True)
        self.assertEqual(state, 'reused')
        spawn.assert_not_called()

    def test_a_legacy_viewer_cannot_claim_a_new_fixed_or_shared_export(self):
        record = launch.record_path(self.desk)
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps({'pid': 4242, 'port': 8770, 'started': 111, 'viewer_current': None}),
                          encoding='utf-8')
        original = record.read_bytes()
        spawn = mock.Mock()
        for choice in ({'viewer_current': str(self.desk / 'releases')},
                       {'viewer': str(self.desk / 'fixed-export')}):
            with self.assertRaises(launch.LaunchError):
                launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn, answers=lambda p: True,
                                     started=lambda pid: 111 if pid == 4242 else None, **choice)
        self.assertEqual(record.read_bytes(), original)
        spawn.assert_not_called()

    def test_a_fixed_viewer_reuses_only_the_same_export(self):
        record = launch.record_path(self.desk)
        record.parent.mkdir(parents=True)
        fixed = str((self.desk / 'fixed-export').resolve())
        record.write_text(json.dumps({'pid': 4242, 'port': 8770, 'started': 111,
                                      'viewer_current': None, 'viewer': fixed}), encoding='utf-8')
        spawn = mock.Mock()
        self.assertEqual(launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn,
                         answers=lambda p: True, started=lambda pid: 111, viewer=fixed,
                         owns_listener=lambda *_: True, served_desk=lambda *_: True), 'reused')
        with self.assertRaises(launch.LaunchError):
            launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn,
                                 answers=lambda p: True, started=lambda pid: 111,
                                 viewer=str(self.desk / 'another-export'))
        spawn.assert_not_called()

    def test_a_manifest_change_at_the_same_fixed_path_is_refused(self):
        fixed = self.desk / 'fixed-export'
        (fixed / 'prototype').mkdir(parents=True)
        manifest = fixed / 'viewer-release.json'
        from hashlib import sha256
        files = {}
        for name, payload in {'prototype/index.html': b'<head></head>',
                              'prototype/observation-source.json': b'{"enabled":false}'}.items():
            (fixed / name).write_bytes(payload)
            files[name] = {'bytes': len(payload), 'sha256': sha256(payload).hexdigest()}
        data = {'profile': 'agent-visualizer.static-release.v1', 'sourceCommit': 'a' * 40, 'files': files}
        manifest.write_text(json.dumps(data), encoding='utf-8')
        record = launch.record_path(self.desk)
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps({'pid': 4242, 'port': 8770, 'started': 111,
                          'viewer_current': None, 'viewer': str(fixed.resolve()),
                          'viewer_manifest': launch.fixed_viewer_manifest(str(fixed))}), encoding='utf-8')
        data['sourceCommit'] = 'b' * 40
        manifest.write_text(json.dumps(data), encoding='utf-8')
        spawn = mock.Mock()
        with self.assertRaises(launch.LaunchError):
            launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn, answers=lambda p: True,
                                 started=lambda pid: 111, viewer=str(fixed))
        spawn.assert_not_called()
        (fixed / 'prototype' / 'index.html').write_bytes(b'<head></headx>')
        with self.assertRaisesRegex(launch.LaunchError, 'manifest cannot be verified'):
            launch.fixed_viewer_manifest(str(fixed))

    def test_a_viewer_with_a_different_shared_root_is_still_refused(self):
        record = launch.record_path(self.desk)
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps({'pid': 4242, 'port': 8770, 'started': 111,
                                      'viewer_current': str(self.desk / 'old-releases')}), encoding='utf-8')
        spawn = mock.Mock()
        with self.assertRaises(launch.LaunchError) as refused:
            launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn, answers=lambda p: True,
                                 started=lambda pid: 111 if pid == 4242 else None,
                                 viewer_current=str(self.desk / 'new-releases'))
        self.assertIn('release selection', refused.exception.problem)
        spawn.assert_not_called()

    def test_a_stale_record_whose_pid_was_reused_is_not_trusted(self):
        launch.record_path(self.desk).parent.mkdir(parents=True)
        launch.record_path(self.desk).write_text(json.dumps({'pid': 4242, 'port': 8770, 'started': 111}),
                                                 encoding='utf-8')
        spawn = mock.Mock()
        with self.assertRaises(launch.LaunchError) as refused:
            launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn, answers=lambda p: True,
                                 started=lambda pid: 222)  # same pid, another process
        self.assertIn('did not start', refused.exception.problem)
        spawn.assert_not_called()

    def test_a_viewer_that_dies_at_once_fails_fast_and_names_its_log(self):
        with self.assertRaises(launch.LaunchError) as died:
            launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=lambda *a: 99, answers=lambda p: False,
                                 free=lambda p: True, started=lambda pid: None, sleep=self.fail)
        self.assertIn('exited', died.exception.problem)
        self.assertIn('viewer.log', died.exception.action)

    def test_another_viewer_or_program_on_the_port_is_refused_not_doubled(self):
        spawn = mock.Mock()
        with self.assertRaises(launch.LaunchError) as other_viewer:
            launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn, answers=lambda p: True,
                                 started=lambda pid: None)
        self.assertIn('did not start', other_viewer.exception.problem)
        with self.assertRaises(launch.LaunchError) as busy:
            launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn, answers=lambda p: False,
                                 free=lambda p: False)
        self.assertIn('in use', busy.exception.problem)
        spawn.assert_not_called()

    def test_a_new_viewer_is_started_once_and_waited_for(self):
        answers = iter([False, False, True])
        spawn = mock.Mock(return_value=777)
        state = launch.ensure_viewer(self.desk, 8770, 'http://127.0.0.1:1', self.log, spawn=spawn,
                                     answers=lambda p: next(answers), free=lambda p: True,
                                     started=lambda pid: 555 if pid == 777 else None, sleep=lambda s: None,
                                     owns_listener=lambda *_: True, served_desk=lambda *_: True)
        self.assertEqual(state, 'started')
        spawn.assert_called_once_with('viewer', launch.viewer_argv(self.desk, 8770, 'http://127.0.0.1:1'))
        self.assertEqual({k: launch.read_record(self.desk)[k] for k in ('pid', 'started')}, {'pid': 777, 'started': 555})

    def test_the_default_spawn_is_given_this_desk(self):
        # The real spawn_hidden takes (desk, name, argv); the default path must pass the desk (bug seen on a real run).
        answers = iter([False, True])
        with mock.patch.object(launch, 'spawn_hidden', return_value=778) as real:
            state = launch.ensure_viewer(self.desk, 8770, None, self.log, answers=lambda p: next(answers),
                                         free=lambda p: True, started=lambda pid: 5 if pid == 778 else None,
                                         sleep=lambda s: None, owns_listener=lambda *_: True,
                                         served_desk=lambda *_: True)
        self.assertEqual(state, 'started')
        real.assert_called_once_with(self.desk, 'viewer', launch.viewer_argv(self.desk, 8770, None))

    def test_the_live_desk_and_its_mailpit_ports_are_refused(self):
        live = Path(self.tmp.name) / launch.LIVE_DESK_NAMES[0]
        live.mkdir()
        with self.assertRaises(launch.LaunchError):
            launch.refuse_live_desk(live)
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_port': 41025, 'mailpit_http': 'http://127.0.0.1:57395'}),
                                             encoding='utf-8')
        with self.assertRaises(launch.LaunchError):
            launch.refuse_live_desk(self.desk)
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_port': 41025, 'mailpit_http': 'http://127.0.0.1:41026'}),
                                             encoding='utf-8')
        launch.refuse_live_desk(self.desk)  # a disposable desk with its own ports passes

    def test_an_answering_mailpit_still_goes_through_the_shared_mailbox_guard(self):
        import bootstrap as imported  # the module launch.ensure_mailpit imports
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_port': 41025, 'mailpit_http': 'http://127.0.0.1:41026'}),
                                             encoding='utf-8')
        refusal = imported.SetupError('Mailpit', 'stale mail.json: another desk', 'give this desk its own Mailpit')
        with mock.patch.object(imported, 'start_mailpit', side_effect=refusal) as guard:
            with self.assertRaises(launch.LaunchError) as refused:
                launch.ensure_mailpit(self.desk, launch_args(), self.log)
        guard.assert_called_once()
        self.assertIn('another desk', refused.exception.problem)

    def test_a_running_desk_is_reused_and_a_stopped_one_runs_the_start_steps(self):
        with mock.patch.object(launch, 'launcher_start_class') as cls:
            self.assertEqual(launch.start_desk(self.desk, launch_args(), self.log, running=lambda d: True), 'reused')
            cls.assert_not_called()
            self.assertEqual(launch.start_desk(self.desk, launch_args(), self.log, running=lambda d: False),
                             'started')
        cls.return_value.assert_called_once()
        cls.return_value.return_value.run_all.assert_called_once_with()

    def test_a_headless_restart_uses_recovery_without_enrollment_or_a_viewer(self):
        import monitor
        import start
        now = time.time()
        opener = mock.Mock()
        with (mock.patch.object(start, 'recovery_setup') as qualified,
              mock.patch.object(launch, 'ensure_mailpit'),
              mock.patch.object(launch, 'ensure_gateways'),
              mock.patch.object(launch, 'ensure_viewer') as viewer,
              mock.patch.object(launch, 'launcher_start_class') as cls,
              mock.patch.object(launch, 'ready', return_value=True),
              mock.patch.object(monitor, 'process_owners', return_value=(True, True)),
              mock.patch.object(monitor, 'read_json', return_value={'state': 'running', 'guarded': True,
                                                                  'at': now})):
            self.assertEqual(launch.launch(self.desk, launch_args(recover=True), self.log, opener=opener), 0)
        qualified.assert_called_once_with(self.desk)
        cls.return_value.return_value.recover_existing.assert_called_once_with()
        cls.return_value.return_value.run_all.assert_not_called()
        viewer.assert_not_called()
        opener.assert_not_called()

    def test_headless_restart_leaves_a_process_stop_and_skips_dependencies(self):
        import start
        directory = self.desk / '.monitor'
        directory.mkdir()
        stop = directory / 'stop.flag'
        stop.touch()
        with (mock.patch.object(start, 'recovery_setup'),
              mock.patch.object(launch, 'ensure_mailpit') as mailpit,
              mock.patch.object(launch, 'ensure_gateways') as gateway):
            self.assertEqual(launch.launch(self.desk, launch_args(recover=True), self.log), 0)
        self.assertTrue(stop.is_file())
        mailpit.assert_not_called()
        gateway.assert_not_called()

    def test_chooser_opens_pinned_viewer_only_after_qualified_recovery(self):
        import monitor
        import start
        opener=mock.Mock(); args=launch_args(recover=True,show_recovered_viewer=True, viewer="fixture-export")
        with (mock.patch.object(start,'recovery_setup'), mock.patch.object(launch,'fixed_viewer_manifest') as pin,
              mock.patch.object(launch,'ensure_mailpit',return_value='fixture-mail'),
              mock.patch.object(launch,'ensure_gateways'), mock.patch.object(launch,'ensure_viewer') as viewer,
              mock.patch.object(launch,'start_desk'), mock.patch.object(launch,'ready',side_effect=[False,True]),
              mock.patch.object(monitor,'process_owners',return_value=(True,True)),
              mock.patch.object(monitor,'read_json',return_value={'state':'running','guarded':True,'at':time.time()})):
            self.assertEqual(launch.launch(self.desk,args,self.log,opener=opener),1)
            viewer.assert_not_called(); opener.assert_not_called()
            self.assertEqual(launch.launch(self.desk,args,self.log,opener=opener),0)
            pin.assert_called_with("fixture-export")
            viewer.assert_called_once_with(self.desk,args.port,'fixture-mail',self.log,viewer="fixture-export")
            opener.assert_called_once_with(launch.viewer_url(args.port),self.desk)

    def test_a_second_launcher_while_one_is_starting_starts_nothing(self):
        held = launch.acquire_lock(self.desk)
        try:
            notify = mock.Mock()
            with mock.patch.object(launch, 'ensure_mailpit') as mailpit:
                self.assertEqual(launch.launch(self.desk, launch_args(), self.log, notify=notify), 0)
            mailpit.assert_not_called()
            self.assertIn('already starting', notify.call_args.args[0])
        finally:
            held.close()

    def test_a_lock_problem_that_is_not_a_held_lock_is_reported_as_such(self):
        import errno
        import msvcrt
        with mock.patch.object(msvcrt, 'locking', side_effect=OSError(errno.EIO, 'I/O error')):
            with self.assertRaises(launch.LaunchError) as broken:
                launch.acquire_lock(self.desk)
        self.assertIn('cannot be taken', broken.exception.problem)
        with mock.patch.object(msvcrt, 'locking', side_effect=OSError(errno.EACCES, 'held')):
            self.assertIsNone(launch.acquire_lock(self.desk))

    def test_the_working_desk_is_not_waited_on(self):
        import asyncio
        cls = launch.launcher_start_class()
        runner = cls(self.desk, launch.start_args(launch_args()), 'again', out=self.log)
        with mock.patch.object(cls, 'wait_idle') as wait:
            self.assertEqual(asyncio.run(runner.skip_messages({}, 'Run is on')), {})
        wait.assert_not_called()

    # --- the window ---------------------------------------------------------------------------------------

    def test_edge_gets_its_own_app_window(self):
        popen, browser = mock.Mock(), mock.Mock()
        how = launch.open_window('http://127.0.0.1:8770/prototype/', self.desk, edge_finder=lambda: 'C:/e/msedge.exe',
                                 popen=popen, browser=browser)
        self.assertEqual(how, 'edge')
        self.assertEqual(popen.call_args.args[0], launch.window_argv('C:/e/msedge.exe',
                                                                     'http://127.0.0.1:8770/prototype/', self.desk))
        self.assertTrue((self.desk / launch.WINDOW_DIR).is_dir())
        browser.assert_not_called()

    def test_without_edge_the_default_browser_opens_and_says_so(self):
        popen, browser = mock.Mock(), mock.Mock()
        self.assertEqual(launch.open_window('http://u/', self.desk, edge_finder=lambda: None, popen=popen,
                                            browser=browser), 'browser')
        popen.assert_not_called()
        browser.assert_called_once_with('http://u/')
        notify = mock.Mock()
        with mock.patch.object(launch, 'ensure_mailpit', return_value=None), \
                mock.patch.object(launch, 'ensure_gateways'), \
                mock.patch.object(launch, 'ensure_viewer', return_value='started'), \
                mock.patch.object(launch, 'start_desk', return_value='reused') as started, \
                mock.patch.object(launch, 'readiness', return_value=('Run is OFF', [])):
            code = launch.launch(self.desk, launch_args(), self.log, opener=lambda url, desk: 'browser', notify=notify)
        self.assertEqual(code, 0)
        self.assertIn('Edge was not found', notify.call_args.args[0])
        started.assert_called_once()

    def test_launch_returns_failure_if_readiness_cannot_be_confirmed(self):
        with (mock.patch.object(launch, 'ensure_mailpit', return_value=None),
              mock.patch.object(launch, 'ensure_gateways'),
              mock.patch.object(launch, 'ensure_viewer', return_value='started'),
              mock.patch.object(launch, 'start_desk', return_value='reused'),
              mock.patch.object(launch, 'readiness', return_value=('Run is OFF', ['monitor unverified']))):
            code = launch.launch(self.desk, launch_args(), self.log, opener=lambda url, desk: 'edge')
        self.assertEqual(code, 1)
        self.assertTrue(any('Desk not ready: monitor unverified' in line for line in self.lines))

    def test_find_edge_falls_back_to_its_install_folders_or_none(self):
        env = {'ProgramFiles(x86)': 'C:/PF86', 'LOCALAPPDATA': 'C:/LA'}
        want = str(Path('C:/LA') / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe')
        self.assertEqual(launch.find_edge(env, which=lambda n: None, is_file=lambda p: p == want), want)
        self.assertIsNone(launch.find_edge(env, which=lambda n: None, is_file=lambda p: False))
        self.assertEqual(launch.find_edge(env, which=lambda n: 'C:/on-path/msedge.exe'), 'C:/on-path/msedge.exe')

    # --- stop -----------------------------------------------------------------------------------------------

    def signed_control_result(self):
        import owner_controls
        signed = self.desk / '.monitor' / owner_controls.CONTROLS_DIR / '123.json'
        return subprocess.CompletedProcess([], 0, json.dumps({'written': str(signed)}), '')

    def test_stop_asks_first_then_signs_the_owner_stop(self):
        run = mock.Mock(return_value=self.signed_control_result())
        ask = mock.Mock(return_value=launch.IDNO)
        self.assertEqual(launch.stop(self.desk, self.log, ask=ask, run=run), 0)
        run.assert_not_called()
        flags = ask.call_args.args[2]
        self.assertEqual(flags & 0xF, launch.MB_YESNO)
        self.assertTrue(flags & launch.MB_DEFBUTTON2, 'Enter must mean No')
        ask.return_value = launch.IDYES
        self.assertEqual(launch.stop(self.desk, self.log, ask=ask, run=run, applied=lambda d, name: d == self.desk and name == '123.json'), 0)
        argv = run.call_args.args[0]
        self.assertEqual(argv[-3:], ['sign-control', '--action', 'stop'])
        self.assertIn(str(REPO / 'runtime' / 'ethos' / 'owner_controls.py'), argv)
        self.assertIn('STOP applied', ask.call_args.args[0])

    def test_a_signed_stop_the_desk_never_applies_is_said_plainly(self):
        run = mock.Mock(return_value=self.signed_control_result())
        ask = mock.Mock(return_value=launch.IDYES)
        checks = []
        code = launch.stop(self.desk, self.log, ask=ask, run=run, applied=lambda d, name: checks.append((d, name)) or False,
                           wait=0, sleep=lambda s: None)
        self.assertEqual(code, 1)
        self.assertTrue(checks)
        self.assertIn('has not applied it', ask.call_args.args[0])

    def test_the_real_stop_check_reads_the_ledger_and_the_desk(self):
        self.assertFalse(launch.stop_applied(self.desk, '123.json'))  # nothing recorded: not applied
        import owner_controls
        import objectives
        existing = {'action': 'stop', 'file': '122.json', 'channel': owner_controls.VISUALIZER_CHANNEL,
                    'desk_id': owner_controls.desk_id(self.desk)}
        with (mock.patch.object(owner_controls, 'read_ledger',
                                return_value={'stopped': True, 'applied': [existing]}),
              mock.patch.object(owner_controls, 'desk_held', return_value=True),
              mock.patch.object(objectives, 'load', return_value={'run': {}})):
            self.assertFalse(launch.stop_applied(self.desk, '123.json'))
            self.assertTrue(launch.stop_applied(self.desk, '122.json'))

    # --- environment, Mailpit ports, the ready box, the log fallback ------------------------------------------

    def test_main_applies_the_recorded_environment_first(self):
        launch.record_env(self.desk, {'HERMES_HOME': 'D:/hermes-test', 'AGENTWARE_COMPOSE_PROJECT': 'desk-two',
                                      'UNRELATED': 'x'})
        self.assertEqual(json.loads(launch.env_path(self.desk).read_text(encoding='utf-8')),
                         {'HERMES_HOME': 'D:/hermes-test', 'AGENTWARE_COMPOSE_PROJECT': 'desk-two'})
        seen = {}

        def fake_launch(desk, args, log):
            seen.update(home=os.environ.get('HERMES_HOME'), project=args.compose_project)
            return 0
        clean = {k: v for k, v in os.environ.items() if k not in launch.ENV_KEYS}
        cwd = os.getcwd()
        try:
            with mock.patch.dict(os.environ, clean, clear=True), mock.patch.object(launch, 'launch', fake_launch), \
                    mock.patch.object(launch, 'hide_consoles'):
                self.assertEqual(launch.main(['--desk', str(self.desk)]), 0)
        finally:
            os.chdir(cwd)
        self.assertEqual(seen, {'home': 'D:/hermes-test', 'project': 'desk-two'})

    def test_the_desk_record_wins_over_an_inherited_environment(self):
        # Real run: a user-level HERMES_HOME (the owner's live home) was inherited by a double click and won,
        # pointing a disposable desk's launch at the live home. The desk's own record must win, unchanged.
        launch.record_env(self.desk, {'HERMES_HOME': 'D:/desk-home'})
        environ = {'HERMES_HOME': 'D:/live-home', 'HERMES_BIN': 'D:/bin/hermes.exe'}
        self.assertEqual(launch.apply_env(self.desk, environ), ['HERMES_HOME', 'HERMES_BIN'])
        self.assertEqual(environ['HERMES_HOME'], 'D:/desk-home')
        self.assertNotIn('HERMES_BIN', environ)
        self.assertEqual(launch.read_env(self.desk), {'HERMES_HOME': 'D:/desk-home'})

    def test_enrolled_desk_without_saved_environment_does_not_seed_foreign_settings(self):
        (self.desk / 'role-bindings.json').write_text('{}', encoding='utf-8')
        with self.assertRaises(launch.LaunchError):
            launch.apply_env(self.desk, {'HERMES_HOME': 'D:/unrelated-home'})
        self.assertFalse(launch.env_path(self.desk).exists())

    def test_invalid_saved_environment_stops_before_inherited_profile_is_used(self):
        launch.record_env(self.desk, {})
        launch.env_path(self.desk).write_text('[]', encoding='utf-8')
        environ = {'HERMES_HOME': 'D:/unrelated-home'}
        with self.assertRaises(launch.LaunchError):
            launch.apply_env(self.desk, environ)

    def test_a_missing_record_is_written_once_from_this_environment(self):
        environ = {'HERMES_HOME': 'D:/wrapper-home'}
        self.assertEqual(launch.apply_env(self.desk, environ), [])
        self.assertEqual(launch.read_env(self.desk), {'HERMES_HOME': 'D:/wrapper-home'})

    def test_setup_records_the_environment_beside_the_shortcuts(self):
        bootstrap = load('setup/bootstrap.py', 'bootstrap_env_under_test')
        sys.path.insert(0, str(REPO / 'setup'))
        import launch as imported
        args = argparse.Namespace(desktop_shortcut=False, compose_project=bootstrap.PROJECT, explicit_project=False,
                                  permissions='full', no_mailpit=False, provider=None, model=None, reasoning=None,
                                  timeout=900)
        with mock.patch.dict(os.environ, {'ETHOS_OWNER_HOME': 'D:/owner-test'}), \
                mock.patch.object(imported, 'make_shortcuts', return_value=[]):
            bootstrap.make_shortcuts(self.desk, args)
        self.assertEqual(imported.read_env(self.desk).get('ETHOS_OWNER_HOME'), 'D:/owner-test')

    def test_mailpit_keeps_the_ports_mail_json_names(self):
        import bootstrap as imported
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_port': 41025, 'mailpit_http': 'http://127.0.0.1:41026'}),
                                             encoding='utf-8')
        with mock.patch.object(imported, 'start_mailpit', return_value={'http': '127.0.0.1:41026',
                                                                        'smtp': '127.0.0.1:41025'}) as up:
            self.assertEqual(launch.ensure_mailpit(self.desk, launch_args(), self.log), 'http://127.0.0.1:41026')
        self.assertEqual(up.call_args.args[:2], (41025, 41026))
        moved = imported.SetupError('Mailpit', 'Mailpit publishes SMTP on 127.0.0.1:50000, not the asked port 41025',
                                    'stop it (docker compose ... down) and run Setup.cmd again')
        with mock.patch.object(imported, 'start_mailpit', side_effect=moved):
            with self.assertRaises(launch.LaunchError) as refused:
                launch.ensure_mailpit(self.desk, launch_args(), self.log)
        self.assertIn('mail.json names SMTP 41025 and HTTP 41026', refused.exception.problem)
        self.assertIn(f'double-click {launch.DISPLAY_NAME} again', refused.exception.action)
        self.assertNotIn('Setup.cmd again', refused.exception.action)

    def ready_line(self, run, *, task=None, owners=(True, True), child=None, watcher_live=True,
                   monitor_guard=True, inbox_guard=True):
        import inbox
        import monitor
        import objectives
        notify, lines = mock.Mock(), []
        child = {'state': 'running', 'guarded': True, 'owner_controls': {'ok': True}} if child is None else child
        with (mock.patch.object(objectives, 'load', return_value={'run': run, 'current_task': task}),
              mock.patch.object(monitor, 'process_owners', return_value=owners),
              mock.patch.object(monitor, 'read_json', return_value=child),
              mock.patch.object(monitor, 'guard_held', return_value=monitor_guard),
              mock.patch.object(inbox, 'watcher_state', return_value={'live': watcher_live}),
              mock.patch.object(inbox, 'lock_held', return_value=inbox_guard)):
            launch.ready(self.desk, lines.append, notify)
        notify.assert_not_called()  # the Viewer shows the state; no box to dismiss
        return lines[-1]

    def test_desk_ready_distinguishes_rest_owner_stop_setup_off_and_timer_without_a_box(self):
        paused = {'enabled': False, 'owner_hold': False, 'set_by': 'role:worker:fixture'}
        timed = {'enabled': True, 'owner_hold': False, 'run_id': 'fixture',
                 'timer': {'deadline': time.time() - 10}}
        cases = (({'enabled': False, 'owner_hold': True},
                  'Run is OFF (stopped by owner; press Start work in the Viewer)'),
                 ({'enabled': False, 'owner_hold': False}, 'Run is OFF (press Start work in the Viewer)'),
                 ({'enabled': True, 'owner_hold': False}, 'Run is ON'),
                 (paused, 'resting between orders (new work resumes automatically)'),
                 (dict(timed, enabled=False, set_by='timer:fixture'),
                  'Run is OFF (timer expired; press Start work in the Viewer)'),
                 (timed, 'Run is finishing existing work (timer elapsed; no new orders)'),
                 (dict(timed, **paused), 'Run is OFF (timer elapsed; awaiting monitor expiry)'))
        for run, said in cases:
            with self.subTest(run=run):
                self.assertEqual(self.ready_line(run), 'Desk ready: ' + said)
        self.assertIn('resting between orders', self.ready_line(paused, task={'id': 'w', 'state': 'waiting'}))

    def test_ready_does_not_mislabel_a_legacy_open_task_pause_as_rest(self):
        run = {'enabled': False, 'owner_hold': False, 'set_by': 'role:worker:fixture'}
        for task in ({'id': 't', 'state': 'open'}, {}, [], 'unknown'):
            with self.subTest(task=task):
                line = self.ready_line(run, task=task)
                self.assertTrue(line.startswith('Desk not ready:'))
                self.assertIn('paused with an unfinished task', line)
                self.assertNotIn('resting between orders', line)
                self.assertNotIn('resumes automatically', line)

    def test_ready_requires_monitor_child_and_inbox_guard_proof(self):
        run = {'enabled': True, 'owner_hold': False}
        cases = (({'owners': (False, False)}, 'monitor not running'),
                 ({'owners': (True, False)}, 'supervisor is starting or restarting it'),
                 ({'monitor_guard': False}, 'monitor presence is unverified'),
                 ({'child': {}}, 'monitor has not recorded a guarded running cycle'),
                 ({'child': []}, 'monitor has not recorded a guarded running cycle'),
                 ({'child': {'state': 'stopped', 'guarded': True}}, 'monitor has not recorded'),
                 ({'child': {'state': 'running', 'guarded': False}}, 'monitor has not recorded'),
                 ({'child': {'state': 'running', 'guarded': True, 'owner_controls': {'ok': False}}},
                  'monitor cannot verify owner controls'),
                 ({'watcher_live': False}, 'inbox watcher not running'),
                 ({'inbox_guard': False}, 'inbox watcher presence is unverified'))
        for change, reason in cases:
            with self.subTest(change=change):
                line = self.ready_line(run, **change)
                self.assertTrue(line.startswith('Desk not ready:'))
                self.assertIn(reason, line)
                self.assertIn('Run is ON', line)
        self.assertFalse((self.desk / '.monitor').exists(), 'readiness must not create a monitor directory')

    def test_monitor_stop_marker_prevents_ready_even_with_live_locks(self):
        directory = self.desk / '.monitor'
        directory.mkdir()
        (directory / 'stop.flag').write_text('stop requested\n', encoding='utf-8')
        line = self.ready_line({'enabled': True, 'owner_hold': False})
        self.assertTrue(line.startswith('Desk not ready: monitor stop requested'))
        self.assertEqual((directory / 'stop.flag').read_text(), 'stop requested\n')

    def test_ready_rejects_unreadable_or_unconfirmed_run_state(self):
        for run in (None, [], {}, {'enabled': True}, {'enabled': True, 'owner_hold': None},
                    {'enabled': 1, 'owner_hold': False}):
            with self.subTest(run=run):
                self.assertTrue(self.ready_line(run).startswith('Desk not ready: the Run state could not be read'))

    def test_ready_handles_malformed_monitor_metadata_through_the_real_owner_probe(self):
        import monitor
        import objectives
        directory = self.desk / '.monitor'
        directory.mkdir()
        metadata = directory / monitor.CHILD
        metadata.write_text('[]', encoding='utf-8')
        notify = mock.Mock()
        with mock.patch.object(objectives, 'load', return_value={'run': {'enabled': True, 'owner_hold': False}}):
            launch.ready(self.desk, self.log, notify)
        self.assertTrue(self.lines[-1].startswith('Desk not ready:'))
        self.assertIn('status could not be verified', self.lines[-1])
        self.assertEqual(metadata.read_text(), '[]')
        notify.assert_not_called()

    def test_fresh_monitor_metadata_without_a_live_guard_does_not_prove_ready(self):
        import monitor
        import objectives
        directory = self.desk / '.monitor'
        directory.mkdir()
        (directory / monitor.CHILD).write_text(json.dumps({'state': 'running', 'guarded': True,
            'pid': os.getpid(), 'at': time.time(), 'owner_controls': {'ok': True}}), encoding='utf-8')
        notify = mock.Mock()
        with mock.patch.object(objectives, 'load', return_value={'run': {'enabled': True, 'owner_hold': False}}):
            launch.ready(self.desk, self.log, notify)
        self.assertTrue(self.lines[-1].startswith('Desk not ready: monitor not running'))
        notify.assert_not_called()

    def test_a_log_that_cannot_be_written_still_gives_a_box(self):
        cwd = os.getcwd()
        try:
            with mock.patch.object(launch, 'Log', side_effect=PermissionError('read-only desk')), \
                    mock.patch.object(launch, 'message') as box:
                self.assertEqual(launch.main(['--desk', str(self.desk)]), 1)
        finally:
            os.chdir(cwd)
        self.assertIn('could not write its log', box.call_args.args[0])


    def test_without_a_message_box_a_question_is_answered_no(self):
        run = mock.Mock(return_value=subprocess.CompletedProcess([], 0, '', ''))
        broken = mock.Mock()
        broken.user32.MessageBoxW.side_effect = OSError('no desktop')
        failed = mock.Mock()
        failed.user32.MessageBoxW.return_value = 0  # MessageBoxW's own failure value
        for windll in (broken, failed):
            with mock.patch('ctypes.windll', windll, create=True), mock.patch('sys.stderr', new=io.StringIO()):
                self.assertEqual(launch.message('Sign?', flags=launch.MB_YESNO), launch.IDNO)
                self.assertNotEqual(launch.message('Note'), launch.IDYES)
                self.assertEqual(launch.stop(self.desk, self.log, run=run), 0)
        run.assert_not_called()

    def test_shortcut_arguments_carry_the_setup_choices(self):
        line = launch.launcher_arguments(self.desk, provider='openai-api', model='m-1', reasoning='low', timeout=1200)
        self.assertEqual(line[4:], ['--provider', 'openai-api', '--model', 'm-1', '--reasoning', 'low',
                                    '--timeout', '1200'])
        args = launch.parse(['--desk', str(self.desk), *line[4:]])
        built = launch.start_args(args)
        self.assertEqual((built.provider, built.model, built.reasoning, built.timeout),
                         ('openai-api', 'm-1', 'low', 1200))
        self.assertEqual(launch.start_args(launch.parse(['--desk', str(self.desk)])).timeout, 900)


class ShortcutTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.desk = Path(self.tmp.name) / 'desk'
        self.desktop = Path(self.tmp.name) / 'Desktop'

    def tearDown(self):
        self.tmp.cleanup()

    def made(self, desktop):
        def write(argv, env, **kwargs):  # stands in for PowerShell: writes the files the plan names
            for item in json.loads(env['DESK_SHORTCUTS']):
                Path(item['path']).parent.mkdir(parents=True, exist_ok=True)
                Path(item['path']).write_bytes(b'lnk')
            return subprocess.CompletedProcess(argv, 0, '', '')
        run = mock.Mock(side_effect=write)
        finder = mock.Mock(return_value=self.desktop)
        paths = launch.make_shortcuts(self.desk, desktop=desktop, run=run, desktop_dir=finder)
        plan = json.loads(run.call_args.kwargs['env']['DESK_SHORTCUTS'])
        self.assertEqual([item['path'] for item in plan], paths)
        self.assertEqual(run.call_args.args[0][0], 'powershell')
        return plan, finder

    def test_shortcuts_go_only_into_the_desk_by_default(self):
        plan, finder = self.made(desktop=False)
        finder.assert_not_called()
        self.assertEqual(sorted(Path(item['path']).name for item in plan),
                         [f'{launch.DISPLAY_NAME}.lnk', f'{launch.STOP_NAME}.lnk'])
        self.assertTrue(all(Path(item['path']).parent == self.desk for item in plan))
        for item in plan:
            self.assertEqual(item['icon'], f'{self.desk / launch.LAUNCH_DIR / (launch.STOP_ICON if launch.STOP_NAME in item["path"] else launch.ICON).name},0')
            self.assertIn('desk_shortcut.py', item['arguments'])
            self.assertEqual(item['cwd'], str(self.desk / launch.LAUNCH_DIR))
        self.assertIn('--stop', next(i for i in plan if launch.STOP_NAME in i['path'])['arguments'])

    def test_a_success_code_without_the_files_is_a_failure(self):
        run = mock.Mock(return_value=subprocess.CompletedProcess([], 0, '', ''))
        with self.assertRaises(OSError) as missing:
            launch.make_shortcuts(self.desk, run=run)
        self.assertIn('missing', str(missing.exception))

    def test_the_desktop_gets_them_only_with_the_flag(self):
        plan, finder = self.made(desktop=True)
        finder.assert_called_once()
        self.assertEqual(sorted({str(Path(item['path']).parent) for item in plan}),
                         sorted({str(self.desk), str(self.desktop)}))

    def test_setup_passes_the_flag_through_and_a_failure_is_only_a_warning(self):
        bootstrap = load('setup/bootstrap.py', 'bootstrap_shortcut_under_test')
        args = argparse.Namespace(desktop_shortcut=False, compose_project=bootstrap.PROJECT, explicit_project=False,
                                  permissions='full', no_mailpit=False, provider='openai-api', model=None,
                                  reasoning=None, timeout=900)
        sys.path.insert(0, str(REPO / 'setup'))
        import launch as imported  # the module bootstrap.make_shortcuts imports
        with mock.patch.object(imported, 'make_shortcuts', return_value=[]) as made:
            bootstrap.make_shortcuts(self.desk, args)
        self.assertFalse(made.call_args.kwargs['desktop'])
        self.assertIsNone(made.call_args.kwargs['compose_project'])
        self.assertEqual(made.call_args.kwargs['provider'], 'openai-api')
        with mock.patch.object(imported, 'make_shortcuts', side_effect=OSError('no PowerShell')):
            self.assertIn('WARNING', bootstrap.make_shortcuts(self.desk, args))


class ChildProcessTest(unittest.TestCase):
    """Real processes in the real call shapes (short python children, no Hermes, Mailpit or Edge)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.desk = Path(self.tmp.name) / 'desk'
        self.desk.mkdir()
        self.start = load('setup/start.py', 'start_children_under_test')

    def tearDown(self):
        self.tmp.cleanup()

    def test_under_pythonw_children_use_the_sibling_python(self):
        folder = Path(self.tmp.name) / 'py'
        folder.mkdir()
        (folder / 'pythonw.exe').write_bytes(b'')
        (folder / 'python.exe').write_bytes(b'')
        with mock.patch.object(sys, 'executable', str(folder / 'pythonw.exe')):
            self.assertEqual(self.start.console_python(), str(folder / 'python.exe'))
        self.assertEqual(self.start.console_python(), sys.executable)  # python.exe stays itself

    def test_spawn_runs_hidden_with_its_output_in_the_desk_log(self):
        pid = self.start.Start.spawn(SimpleNamespace(desk=self.desk), 'probe',
                                     [sys.executable, '-c', 'print("probe says hello")'])
        self.assertIsInstance(pid, int)
        log = self.desk / '.start' / 'probe.log'
        deadline = time.monotonic() + 20
        while 'probe says hello' not in (log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''):
            self.assertLess(time.monotonic(), deadline, 'the spawned child wrote nothing to its log')
            time.sleep(0.2)

    def test_enroll_output_is_kept_in_enroll_log_and_shown(self):
        fake_repo = Path(self.tmp.name) / 'repo'
        (fake_repo / 'setup').mkdir(parents=True)
        (fake_repo / 'setup' / 'enroll.py').write_text(
            'import sys\nprint("enroll step 4 failed: no key")\nsys.exit(3)\n', encoding='utf-8')
        args = argparse.Namespace(provider='p', model='m', reasoning='high', permissions='full')
        shown = []
        runner = SimpleNamespace(desk=self.desk, args=args, note=shown.append)
        with mock.patch.object(self.start, 'REPO', fake_repo):
            code = self.start.Start.run_enroll(runner, ['--resume'])
        self.assertEqual(code, 3)
        log = (self.desk / '.start' / 'enroll.log').read_text(encoding='utf-8')
        self.assertIn('enroll step 4 failed: no key', log)
        self.assertTrue(any('enroll step 4 failed' in line for line in shown))

    def test_pasteable_commands_never_use_tilde(self):
        for text in (self.start.py(), self.start.script('setup/sample.py'),
                     self.start.sign_command(Path.home() / 'some-desk', Path.home() / 'hermes-x', 'start')):
            self.assertNotIn('~', text)

    def test_the_finish_names_the_command_that_works_for_the_run_state(self):
        home = Path(self.tmp.name) / 'hermes'
        held = self.start.run_on_step(self.desk, home, {'enabled': False, 'owner_hold': True, 'reason': 'x'})
        self.assertIn('sign-control --action start', held[1])
        off = self.start.run_on_step(self.desk, home, {'enabled': False, 'owner_hold': False, 'set_by': 'setup'})
        self.assertIn('objectives.py', off[1])
        self.assertIn(f'--root "{self.start.desk_arg(self.desk)}" run --owner-input', off[1])
        self.assertNotIn('sign-control', off[1])
        self.assertIsNone(self.start.run_on_step(self.desk, home, {'enabled': True, 'owner_hold': False})[1])

    def test_a_run_the_owner_timer_ended_needs_the_signed_start(self):
        home = Path(self.tmp.name) / 'hermes'
        expired = {'enabled': False, 'owner_hold': False, 'run_id': 'r1', 'set_by': 'timer:r1',
                   'timer': {'run_id': 'r1', 'deadline': 1.0}}
        self.assertTrue(self.start.objectives.timer_expired_by_timer(expired))
        self.assertIn('sign-control --action start', self.start.run_on_step(self.desk, home, expired)[1])
        paused_with_timer = {'enabled': False, 'owner_hold': False, 'set_by': 'role', 'timer': {'run_id': 'r2'}}
        self.assertIn('sign-control --action start', self.start.run_on_step(self.desk, home, paused_with_timer)[1])

    def test_an_unknown_hold_state_names_only_the_status_check(self):
        home = Path(self.tmp.name) / 'hermes'
        for run in ({'enabled': False}, {'enabled': False, 'owner_hold': None}):
            label, command = self.start.run_on_step(self.desk, home, run)
            self.assertIn('unknown', label)
            self.assertIn('monitor.py', command)
            self.assertIn('--status', command)
            self.assertNotIn('sign-control', command)
            self.assertNotIn(' run --owner-input', command)
            self.assertNotIn('~', command)

    def test_the_monitor_child_gets_the_supervisor_log(self):
        sys.path.insert(0, str(REPO / 'runtime' / 'ethos'))
        import monitor
        with open(Path(self.tmp.name) / 'monitor.log', 'w', encoding='utf-8') as handle, \
                mock.patch.object(sys, 'stdout', handle):
            self.assertIs(monitor.child_output()['stdout'], handle)
        with mock.patch.object(sys, 'stdout', io.StringIO()):
            self.assertEqual(monitor.child_output(), {})


class IconTest(unittest.TestCase):
    def test_both_icons_are_valid_ico_files_with_every_size(self):
        for path in (icon.START, icon.LAUNCH, icon.STOP):
            data = path.read_bytes()
            reserved, kind, count = struct.unpack_from('<HHH', data)
            self.assertEqual((reserved, kind), (0, 1), path.name)
            sizes = []
            for n in range(count):
                width, height, _, _, _, _, size, offset = struct.unpack_from('<BBBBHHII', data, 6 + 16 * n)
                self.assertLessEqual(offset + size, len(data), path.name)
                sizes.append(width or 256)
            self.assertEqual(sorted(sizes), [w for w, _ in icon.SIZES], path.name)

    def test_the_shortcuts_use_the_start_and_stop_icons(self):
        plan = launch.shortcut_plan(Path('C:/d'))
        self.assertEqual([p['icon'] for p in plan], [f"{Path('C:/d') / launch.LAUNCH_DIR / name},0" for name in (icon.LAUNCH.name, icon.STOP.name)])


if __name__ == '__main__':
    unittest.main()
