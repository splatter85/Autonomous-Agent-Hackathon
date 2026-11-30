from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'setup'))
import guided_setup as wizard


class GuidedSetupTests(unittest.TestCase):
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
