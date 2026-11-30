"""Start Desk (setup/launch.py), its shortcuts and its icon.

No process is started: Mailpit, the Hermes gateways, the Viewer server, Edge, PowerShell and setup/start.py
are all replaced by fakes. Only a disposable desk folder is written.
"""
import argparse
import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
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
                                    '--port', '8770', '--mailpit', 'http://127.0.0.1:57395'])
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

    def test_user_folder_is_never_shown(self):
        home = os.path.expanduser('~')
        text = launch.scrub(f'{home}\\x and {home.replace(chr(92), "/")}/y and C:\\Users\\someone\\z')
        self.assertNotIn(home, text)
        self.assertNotIn('someone', text)
        self.assertIn('~', text)

    # --- reuse --------------------------------------------------------------------------------------------

    def test_a_running_viewer_of_this_desk_is_reused(self):
        launch.record_path(self.desk).parent.mkdir(parents=True)
        launch.record_path(self.desk).write_text(json.dumps({'pid': 4242, 'port': 8770}), encoding='utf-8')
        spawn = mock.Mock()
        state = launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn, answers=lambda p: True,
                                     alive=lambda pid: pid == 4242)
        self.assertEqual(state, 'reused')
        spawn.assert_not_called()

    def test_another_viewer_or_program_on_the_port_is_refused_not_doubled(self):
        spawn = mock.Mock()
        with self.assertRaises(launch.LaunchError) as other_viewer:
            launch.ensure_viewer(self.desk, 8770, None, self.log, spawn=spawn, answers=lambda p: True,
                                 alive=lambda pid: False)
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
                                     answers=lambda p: next(answers), free=lambda p: True, alive=lambda pid: False,
                                     sleep=lambda s: None)
        self.assertEqual(state, 'started')
        spawn.assert_called_once_with('viewer', launch.viewer_argv(self.desk, 8770, 'http://127.0.0.1:1'))
        self.assertEqual(launch.read_record(self.desk)['pid'], 777)

    def test_a_running_desk_is_reused_and_a_stopped_one_runs_the_start_steps(self):
        with mock.patch.object(launch, 'launcher_start_class') as cls:
            self.assertEqual(launch.start_desk(self.desk, launch_args(), self.log, running=lambda d: True), 'reused')
            cls.assert_not_called()
            self.assertEqual(launch.start_desk(self.desk, launch_args(), self.log, running=lambda d: False),
                             'started')
        cls.return_value.assert_called_once()
        cls.return_value.return_value.run_all.assert_called_once_with()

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

    def test_the_working_desk_is_not_waited_on(self):
        import asyncio
        cls = launch.launcher_start_class()
        runner = cls(self.desk, launch.start_args('full'), 'again', out=self.log)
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
                mock.patch.object(launch, 'start_desk', return_value='reused') as started:
            code = launch.launch(self.desk, launch_args(), self.log, opener=lambda url, desk: 'browser', notify=notify)
        self.assertEqual(code, 0)
        self.assertIn('Edge was not found', notify.call_args.args[0])
        started.assert_called_once()

    def test_find_edge_falls_back_to_its_install_folders_or_none(self):
        env = {'ProgramFiles(x86)': 'C:/PF86', 'LOCALAPPDATA': 'C:/LA'}
        want = str(Path('C:/LA') / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe')
        self.assertEqual(launch.find_edge(env, which=lambda n: None, is_file=lambda p: p == want), want)
        self.assertIsNone(launch.find_edge(env, which=lambda n: None, is_file=lambda p: False))
        self.assertEqual(launch.find_edge(env, which=lambda n: 'C:/on-path/msedge.exe'), 'C:/on-path/msedge.exe')

    # --- stop -----------------------------------------------------------------------------------------------

    def test_stop_asks_first_then_signs_the_owner_stop(self):
        run = mock.Mock(return_value=subprocess.CompletedProcess([], 0, '', ''))
        self.assertEqual(launch.stop(self.desk, self.log, ask=lambda *a: 7, run=run), 0)  # IDNO
        run.assert_not_called()
        self.assertEqual(launch.stop(self.desk, self.log, ask=lambda *a: launch.IDYES, run=run), 0)
        argv = run.call_args.args[0]
        self.assertEqual(argv[-3:], ['sign-control', '--action', 'stop'])
        self.assertIn(str(REPO / 'runtime' / 'ethos' / 'owner_controls.py'), argv)


class ShortcutTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.desk = Path(self.tmp.name) / 'desk'
        self.desktop = Path(self.tmp.name) / 'Desktop'

    def tearDown(self):
        self.tmp.cleanup()

    def made(self, desktop):
        run = mock.Mock(return_value=subprocess.CompletedProcess([], 0, '', ''))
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
            self.assertEqual(item['icon'], f'{launch.ICON},0')
            self.assertIn('launch.py', item['arguments'])
        self.assertIn('--stop', next(i for i in plan if launch.STOP_NAME in i['path'])['arguments'])

    def test_the_desktop_gets_them_only_with_the_flag(self):
        plan, finder = self.made(desktop=True)
        finder.assert_called_once()
        self.assertEqual(sorted({str(Path(item['path']).parent) for item in plan}),
                         sorted({str(self.desk), str(self.desktop)}))

    def test_setup_passes_the_flag_through_and_a_failure_is_only_a_warning(self):
        bootstrap = load('setup/bootstrap.py', 'bootstrap_shortcut_under_test')
        args = argparse.Namespace(desktop_shortcut=False, compose_project=bootstrap.PROJECT, explicit_project=False,
                                  permissions='full', no_mailpit=False)
        sys.path.insert(0, str(REPO / 'setup'))
        import launch as imported  # the module bootstrap.make_shortcuts imports
        with mock.patch.object(imported, 'make_shortcuts', return_value=[]) as made:
            bootstrap.make_shortcuts(self.desk, args)
        self.assertFalse(made.call_args.kwargs['desktop'])
        self.assertIsNone(made.call_args.kwargs['compose_project'])
        with mock.patch.object(imported, 'make_shortcuts', side_effect=OSError('no PowerShell')):
            self.assertIn('WARNING', bootstrap.make_shortcuts(self.desk, args))


class IconTest(unittest.TestCase):
    def test_the_icon_is_a_valid_ico_and_reproducible(self):
        data = (REPO / 'tools' / 'desk.ico').read_bytes()
        reserved, kind, count = struct.unpack_from('<HHH', data)
        self.assertEqual((reserved, kind), (0, 1))
        sizes = []
        for n in range(count):
            width, height, _, _, planes, bpp, size, offset = struct.unpack_from('<BBBBHHII', data, 6 + 16 * n)
            image = data[offset:offset + size]
            self.assertEqual(image[:8], b'\x89PNG\r\n\x1a\n')
            self.assertEqual(image[12:16], b'IHDR')
            w, h = struct.unpack_from('>II', image, 16)
            self.assertEqual((w, h), (width or 256, height or 256))
            self.assertEqual((planes, bpp), (1, 32))
            sizes.append(w)
        self.assertEqual(sizes, [16, 32, 48, 256])
        self.assertEqual(icon.ico_bytes(), data, 'run tools/make_desk_icon.py: the committed icon is out of date')


if __name__ == '__main__':
    unittest.main()
