import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ETHOS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETHOS))
from role_notes import PEERS, publish, validate_bindings


class RoleNotesTest(unittest.TestCase):
    def setUp(self):
        temp_root = Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve()
        self.assertFalse(temp_root.is_relative_to(ETHOS.parents[1]))
        scratch = tempfile.TemporaryDirectory(dir=temp_root)
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.routes = json.loads((ETHOS / 'role-routes.json').read_bytes())
        self.bindings = {}
        self.objectives(False)
        for i, (role, spec) in enumerate(self.routes['roles'].items(), 1):
            cwd = self.root if role == 'worker' else self.root / 'roles' / role
            cwd.mkdir(exist_ok=True, parents=True)
            sid = 'local-' + f'{i:064x}'
            self.bindings[role] = {**spec, 'cwd': str(cwd), 'session_id': sid,
                                   'route': f"agent:{spec['profile']}:local:dm:{sid}",
                                   'provider': 'openai-api', 'source': 'cli', 'tools': ['read_file']}

    def objectives(self, enabled):
        (self.root / 'current-objectives.json').write_text(json.dumps({
            'schema': 'ethos.current-objectives.v1', 'run': {'enabled': enabled}, 'current_task': None}))

    def test_working_profile_shares_worker_director_and_continuity_but_not_intake(self):
        for role in ('worker', 'director', 'continuity'):
            self.assertEqual(self.routes['roles'][role]['profile'], 'default')
        self.assertNotEqual(self.routes['roles']['intake']['profile'], 'default')
        self.bindings['worker']['route'] = f"agent:main:local:dm:{self.bindings['worker']['session_id']}"
        self.assertEqual(set(validate_bindings(self.root, self.routes, self.bindings)), set(self.bindings))
        self.routes['roles']['intake']['profile'] = 'default'
        intake = self.bindings['intake']
        intake.update(profile='default', route=f"agent:main:local:dm:{intake['session_id']}")
        with self.assertRaisesRegex(ValueError, 'Intake.*separate profile'):
            validate_bindings(self.root, self.routes, self.bindings)

    def test_exact_preface_and_role_owned_files(self):
        saved = publish(self.root, self.routes, self.bindings, ETHOS.parents[1])
        self.assertEqual(len(saved), 4)
        prompt = (ETHOS.parents[1] / 'setup/PROMPT_01_SETUP_ETHOS_V0_25.md').read_text(encoding='utf-8')
        opener = next(line[2:] for line in prompt.splitlines() if line.startswith('> **Why you are in ETHOS.**'))
        worker = (self.root / 'AGENTS.md').read_text(encoding='utf-8')
        intake = (self.root / 'roles/intake/AGENTS.md').read_text(encoding='utf-8')
        self.assertTrue(worker.startswith(opener + '\n'))
        self.assertTrue(intake.startswith(opener + '\n'))
        self.assertIn('Worker end-of-turn rules (v2)', worker)
        rule = ('If no authorized work is underway and there is no actionable next step, '
                'record what would let work resume and turn Run off before ending. The objective may stay open.')
        self.assertEqual(worker.count(rule), 2)
        self.assertNotIn(rule, intake)
        self.assertIn("The owner's list (v1)", intake)
        self.assertNotIn('Worker end-of-turn rules', intake)
        self.assertIn(self.bindings['worker']['session_id'], intake)
        self.assertIn('`# Work order NNNNNN`', intake)
        self.assertIn('`Work requested: Yes.` or `Work requested: No.`', intake)
        self.assertEqual(saved, publish(self.root, self.routes, self.bindings, ETHOS.parents[1]))

    def test_lean_item_and_order_loops(self):
        publish(self.root, self.routes, self.bindings, ETHOS.parents[1])
        worker = (self.root / 'AGENTS.md').read_text(encoding='utf-8')
        intake = (self.root / 'roles/intake/AGENTS.md').read_text(encoding='utf-8')
        # Intake: one read message (page + run switch), one write message, a fixed skeleton, no template read.
        self.assertIn('In ONE message read `inbox/N/intake-page.md` and `current-objectives.json`', intake)
        self.assertIn('judge traps yourself from the full page', intake)
        self.assertIn('only where the page says a part was cut or is not text', intake)
        self.assertIn('`order.md` last. Several writes in one message are safe', intake)
        self.assertIn('never open an earlier order as a template, and do not re-read what you wrote', intake)
        self.assertIn('End your turn with one line.', intake)
        self.assertNotIn('two write_file', intake)
        for line in ('# Work order NNNNNN', 'Work requested: Yes.', '- Purchase order: <PO>', '- Shipment: <shipment>',
                     'FOR THE DIRECTOR', 'LEFT OUT', 'END OF ORDER'):
            self.assertIn(line, intake)
        self.assertNotIn('order_step.py', intake)
        # Worker: one order per turn through order_step with short relative commands.
        self.assertIn('`python -B operator/receiving/order_step.py prepare --order N`', worker)
        self.assertIn('`python -B operator/receiving/order_step.py finish --order N`', worker)
        self.assertIn('`operator/receiving/ORDER_STEP.md`', worker)
        self.assertIn('Do not open order.md, slips or sender records', worker)
        self.assertNotIn('intake-page.md', worker)

    def test_synthetic_calendar_routing_is_scoped_and_distinct_from_receiving(self):
        publish(self.root, self.routes, self.bindings, ETHOS.parents[1], qualified=True)
        worker = (self.root / 'AGENTS.md').read_text(encoding='utf-8')
        intake = (self.root / 'roles/intake/AGENTS.md').read_text(encoding='utf-8')
        self.assertIn('verified local demo sender', intake)
        self.assertIn('only to the fictional desk calendar', intake)
        self.assertIn('Work type: Synthetic calendar', intake)
        self.assertIn('Work type: Synthetic calendar', worker)
        self.assertIn('do NOT run the receiving preparation', worker)
        self.assertIn('book-demo --order N', worker)
        self.assertIn('output/calendar/calendar.json', worker)

    def test_worker_boundary_is_atomic_idempotent_and_upgrades_only_known_notes(self):
        held = publish(self.root, self.routes, self.bindings, ETHOS.parents[1], include_boundary=True)
        before = (self.root / 'AGENTS.md').read_bytes()
        self.assertEqual(before.count(b'## Operator task boundary'), 1)
        self.assertIn('base_sha256', held['worker'])
        qualified = publish(self.root, self.routes, self.bindings, ETHOS.parents[1], qualified=True,
                            include_boundary=True)
        after = (self.root / 'AGENTS.md').read_bytes()
        self.assertNotEqual(before, after)
        self.assertEqual(after.count(b'## Operator task boundary'), 1)
        self.assertEqual(qualified, publish(self.root, self.routes, self.bindings, ETHOS.parents[1],
                                           qualified=True, include_boundary=True))
        note = self.root / 'AGENTS.md'
        note.write_bytes(after + b'Owner-specific note')
        with self.assertRaises(ValueError):
            publish(self.root, self.routes, self.bindings, ETHOS.parents[1], qualified=True, include_boundary=True)
        self.assertTrue(note.read_bytes().endswith(b'Owner-specific note'))

    def test_qualified_notes_are_run_governed_and_use_exact_peer_bindings(self):
        publish(self.root, self.routes, self.bindings, ETHOS.parents[1], qualified=True)
        count = 0
        for role, own in self.bindings.items():
            text = (Path(own['cwd']) / 'AGENTS.md').read_text(encoding='utf-8')
            self.assertIn('Builder-qualified enrollment', text)
            self.assertIn('while run is on and no owner hold is present', text)
            self.assertNotIn('remain in standby', text)
            self.assertNotIn('`peer_ack`', text)
            self.assertNotIn('`peer_status`', text)
            for peer in PEERS[role]:
                b = self.bindings[peer]
                line = f"- `{peer}`: `{b['profile']}` / `{b['session_id']}` / `{b['route']}`."
                self.assertEqual(text.splitlines().count(line), 1)
                count += 1
            if role == 'intake':
                self.assertIn('No direct order-notice operation is enrolled for Intake', text)
                self.assertIn('Do not use a shell', text)
                self.assertNotIn('inspectable terminal command', text)
            else:
                self.assertIn('operator principal', text)
                self.assertIn('never resend a held or uncertain input', text)
        self.assertEqual(count, 9)

    def test_default_notes_do_not_qualify_the_desk(self):
        publish(self.root, self.routes, self.bindings, ETHOS.parents[1])
        text = (self.root / 'AGENTS.md').read_text(encoding='utf-8')
        self.assertIn('held setup', text)
        self.assertNotIn('Builder-qualified enrollment', text)
        self.assertNotIn('`peer_ack`', text)
        self.assertNotIn('`peer_status`', text)

    def test_never_overwrite_existing_instructions_or_publish_others(self):
        note = self.root / 'roles/intake/AGENTS.md'
        note.write_text('Original owner instructions.')
        with self.assertRaisesRegex(ValueError, 'existing instructions'):
            publish(self.root, self.routes, self.bindings, ETHOS.parents[1])
        self.assertEqual(note.read_text(), 'Original owner instructions.')
        self.assertFalse((self.root / 'AGENTS.md').exists())

    def test_desk_file_wrapper_is_accepted_by_publish_and_the_cli(self):
        wrapped = {'schema': 'ethos.role-bindings.v1', 'roles': self.bindings}
        self.assertEqual(set(validate_bindings(self.root, self.routes, wrapped)), set(self.bindings))
        path = self.root / 'role-bindings.json'
        path.write_text(json.dumps(wrapped), encoding='utf-8')
        done = subprocess.run([sys.executable, '-B', str(ETHOS / 'role_notes.py'), '--root', str(self.root),
                               '--bindings', str(path)], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(set(json.loads(done.stdout)), set(self.bindings))
        self.assertTrue((self.root / 'roles/intake/AGENTS.md').is_file())

    def test_configured_provider_is_accepted_and_bindings_must_match_it(self):
        routes = json.loads(json.dumps(self.routes))
        routes['provider'] = 'openrouter'
        for spec in routes['roles'].values():
            spec.update(model='deepseek/deepseek-v4.1-flash', reasoning='high')
        with self.assertRaisesRegex(ValueError, 'binding'):
            validate_bindings(self.root, routes, self.bindings)  # still pinned to the old route
        for row in self.bindings.values():
            row.update(provider='openrouter', model='deepseek/deepseek-v4.1-flash', reasoning='high')
        self.assertEqual(set(validate_bindings(self.root, routes, self.bindings)), set(self.bindings))
        routes['provider'] = ''
        with self.assertRaisesRegex(ValueError, 'one named provider'):
            validate_bindings(self.root, routes, self.bindings)

    def test_example_bindings_carry_every_checked_field(self):
        example = json.loads((ETHOS.parents[1] / 'setup/role-bindings.example.json').read_bytes())
        self.assertEqual(example['schema'], 'ethos.role-bindings.v1')
        self.assertEqual(set(example['roles']), set(self.bindings))
        needed = {'session_id', 'profile', 'route', 'cwd', 'title', 'model', 'reasoning', 'provider', 'source'}
        for role, row in example['roles'].items():
            self.assertLessEqual(needed, set(row), role)
            self.assertEqual(row['source'], 'cli')

    def test_wrong_route_or_active_desk_refused(self):
        self.bindings['director']['reasoning'] = 'low'
        with self.assertRaisesRegex(ValueError, 'binding'):
            validate_bindings(self.root, self.routes, self.bindings)
        self.bindings['director']['reasoning'] = 'high'
        self.objectives(True)
        with self.assertRaisesRegex(ValueError, 'off and idle'):
            publish(self.root, self.routes, self.bindings, ETHOS.parents[1])

if __name__ == '__main__':
    unittest.main()
