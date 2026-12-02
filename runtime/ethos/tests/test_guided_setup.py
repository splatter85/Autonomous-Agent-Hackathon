from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'setup'))
import guided_setup as wizard


class GuidedSetupTests(unittest.TestCase):
    def test_windows_setup_uses_the_packaged_briefcase_for_all_dialogs(self):
        root = Mock()
        with patch.object(wizard, 'os', SimpleNamespace(name='nt', fspath=str)):
            wizard.apply_setup_icon(root)
        self.assertEqual(wizard.SETUP_ICON.name, 'desk.ico')
        root.iconbitmap.assert_called_once_with(default=str(wizard.SETUP_ICON))

    def test_missing_or_unreadable_icon_does_not_prevent_setup(self):
        root = Mock()
        root.iconbitmap.side_effect = wizard.tk.TclError('bad icon')
        with patch.object(wizard, 'os', SimpleNamespace(name='nt', fspath=str)):
            wizard.apply_setup_icon(root)
            with patch.object(wizard, 'SETUP_ICON', Mock(**{'is_file.return_value': False})):
                wizard.apply_setup_icon(root)
        self.assertEqual(root.iconbitmap.call_count, 1)

    def payload(self):
        return dict(provider='openrouter', model='deepseek/deepseek-v4.1-flash', providers=[
            dict(slug='openrouter', authenticated=True,
                 models=['deepseek/deepseek-v4.1-flash', 'anthropic/claude-sonnet-4.6',
                         'anthropic/claude-opus-4.6', 'mistralai/solar', 'x;bad'],
                 capabilities={'mistralai/solar': dict(reasoning=False)}),
            dict(slug='another', authenticated=False, models=['private-model'])])

    def test_signed_in_provider_only(self):
        provider, choices, preferred = wizard.model_catalog(self.payload())
        self.assertEqual(provider, 'openrouter')
        self.assertEqual(preferred, 'deepseek/deepseek-v4.1-flash')
        self.assertEqual(choices['mistralai/solar'], ('none',))
        self.assertNotIn('x;bad', choices)
        self.assertNotIn('private-model', choices)

    def test_unsigned_provider_does_not_proceed(self):
        data = self.payload()
        data['providers'][0]['authenticated'] = False
        with self.assertRaises(wizard.Blocked):
            wizard.model_catalog(data)

    def test_presets_match_desired_roles_and_thinking(self):
        _, models, _ = wizard.model_catalog(self.payload())
        cheap = wizard.preset(models, 'Cheap')
        self.assertEqual(set(cheap.values()), {('deepseek/deepseek-v4.1-flash', 'medium')})
        regular = wizard.preset(models, 'Regular')
        self.assertEqual(regular['worker'], ('anthropic/claude-sonnet-4.6', 'medium'))
        self.assertEqual(regular['director'], ('anthropic/claude-opus-4.6', 'medium'))
        expensive = wizard.preset(models, 'Expensive')
        self.assertEqual(expensive['continuity'], ('deepseek/deepseek-v4.1-flash', 'xhigh'))
        self.assertEqual(expensive['director'], ('anthropic/claude-opus-4.6', 'xhigh'))
        del models['anthropic/claude-opus-4.6']
        self.assertIsNone(wizard.preset(models, 'Regular'))

    def test_existing_desk_keeps_saved_roles(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            roles = {role: dict(provider='openrouter', model='deepseek/deepseek-v4.1-flash',
                                reasoning='medium') for role in wizard.ROLES}
            self.assertIsNone(wizard.continue_plan(p))
            wizard.role_plan.remember(p, roles, wizard.enroll.REASONING_LEVELS)
            self.assertEqual(wizard.continue_plan(p), roles)

    def test_docker_failures_keep_diagnostic(self):
        prereqs = wizard.judge.Prerequisites(SimpleNamespace(), which=lambda _: 'docker',
                     run=lambda *a, **k: SimpleNamespace(returncode=1, stderr='permission denied: Docker pipe'))
        self.assertFalse(prereqs.docker())
        self.assertIn('permission denied', prereqs.first_gap()[1])

    def test_hermes_newer_patch_flows_through(self):
        for version, allowed in (('0.23.4', True), ('0.23.5', True), ('0.24.0', True), ('0.23.3', False)):
            prereqs = wizard.judge.Prerequisites(SimpleNamespace(allow_other_hermes=False),
                which=lambda _: 'hermes', run=lambda *a, **k: SimpleNamespace(stdout=f'Hermes Agent v{version}'))
            self.assertEqual(prereqs.hermes(), allowed)

    def test_only_confirmed_plan_is_handed_to_console_backend(self):
        model = {r: dict(provider='openrouter', model='deepseek/deepseek-v4.1-flash', reasoning='medium')
                 for r in wizard.ROLES}
        def start(args, **kwargs):
            path = Path(args[args.index('--role-plan') + 1])
            self.assertEqual(wizard.role_plan.load(path, wizard.enroll.REASONING_LEVELS), model)
            self.assertIn('--no-prompt', args)
            self.assertEqual(kwargs['shell'] if 'shell' in kwargs else False, False)
            process = SimpleNamespace(stdout=['READY: OK\n'], wait=lambda: 0)
            return unittest.mock.MagicMock(__enter__=lambda *a: process, __exit__=lambda *a: None)
        with patch.object(wizard.subprocess,'Popen', side_effect=start):
            self.assertEqual(wizard.launch_setup(model, print, lambda _: None), 0)

class CombinedFlowTests(unittest.TestCase):
    def test_both_selections_advance_in_order_without_starting_jobs(self):
        try:
            root = wizard.tk.Tk()
        except wizard.tk.TclError:
            self.skipTest('Tk display unavailable')
        root.withdraw()
        try:
            with (patch.object(wizard.Wizard, 'check', autospec=True) as check,
                  patch('desk_modes.load_choices',return_value=()),
                  patch('desk_modes.save_choices') as save):
                app = wizard.Wizard(root)
                controls = app.frame.winfo_children()
                next(c for c in controls if isinstance(c, wizard.ttk.Checkbutton) and c['text'] == 'Hermes').invoke()
                next(c for c in controls if isinstance(c, wizard.ttk.Checkbutton) and c['text'] == 'Codex').invoke()
                next(c for c in controls if isinstance(c, wizard.ttk.Button) and c['text'] == 'Continue').invoke()
                self.assertEqual(app.harness, 'Hermes')
                self.assertEqual(app.pending_harnesses, ['Codex'])
                app.finish_harness('Ready')
                self.assertEqual(app.harness, 'Codex')
                app.finish_harness('Handoff pending')
                self.assertEqual(app.results, [('Hermes', 'Ready'), ('Codex', 'Handoff pending')])
                self.assertEqual(check.call_count, 2)
                self.assertEqual(save.call_args.args[2], ('Hermes','Codex'))
        finally:
            root.destroy()

    def test_codex_check_opens_exact_project_once_not_on_every_retry(self):
        backend = SimpleNamespace(
            discover=unittest.mock.Mock(return_value=dict(executable='codex.exe', signed_in=True,
                project_id=None, issues=['Exact local project not yet verified'])),
            open_project_folder=unittest.mock.Mock())
        app = wizard.Wizard.__new__(wizard.Wizard)
        app.harness = 'Codex'
        app.codex_launch_requested = False
        with patch.dict(sys.modules, guided_codex=backend), patch.object(wizard,'refresh_path'):
            for _ in range(2):
                with self.assertRaises(wizard.Blocked):
                    app.preflight_selected(lambda line: None)
        backend.open_project_folder.assert_called_once_with()

    def test_actual_director_single_line_confirmation_is_bounded(self):
        import start
        captured = ('Director (ETHOS Director v15) Read both files; Run is off with owner hold in place, '
                    'no work started. No access problem')
        self.assertTrue(start.confirms_enrollment_access('director', captured))
        self.assertTrue(start.confirms_enrollment_access('director', captured.replace(') Read', ')\nRead')))
        self.assertFalse(start.confirms_enrollment_access('worker', captured))
        self.assertFalse(start.confirms_enrollment_access('director', 'ACCESS PROBLEM: read failed\n' + captured))
        self.assertFalse(start.confirms_enrollment_access('director', captured.replace('Read both files', 'Cannot read both files')))
        self.assertFalse(start.confirms_enrollment_access('director', 'Do not say No access problem'))
