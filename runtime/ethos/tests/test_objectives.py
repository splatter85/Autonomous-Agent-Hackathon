import asyncio
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

SCRIPT = Path(__file__).resolve().parents[1] / 'objectives.py'
sys.path.insert(0, str(SCRIPT.parent))
from peer_inspection import inspect_peer


class ObjectivesTest(unittest.TestCase):
    def setUp(self):
        temp_root = Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve()
        self.assertFalse(temp_root.is_relative_to(SCRIPT.parents[2]))
        scratch = tempfile.TemporaryDirectory(dir=temp_root)
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.run_cli('init', '--objective', 'Check synthetic receiving work.', '--mode', 'rolling')

    def run_cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, '-B', str(SCRIPT), '--root', str(self.root), *args],
                                capture_output=True, text=True)
        if not ok:
            self.assertNotEqual(result.returncode, 0)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def archive(self, number, *, yes=True, attachments=None):
        """Capture and archive an item through the real spool step (inbox.complete_orders)."""
        import inbox
        item = self.root / 'inbox' / number
        item.mkdir(parents=True)
        (item / 'ticket.md').write_text('synthetic ticket')
        (item / 'source.json').write_text(json.dumps({'number': number, 'source': 'desk-drop', 'source_id': number}))
        order = self.root / 'work-orders' / number / 'order.md'
        order.parent.mkdir(parents=True)
        order.write_text(f"# Work order {number}\n\nWork requested: {'Yes' if yes else 'No'}.\n\nEND OF ORDER\n")
        for name, text in (attachments or {}).items():
            (order.parent / name).write_text(text)
        for folder in ('originals', 'no-work'):
            (self.root / folder).mkdir(exist_ok=True)
        inbox.complete_orders(self.root / 'inbox', self.root / 'work-orders', self.root / 'originals',
                              self.root / 'no-work')
        return order

    def test_starts_off_and_status_does_not_mutate(self):
        state = self.run_cli('status')
        self.assertFalse(state['run']['enabled'])
        self.assertFalse(state['run']['owner_hold'])
        self.assertEqual(self.run_cli('status'), state)

    def test_inspection_reports_only_the_enrolled_peers_queue_and_receipt(self):
        sid, aid = 'local-' + 'a' * 64, 'b' * 32
        binding = {'session_id': sid, 'profile': 'default', 'route': f'agent:main:local:dm:{sid}'}
        (self.root / 'role-bindings.json').write_text(json.dumps(
            {'schema': 'ethos.role-bindings.v1', 'roles': {'worker': binding}}))
        snapshot = {'session_id': sid, 'running': False, 'open_requests': [],
                    'prompts': [{'kind': 'approval', 'command': 'private approval details'}],
                    'pending': [{'admission_id': aid, 'text': 'private input content'}]}
        receipt = {'admission_id': aid, 'ref': {'session_id': sid}, 'status': 'terminal',
                   'outcome': 'completed', 'execution_generation': 3}
        gateway = AsyncMock()
        gateway.rpc.side_effect = [(snapshot, None), (snapshot, None), (receipt, None),
                                   (snapshot, None), ({**receipt, 'ref': {'session_id': 'other'}}, None)]
        with patch('peer_inspection.Gateway.open', return_value=gateway):
            status = asyncio.run(inspect_peer(self.root, 'worker'))
            self.assertEqual(status['pending_admission_ids'], [aid])
            self.assertEqual(status['open_approvals'][0]['role'], 'worker')
            self.assertNotIn('private', json.dumps(status))
            self.assertEqual(asyncio.run(inspect_peer(self.root, 'worker', aid))['outcome'], 'completed')
            with self.assertRaisesRegex(ValueError, 'receipt unavailable'):
                asyncio.run(inspect_peer(self.root, 'worker', aid))
        self.assertEqual([call.args[0] for call in gateway.rpc.await_args_list],
                         ['session.resume', 'session.resume', 'prompt.receipt', 'session.resume', 'prompt.receipt'])
        self.assertEqual(gateway.close.await_count, 3)

    def test_inspection_refuses_unknown_role_and_arbitrary_receipt_input(self):
        self.assertIn('invalid choice', self.run_cli('peer-status', 'unrelated-session', ok=False))
        self.assertIn('hexadecimal', self.run_cli('receipt', 'worker', '../other', ok=False))

    def bind(self, role='worker', session_id='local-fixture-role'):
        (self.root / 'role-bindings.json').write_text(json.dumps(
            {'schema': 'ethos.role-bindings.v1', 'roles': {role: {'session_id': session_id}}}))
        return session_id

    def test_run_requires_exactly_one_qualified_identity(self):
        self.assertIn('exactly one', self.run_cli('run', '--reason', 'x', ok=False))
        self.assertIn('role bindings', self.run_cli('run', '--reason', 'x', '--session', 'local-nope', ok=False))

    def test_unenrolled_session_is_refused(self):
        self.bind()
        self.assertIn('not an enrolled role session',
                      self.run_cli('run', '--reason', 'x', '--session', 'local-somebody-else', ok=False))
        self.assertFalse(self.run_cli('status')['run']['enabled'])

    def test_enrolled_role_sets_run_and_records_who_and_why(self):
        session_id = self.bind()
        out = self.run_cli('run', '--reason', 'Authorized synthetic receiving work', '--session', session_id)
        self.assertTrue(out['run']['enabled'])
        self.assertFalse(out['run']['owner_hold'])
        self.assertEqual(out['run']['set_by'], f'role:worker:{session_id[:16]}')
        self.assertEqual(out['run']['reason'], 'Authorized synthetic receiving work')
        self.assertEqual(self.run_cli('status'), out)

    def test_pause_cli_requires_a_waiting_task_and_preserves_its_checkpoint(self):
        worker = self.bind()
        self.run_cli('run', '--reason', 'authorized', '--session', worker)
        self.run_cli('task', '--id', 'sample-task', '--state', 'open', '--dependency', 'dock count')
        args = ('checkpoint', '--session', worker, '--id', 'sample-task', '--next-step', 'Verify saved report')
        marked = self.run_cli(*args)
        self.assertEqual(marked['current_task']['checkpoint']['next_step'], 'Verify saved report')
        self.assertEqual(self.run_cli(*args), marked)
        self.assertIn('state waiting', self.run_cli('pause', '--session', worker,
                                                  '--reason', 'Await dock count', ok=False))
        self.assertEqual(self.run_cli('status'), marked)  # refusal cannot stop Run or bump the revision
        waiting = self.run_cli('task', '--id', 'sample-task', '--state', 'waiting', '--dependency', 'dock count')
        paused = self.run_cli('pause', '--session', worker, '--reason', 'Await dock count')
        self.assertEqual(paused['current_task'], waiting['current_task'])
        self.assertEqual(paused['current_task']['checkpoint'], marked['current_task']['checkpoint'])
        self.assertEqual(paused['current_task']['dependencies'], ['dock count'])
        self.assertFalse(paused['run']['enabled'])
        self.assertFalse(paused['run']['owner_hold'])

    def test_worker_parks_only_a_waiting_task_and_resumes_it_when_the_slot_is_free(self):
        worker = self.bind()
        self.archive('000001')
        self.archive('000002')
        self.run_cli('task', '--id', 'first', '--order', '000001', '--state', 'open')
        self.assertIn('state waiting', self.run_cli('park', '--session', worker, '--id', 'first', ok=False))
        self.run_cli('task', '--id', 'first', '--state', 'waiting', '--dependency', 'supplier reply')
        self.assertIn('park it', self.run_cli('task', '--id', 'second', '--state', 'open', ok=False))
        parked = self.run_cli('park', '--session', worker, '--id', 'first')
        self.assertIsNone(parked['current_task'])
        self.assertEqual(parked['parked_tasks'][0]['dependencies'], ['supplier reply'])
        self.assertIn('resume-parked', self.run_cli('task', '--id', 'first', '--state', 'open', ok=False))
        self.run_cli('task', '--id', 'second', '--order', '000002', '--state', 'open')
        self.assertIn('close or park', self.run_cli('resume-parked', '--session', worker, '--id', 'first', ok=False))
        self.assertEqual([t['id'] for t in self.run_cli('task')['parked_tasks']], ['first'])
        self.run_cli('task', '--id', 'second', '--close')
        self.run_cli('stop', '--reason', 'Owner STOP')
        self.assertIn('owner hold', self.run_cli('resume-parked', '--session', worker, '--id', 'first', ok=False))
        record = json.loads((self.root / 'current-objectives.json').read_text())
        record['run'] = {'enabled': True, 'owner_hold': False, 'set_by': 'test', 'reason': 'fixture'}
        (self.root / 'current-objectives.json').write_text(json.dumps(record))
        resumed = self.run_cli('resume-parked', '--session', worker, '--id', 'first')
        self.assertEqual((resumed['current_task']['id'], resumed['current_task']['state'],
                          resumed['current_task']['order']), ('first', 'open', 'work-orders/000001/order.md'))
        self.assertEqual(resumed['parked_tasks'], [])
        other = self.bind(role='director')
        self.assertIn('only the enrolled Worker', self.run_cli('park', '--session', other, '--id', 'first', ok=False))

    def test_nonworker_cannot_pause_or_checkpoint(self):
        other = self.bind(role='director')
        before = self.run_cli('status')
        self.assertIn('only the enrolled Worker',
                      self.run_cli('pause', '--session', other, '--reason', 'wait', ok=False))
        self.assertIn('only the enrolled Worker', self.run_cli('checkpoint', '--session', other,
                      '--id', 'sample-task', '--next-step', 'refresh', ok=False))
        self.assertEqual(self.run_cli('status'), before)

    def test_role_cannot_release_an_owner_hold(self):
        session_id = self.bind()
        self.run_cli('stop', '--reason', 'Owner paused fixture')
        held = (self.root / 'current-objectives.json').read_bytes()
        self.assertIn('owner hold',
                      self.run_cli('run', '--reason', 'carry on', '--session', session_id, ok=False))
        self.assertEqual((self.root / 'current-objectives.json').read_bytes(), held)
        self.assertTrue(self.run_cli('status')['run']['owner_hold'])

    def test_description_of_owner_input_cannot_release_the_hold(self):
        self.bind()
        self.run_cli('stop', '--reason', 'Owner paused fixture')
        prior = self.run_cli('status')
        refused = self.run_cli('run', '--reason', 'Owner asked to continue',
                               '--owner-input', 'desktop chat: finish Prompt 1', ok=False)
        self.assertIn('verified owner continuation', refused)
        self.assertEqual(self.run_cli('status'), prior)

    def test_owner_release_needs_a_hold_and_an_owner_receipt(self):
        import objectives
        receipt = {'channel': 'hermes-desktop:worker-chat', 'admission_id': 'a' * 32, 'message_id': 7}
        with self.assertRaisesRegex(ValueError, 'no owner hold'):
            objectives.owner_release(self.root, receipt)
        stopped = objectives.stop(self.root, 'Owner STOP', receipt=receipt)
        self.assertEqual((stopped['run']['owner_hold'], stopped['run']['set_by'], stopped['run']['owner_input']),
                         (True, 'owner:hermes-desktop:worker-chat', receipt))
        for forged in ({'channel': 'crosstalk'}, {'channel': 'email'}, None):
            with self.assertRaisesRegex(ValueError, 'verified owner route'):
                objectives.owner_release(self.root, forged)
        released = objectives.owner_release(self.root, receipt)
        self.assertEqual(released['revision'], stopped['revision'] + 1)
        self.assertEqual((released['run']['enabled'], released['run']['owner_hold'], released['run']['set_by']),
                         (True, False, 'owner:hermes-desktop:worker-chat'))
        self.assertEqual(released['run']['owner_input'], receipt)

    def test_no_cli_path_releases_an_owner_hold(self):
        session_id = self.bind()
        self.run_cli('stop', '--reason', 'Owner paused fixture')
        held = self.run_cli('status')
        for args in (('owner-release',), ('release',), ('start',),
                     ('run', '--reason', 'go', '--owner-input', 'hermes-desktop:worker-chat'),
                     ('run', '--reason', 'go', '--session', session_id)):
            self.run_cli(*args, ok=False)
        self.assertEqual(self.run_cli('status'), held)

    def test_task_transition_records_then_closes_with_evidence(self):
        self.archive('000001')
        out = self.run_cli('task', '--id', 'task-000001', '--order', 'work-orders/000001/order.md',
                           '--state', 'open', '--evidence', 'output/report.md')
        self.assertEqual(out['current_task']['id'], 'task-000001')
        self.assertEqual(out['current_task']['evidence'], ['output/report.md'])
        self.assertEqual(self.run_cli('task')['current_task']['id'], 'task-000001')
        # A close whose named evidence is missing is refused and changes nothing.
        before = self.run_cli('status')
        refused = self.run_cli('task', '--id', 'task-000001', '--close', ok=False)
        self.assertIn('output/report.md', refused)
        self.assertIn('not closed', refused)
        self.assertEqual(self.run_cli('status'), before)
        (self.root / 'output').mkdir(exist_ok=True)
        (self.root / 'output' / 'report.md').write_text('synthetic report')
        refused = self.run_cli('task', '--id', 'task-000001', '--close', '--evidence', 'output/other.md', ok=False)
        self.assertIn('output/other.md', refused)
        self.assertNotIn('output/report.md', refused)
        closed = self.run_cli('task', '--id', 'task-000001', '--close')
        self.assertIsNone(closed['current_task'])
        self.assertEqual(closed['closed_tasks'], 1)
        recorded = self.run_cli('status')['closed_tasks'][0]
        recorded.pop('package', None)  # the admission binding, checked in its own test
        self.assertEqual(recorded, {
            'id': 'task-000001', 'order': 'work-orders/000001/order.md', 'state': 'closed',
            'evidence': ['output/report.md'], 'dependencies': [],
        })
        self.assertEqual(self.run_cli('task', '--id', 'task-000001', '--close'), closed)
        self.assertEqual(self.run_cli('task')['closed_tasks'], 1)

    def test_opening_a_task_names_the_installed_operator_files_and_nothing_else(self):
        out = self.run_cli('task', '--id', 'a', '--state', 'open')
        self.assertNotIn('task_boundary', out)  # no Operator files installed: output unchanged
        (self.root / 'operator').mkdir()
        for name in ('OPERATOR.md', 'SKILLS.md'):
            (self.root / 'operator' / name).write_text('x', encoding='utf-8')
        out = self.run_cli('task', '--id', 'a', '--state', 'waiting')
        self.assertEqual(out['task_boundary']['read_now'], ['operator/OPERATOR.md', 'operator/SKILLS.md'])
        self.assertNotIn('task_boundary', self.run_cli('status'))
        self.assertNotIn('task_boundary', json.loads((self.root / 'current-objectives.json').read_text()))
        closed = self.run_cli('task', '--id', 'a', '--close', '--no-order')
        self.assertNotIn('task_boundary', closed)

    def test_close_records_the_order_in_one_spelling_or_says_there_was_none(self):
        self.run_cli('task', '--id', 'a', '--state', 'open')
        self.assertIn('--no-order', self.run_cli('task', '--id', 'a', '--close', ok=False))
        self.assertIsNotNone(self.run_cli('status')['current_task'])
        self.run_cli('task', '--id', 'a', '--close', '--order', str(self.root / 'work-orders' / '000007' / 'order.md'))
        self.assertEqual(self.run_cli('status')['closed_tasks'][-1]['order'], 'work-orders/000007/order.md')
        self.archive('000008')
        self.run_cli('task', '--id', 'b', '--state', 'open', '--order', 'work-orders\\000008\\order.md')
        self.assertEqual(self.run_cli('status')['current_task']['order'], 'work-orders/000008/order.md')
        self.run_cli('task', '--id', 'b', '--close')
        self.run_cli('task', '--id', 'c', '--state', 'open')
        self.run_cli('task', '--id', 'c', '--close', '--no-order')
        self.assertTrue(self.run_cli('status')['closed_tasks'][-1]['no_order'])

    def test_one_task_per_work_order_closed_or_still_held(self):
        worker = self.bind()
        for number in ('000001', '000002', '000003'):
            self.archive(number)
        self.run_cli('task', '--id', 'first', '--order', '000001', '--state', 'open')
        self.run_cli('task', '--id', 'first', '--close')
        # A closed order gets no new task, in any spelling, opened or closed straight away.
        for spelling in ('000001', 'work-orders\\000001\\order.md', str(self.root / 'work-orders/000001/order.md')):
            self.assertIn('already closed as task first',
                          self.run_cli('task', '--id', 'again', '--order', spelling, '--state', 'open', ok=False))
        self.run_cli('task', '--id', 'other', '--state', 'open')
        self.assertIn('already closed', self.run_cli('task', '--id', 'other', '--order', '000001',
                                                     '--state', 'open', ok=False))
        self.assertIn('already closed', self.run_cli('task', '--id', 'other', '--close', '--order', '000001',
                                                     ok=False))
        self.run_cli('task', '--id', 'other', '--close', '--no-order')
        # An order held by a parked task gets no second task; the parked one is resumed instead.
        self.run_cli('task', '--id', 'second', '--order', '000002', '--state', 'waiting')
        self.run_cli('park', '--session', worker, '--id', 'second')
        self.assertIn('already has parked task second',
                      self.run_cli('task', '--id', 'copy', '--order', '000002', '--state', 'open', ok=False))
        status = self.run_cli('status')
        self.assertIsNone(status['current_task'])
        self.assertEqual([t['id'] for t in status['closed_tasks']], ['first', 'other'])
        # The task that holds an order still records its own transitions.
        self.run_cli('task', '--id', 'third', '--order', '000003', '--state', 'open')
        self.run_cli('task', '--id', 'third', '--order', '000003', '--state', 'waiting')
        self.assertEqual(self.run_cli('task', '--id', 'third', '--close', '--order', '000003')['closed_tasks'], 3)

    # --- ECH-6 H-04 consume boundary and TASK-STALE-01 ---------------------------------------------

    def test_admission_binds_the_archived_package_manifest(self):
        import hashlib
        self.archive('000001', attachments={'counts.txt': 'count=10\n'})
        manifest = self.root / 'originals/000001/package.json'
        out = self.run_cli('task', '--id', 'a', '--order', '000001', '--state', 'open')
        self.assertEqual(out['current_task']['package'], {
            'manifest': 'originals/000001/package.json',
            'manifest_sha256': hashlib.sha256(manifest.read_bytes()).hexdigest(), 'files': 2})
        # later transitions on the same order keep the admission evidence
        kept = self.run_cli('task', '--id', 'a', '--state', 'waiting', '--dependency', 'reply')
        self.assertEqual(kept['current_task']['package'], out['current_task']['package'])

    def test_admission_holds_a_changed_legacy_unarchived_or_no_work_package(self):
        orders = {n: self.archive(n, attachments={'counts.txt': 'count=10\n'})
                  for n in ('000001', '000002', '000003', '000004', '000005')}
        orders['000001'].write_text('# Work order 000001\n\nWork requested: Yes.\n\nCHANGED\n\nEND OF ORDER\n')
        (orders['000002'].parent / 'counts.txt').write_text('count=99\n')
        (orders['000003'].parent / 'counts.txt').unlink()
        (orders['000004'].parent / 'extra.txt').write_text('count=99\n')
        (self.root / 'originals/000005/package.json').unlink()
        self.archive('000006', yes=False)
        unarchived = self.root / 'work-orders/000007/order.md'
        unarchived.parent.mkdir(parents=True)
        unarchived.write_text('# Work order 000007\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        before = self.run_cli('status')
        for number, text in (('000001', 'held: work-order package differs from its archive manifest'),
                             ('000002', 'held: work-order package differs from its archive manifest'),
                             ('000003', 'held: work-order package differs from its archive manifest'),
                             ('000004', 'held: work-order package differs from its archive manifest'),
                             ('000005', 'unbound (no manifest, legacy): held until bound with inbox.py bind (operator step)'),
                             ('000006', 'held: order was archived as no work'),
                             ('000007', 'held: order is not archived in originals yet')):
            with self.subTest(number=number):
                self.assertIn(text, self.run_cli('task', '--id', f't{number}', '--order', number, '--state',
                                                 'open', ok=False))
        self.assertEqual(self.run_cli('status'), before, 'a held admission changes nothing')

    def test_a_stale_revision_cannot_close_or_resume_a_task(self):
        worker = self.bind()
        self.archive('000001')
        opened = self.run_cli('task', '--id', 'a', '--order', '000001', '--state', 'open')
        stale = opened['revision']
        advanced = self.run_cli('checkpoint', '--session', worker, '--id', 'a', '--next-step', 'count again')
        self.assertGreater(advanced['revision'], stale)
        refused = self.run_cli('task', '--id', 'a', '--close', '--expect-revision', str(stale), ok=False)
        self.assertIn(f'stale observation: the desk record is at revision {advanced["revision"]}, not {stale}',
                      refused)
        self.assertEqual(self.run_cli('status')['current_task']['id'], 'a')
        self.run_cli('task', '--id', 'a', '--state', 'waiting', '--dependency', 'reply')
        parked = self.run_cli('park', '--session', worker, '--id', 'a')
        self.assertIn('stale observation', self.run_cli('resume-parked', '--session', worker, '--id', 'a',
                                                        '--expect-revision', str(stale), ok=False))
        self.assertIsNone(self.run_cli('status')['current_task'])
        resumed = self.run_cli('resume-parked', '--session', worker, '--id', 'a',
                               '--expect-revision', str(parked['revision']))
        self.assertEqual(resumed['current_task']['id'], 'a')
        closed = self.run_cli('task', '--id', 'a', '--close', '--expect-revision', str(resumed['revision']))
        self.assertIsNone(closed['current_task'])

    def legacy_parked(self, task_id, number):
        """A task parked before ECH-6: a numbered order, no recorded package binding."""
        record = self.root / 'current-objectives.json'
        data = json.loads(record.read_text())
        data.setdefault('parked_tasks', []).append({'id': task_id, 'order': f'work-orders/{number}/order.md',
                                                    'state': 'waiting', 'evidence': [], 'dependencies': ['reply']})
        record.write_text(json.dumps(data))

    def resumer(self):
        worker = self.bind()
        return lambda task_id, **kw: self.run_cli('resume-parked', '--session', worker, '--id', task_id, **kw)

    def test_resuming_a_legacy_parked_task_without_an_archive_is_held(self):
        resume = self.resumer()
        self.legacy_parked('none', '000001')
        self.assertIn('held: order is not archived in originals yet', resume('none', ok=False))
        self.assertIsNone(self.run_cli('status')['current_task'])

    def test_resuming_a_legacy_parked_task_without_a_manifest_is_unbound_until_bound(self):
        import hashlib
        resume = self.resumer()
        self.archive('000002')
        manifest = self.root / 'originals/000002/package.json'
        manifest.unlink()
        self.legacy_parked('legacy', '000002')
        self.assertIn('unbound (no manifest, legacy): held until bound with inbox.py bind (operator step)',
                      resume('legacy', ok=False))
        self.assertIsNone(self.run_cli('status')['current_task'])
        bound = subprocess.run([sys.executable, '-B', str(SCRIPT.parent / 'inbox.py'), '--root', str(self.root),
                                'bind', '000002'], capture_output=True, text=True)
        self.assertEqual(bound.returncode, 0, bound.stderr)
        resumed = resume('legacy')['current_task']
        self.assertEqual((resumed['id'], resumed['state']), ('legacy', 'open'))
        self.assertEqual(resumed['package']['manifest_sha256'], hashlib.sha256(manifest.read_bytes()).hexdigest())

    def test_resuming_a_legacy_parked_task_with_a_valid_archive_records_its_binding(self):
        import hashlib
        resume = self.resumer()
        self.archive('000003')
        self.legacy_parked('valid', '000003')
        resumed = resume('valid')['current_task']
        self.assertEqual(resumed['package'], {
            'manifest': 'originals/000003/package.json', 'files': 1,
            'manifest_sha256': hashlib.sha256((self.root / 'originals/000003/package.json').read_bytes()).hexdigest()})
        self.assertEqual(self.run_cli('status')['current_task']['package'], resumed['package'])

    def assert_refused_unchanged(self, needle, *args):
        before = (self.root / 'current-objectives.json').read_bytes()
        self.assertIn(needle, self.run_cli(*args, ok=False))
        self.assertEqual((self.root / 'current-objectives.json').read_bytes(), before)

    def owner_restart(self):
        import objectives
        objectives.owner_release(self.root, {'channel': 'hermes-desktop:worker-chat',
                                             'admission_id': 'a' * 32, 'message_id': 7})

    def test_owner_stop_refuses_a_new_admission_and_restart_reopens_it(self):
        """CTRL-01/02: zero new admissions under an owner STOP (ECH-7)."""
        self.archive('000001')
        self.run_cli('stop', '--reason', 'Owner STOP')
        revision = self.run_cli('status')['revision']
        new = ('task', '--id', 'a', '--state', 'open', '--order', 'work-orders/000001/order.md')
        self.assert_refused_unchanged('owner STOP', *new)
        self.assert_refused_unchanged('owner STOP', *new, '--expect-revision', str(revision))
        self.assert_refused_unchanged('owner STOP', 'task', '--id', 'a', '--state', 'open')
        # a stale observation is refused (as stale or as hold) and changes nothing either way
        self.assert_refused_unchanged('revision', *new, '--expect-revision', str(revision - 1))
        self.assertIsNone(self.run_cli('status')['current_task'])
        self.assertEqual(self.run_cli('status')['revision'], revision)
        self.owner_restart()
        admitted = self.run_cli(*new)['current_task']
        self.assertEqual((admitted['id'], admitted['order']), ('a', 'work-orders/000001/order.md'))

    def test_owner_stop_lets_the_admitted_task_finish_on_its_order_only(self):
        self.archive('000001')
        self.archive('000002')
        order = 'work-orders/000001/order.md'
        self.run_cli('task', '--id', 'a', '--state', 'open', '--order', order)
        self.run_cli('stop', '--reason', 'Owner STOP')
        self.assert_refused_unchanged('owner STOP', 'task', '--id', 'a', '--state', 'open',
                                      '--order', 'work-orders/000002/order.md')
        checkpoint = self.run_cli('task', '--id', 'a', '--state', 'waiting', '--order', order,
                                  '--evidence', 'output/report.md')['current_task']
        self.assertEqual((checkpoint['state'], checkpoint['order']), ('waiting', order))
        self.assertIn('package', checkpoint)
        self.run_cli('task', '--id', 'a', '--state', 'open')
        (self.root / 'output').mkdir(exist_ok=True)
        (self.root / 'output' / 'report.md').write_text('synthetic report')
        closed = self.run_cli('task', '--id', 'a', '--close')
        self.assertIsNone(closed['current_task'])
        self.assertTrue(self.run_cli('status')['run']['owner_hold'])
        self.assert_refused_unchanged('owner STOP', 'task', '--id', 'b', '--state', 'open',
                                      '--order', 'work-orders/000002/order.md')
        self.owner_restart()
        self.run_cli('task', '--id', 'b', '--state', 'open', '--order', 'work-orders/000002/order.md')

    def test_owner_stop_allows_park_and_refuses_resume_parked(self):
        self.archive('000001')
        worker = self.bind()
        self.run_cli('task', '--id', 'a', '--state', 'waiting', '--order', 'work-orders/000001/order.md')
        self.run_cli('stop', '--reason', 'Owner STOP')
        self.run_cli('park', '--session', worker, '--id', 'a')
        self.assert_refused_unchanged('owner hold', 'resume-parked', '--session', worker, '--id', 'a')
        self.owner_restart()
        self.assertEqual(self.run_cli('resume-parked', '--session', worker, '--id', 'a')['current_task']['state'], 'open')

    def test_resuming_a_parked_task_rechecks_its_package(self):
        worker = self.bind()
        order = self.archive('000001', attachments={'counts.txt': 'count=10\n'})
        self.run_cli('task', '--id', 'a', '--order', '000001', '--state', 'waiting', '--dependency', 'reply')
        self.run_cli('park', '--session', worker, '--id', 'a')
        (order.parent / 'counts.txt').write_text('count=99\n')  # a full-access change while parked
        self.assertIn('held: work-order package differs from its archive manifest',
                      self.run_cli('resume-parked', '--session', worker, '--id', 'a', ok=False))
        self.assertIsNone(self.run_cli('status')['current_task'])
        (order.parent / 'counts.txt').write_text('count=10\n')
        self.assertEqual(self.run_cli('resume-parked', '--session', worker, '--id', 'a')['current_task']['id'], 'a')

    def test_admission_and_resume_refuse_a_missing_invalid_or_mismatched_source_json(self):
        worker = self.bind()
        cases = {'missing': None, 'invalid JSON': '{not json',
                 'wrong number': '{"number": "000009", "source": "desk-drop", "source_id": "x"}'}
        expected = {'missing': 'held: archived item source.json is missing, linked or redirected'}
        for number, (label, text) in zip(('000001', '000002', '000003'), cases.items()):
            self.archive(number)
            source = self.root / 'originals' / number / 'source.json'
            source.unlink() if text is None else source.write_text(text)
            with self.subTest(case=label):
                self.assertIn(expected.get(label, 'held: archived item source.json is unreadable or does not '
                                                  'name this item'),
                              self.run_cli('task', '--id', f't{number}', '--order', number, '--state', 'open',
                                           ok=False))
        self.assertIsNone(self.run_cli('status')['current_task'])
        # a parked task whose archived source.json goes bad is not resumed either
        self.archive('000004')
        self.run_cli('task', '--id', 'p', '--order', '000004', '--state', 'waiting', '--dependency', 'reply')
        self.run_cli('park', '--session', worker, '--id', 'p')
        (self.root / 'originals/000004/source.json').write_text('{not json')
        self.assertIn('held: archived item source.json is unreadable or does not name this item',
                      self.run_cli('resume-parked', '--session', worker, '--id', 'p', ok=False))
        self.assertIsNone(self.run_cli('status')['current_task'])

    def test_stop_survives_a_reader_briefly_holding_the_record(self):
        import threading
        import time
        sys.path.insert(0, str(SCRIPT.parent))
        import objectives
        reader = open(self.root / 'current-objectives.json', 'rb')  # Windows refuses a replace while open
        threading.Thread(target=lambda: (time.sleep(0.4), reader.close()), daemon=True).start()
        objectives.stop(self.root, 'Owner STOP')
        self.assertTrue(self.run_cli('status')['run']['owner_hold'])

    def test_close_does_not_create_a_record_for_an_unadmitted_task(self):
        self.assertIn('no matching open task',
                      self.run_cli('task', '--id', 'unadmitted', '--state', 'open', '--close', ok=False))
        self.assertEqual(self.run_cli('status')['closed_tasks'], [])

    def test_task_rejects_desk_relative_escapes_and_closed_as_current(self):
        for path in ('output/../outside.md', 'C:drive-relative.md', 'output/./report.md'):
            self.assertIn('relative', self.run_cli('task', '--id', 'a', '--state', 'open',
                                                   '--evidence', path, ok=False))
        self.assertIn('--close', self.run_cli('task', '--id', 'a', '--state', 'closed', ok=False))
        self.assertIsNone(self.run_cli('status')['current_task'])

    def test_task_refuses_bad_state_absolute_evidence_and_a_second_id(self):
        self.assertIn('invalid choice', self.run_cli('task', '--id', 'a', '--state', 'nope', ok=False))
        self.assertIn('relative', self.run_cli('task', '--id', 'a', '--state', 'open',
                                               '--evidence', 'C:/tmp/x', ok=False))
        self.run_cli('task', '--id', 'a', '--state', 'open')
        self.assertIn('still open', self.run_cli('task', '--id', 'b', '--state', 'open', ok=False))

    def test_init_does_not_reset_an_existing_record(self):
        self.run_cli('stop', '--reason', 'Keep hold')
        self.run_cli('init', '--objective', 'Other', '--mode', 'finite', ok=False)
        self.assertTrue(self.run_cli('status')['run']['owner_hold'])

    def test_hash_accepts_output_and_refuses_outside_input(self):
        output = self.root / 'output'
        output.mkdir()
        (output / 'report.md').write_bytes(b'abc')
        out = self.run_cli('hash', 'output/report.md')
        self.assertEqual(out['sha256'], 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
        self.assertIn('scope', self.run_cli('hash', 'inbox/000001/ticket.md', ok=False))
        self.assertIn('scope', self.run_cli('hash', 'output/../current-objectives.json', ok=False))


if __name__ == '__main__':
    unittest.main()
