import copy
import json
import sys
import time
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'setup'), str(ROOT / 'runtime' / 'ethos')]
import enroll
import judge
import bootstrap
import launch
import start
import role_notes
import role_plan


class RolePlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.file = self.root / 'role plan.json'
        settings = [('openai-api', 'worker-1', 'medium'),
                    ('anthropic', 'claude-opus', 'xhigh'),
                    ('openrouter', 'deepseek/deepseek-v4.1-flash', 'medium'),
                    ('openrouter', 'intake-free', 'low')]
        self.roles = {role: dict(provider=p, model=m, reasoning=r)
                      for role, (p, m, r) in zip(role_plan.ROLES, settings)}
        self.doc = dict(schema=role_plan.SCHEMA, roles=self.roles)
        self.file.write_text(json.dumps(self.doc), encoding='utf-8')

    def test_judge_carries_each_role_and_retry_path(self):
        self.assertEqual(role_plan.load(self.file, enroll.REASONING_LEVELS), self.roles)
        args = judge.parse(['--role-plan', str(self.file)])
        self.assertEqual(args.role_settings, self.roles)
        self.assertEqual(judge.setup_args(args).role_plan, self.file.resolve())
        self.assertIn(str(self.file.resolve()), judge.rerun_command(args))
        actual_start_args = bootstrap.start_args(judge.setup_args(args))
        actual_start = judge.judge_start_class(judge.Page(prompt=False))(
            self.root, actual_start_args, 'retry', out=lambda _: None)
        self.assertEqual(actual_start.args.role_plan, self.file.resolve())
        self.assertEqual(role_plan.load(actual_start.args.role_plan, enroll.REASONING_LEVELS), self.roles)
        with patch('start.subprocess.Popen') as spawn:
            spawn.return_value.stdout = []
            spawn.return_value.returncode = 0
            self.assertEqual(actual_start.run_enroll([]), 0)
        argv = spawn.call_args.args[0]
        self.assertEqual(argv[argv.index('--role-plan') + 1], str(self.file.resolve()))
        enrollment = object.__new__(enroll.Enrollment)
        enrollment.args = args
        self.assertEqual([enrollment.settings_for(r) for r in role_plan.ROLES], list(self.roles.values()))

    def test_invalid_shape_duplicate_and_unrecognized_effort_fail(self):
        original = self.file.read_text(encoding='utf-8')
        self.file.write_text(original.replace('"provider":', '"provider": "wrong", "provider":', 1),
                             encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'duplicate key'):
            role_plan.load(self.file, enroll.REASONING_LEVELS)
        for key, value in [('token', 'not-allowed'), ('reasoning', 'very-high')]:
            doc = copy.deepcopy(self.doc)
            doc['roles']['director'][key] = value
            self.file.write_text(json.dumps(doc), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'director'):
                role_plan.load(self.file, enroll.REASONING_LEVELS)

    def test_selection_survives_missing_original_and_conflicts_fail_without_write(self):
        saved = role_plan.remember(self.root, self.roles, enroll.REASONING_LEVELS)
        baseline = saved.read_bytes()
        self.file.unlink()
        self.assertEqual(role_plan.select(self.root, None, enroll.REASONING_LEVELS), self.roles)
        changed = copy.deepcopy(self.doc)
        changed['roles']['worker']['model'] = 'another-model'
        self.file.write_text(json.dumps(changed), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'differ'):
            role_plan.select(self.root, self.file, enroll.REASONING_LEVELS)
        with self.assertRaisesRegex(ValueError, 'differ'):
            role_plan.remember(self.root, changed['roles'], enroll.REASONING_LEVELS)
        self.assertEqual(saved.read_bytes(), baseline)

    def test_stale_and_future_heartbeats_never_count_as_fresh(self):
        now = time.time()
        child = dict(state='running', guarded=True, at=now-3)
        self.assertTrue(start.fresh_monitor_record(child, now))
        for seconds in (-800, 6):
            self.assertFalse(start.fresh_monitor_record(dict(child, at=now+seconds), now))
        self.assertFalse(start.fresh_monitor_record(dict(child, guarded=False), now))

    def test_interrupted_plugin_publish_retries_without_incomplete_guard(self):
        desk_enroll = enroll.Enrollment(type('Args', (), {
            'desk': self.root, 'dry_run': False, 'role_guard': False, 'resume': False})())
        source = ROOT / 'runtime' / 'ethos' / 'plugins' / 'ethos-intake-scope'
        target = self.root / 'plugins' / source.name
        with patch('enroll.shutil.copyfile', side_effect=OSError('simulated interrupted copy')):
            with self.assertRaises(OSError):
                desk_enroll.install_plugin(source, target)
        self.assertFalse(target.exists())
        desk_enroll.install_plugin(source, target)
        self.assertEqual((target / 'plugin.yaml').read_bytes(), (source / 'plugin.yaml').read_bytes())

    def test_fresh_judge_desks_get_distinct_stable_mailboxes(self):
        a, b = (self.root / n for n in ('desk-a', 'desk-b'))
        first = bootstrap.judge_compose_project(a, legacy='old-default')
        self.assertEqual(first, bootstrap.judge_compose_project(a, legacy='old-default'))
        self.assertNotEqual(first, bootstrap.judge_compose_project(b, legacy='old-default'))
        (a / '.start').mkdir(parents=True)
        (a / '.start' / 'judge-compose-project.json').write_text('{"name": "existing-safe-desk"}')
        self.assertEqual(bootstrap.judge_compose_project(a, legacy='old-default'), 'existing-safe-desk')

    def test_v2_bindings_require_exact_role_provider(self):
        routes = {'schema': 'ethos.role-routes.v2', 'source': 'cli', 'roles': {}}
        rows = {}
        for i, (role, spec) in enumerate(self.roles.items(), 1):
            profile = 'test-intake' if role == 'intake' else 'default'
            sid = f'local-{i:064x}'
            cwd = self.root if role == 'worker' else self.root / 'roles' / role
            cwd.mkdir(parents=True, exist_ok=True)
            route = dict(profile=profile, title=role, **spec)
            routes['roles'][role] = route
            rows[role] = dict(**route, source='cli', session_id=sid, cwd=str(cwd),
                              route=f'agent:{profile}:local:dm:{sid}')
        self.assertEqual(set(role_notes.validate_bindings(self.root, routes, rows)), set(self.roles))
        rows['intake']['provider'] = 'somewhere-else'
        with self.assertRaisesRegex(ValueError, 'intake binding'):
            role_notes.validate_bindings(self.root, routes, rows)


if __name__ == '__main__':
    unittest.main()
