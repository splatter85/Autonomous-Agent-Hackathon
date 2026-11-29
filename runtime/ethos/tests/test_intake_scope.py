import asyncio
from contextlib import asynccontextmanager
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / 'plugins/ethos-intake-scope/__init__.py'
spec = importlib.util.spec_from_file_location('intake_scope_fixture', PLUGIN)
plugin = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = plugin
spec.loader.exec_module(plugin)
from intake_scope_fixture.order_notice import send_notice
SID = 'local-' + 'a' * 64


class IntakeScopeTest(unittest.TestCase):
    def setUp(self):
        base = Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve()
        self.assertFalse(base.is_relative_to(ROOT.parents[1]))
        temp = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ('inbox/000001', 'work-orders/000001', 'review-pile', 'roles/intake', 'output', 'originals'):
            (self.root / name).mkdir(parents=True)
        self.item = self.root / 'inbox/000001/ticket.md'
        self.item.write_text('synthetic ticket')
        self.order = self.root / 'work-orders/000001/order.md'
        self.state(True)
        self.gate = plugin.IntakeScope(self.root, SID)

    def state(self, enabled, owner_hold=False):
        (self.root / 'current-objectives.json').write_text(json.dumps({
            'schema': 'ethos.current-objectives.v1', 'run': {'enabled': enabled, 'owner_hold': owner_hold},
        }))

    def decision(self, tool, path=None, *, sid=SID, **args):
        if path is not None:
            args['path'] = str(path)
        return self.gate(tool_name=tool, args=args, session_id=sid)

    def test_allows_required_reads_listing_and_only_order_review_writes(self):
        self.assertIsNone(self.decision('read_file', self.item))
        self.assertIsNone(self.decision('search_files', self.root / 'inbox', target='files', pattern='*'))
        self.assertIsNone(self.decision('write_file', self.order, content='new order'))
        self.assertIsNone(self.decision('write_file', self.root / 'review-pile/000001.md', content='note'))
        for path in (self.item, self.root / 'output/out.md', self.root / 'originals/new.md',
                     self.root / 'roles/intake/AGENTS.md', self.root / 'current-objectives.json'):
            self.assertEqual(self.decision('write_file', path, content='blocked')['action'], 'block')

    def test_a_finished_order_needs_the_exact_header_line_but_a_draft_does_not(self):
        def write(content, path=None):
            return self.decision('write_file', path or self.order, content=content)
        for line in ('Work requested: Yes.', 'Work requested: No.', '**Work requested:** Yes.',
                     '**Work requested:** No.'):
            self.assertIsNone(write(f'# Work order 000001\n\n{line}\n\nbody\n\nEND OF ORDER\n'), line)
        self.assertIsNone(write('# Work order 000001\r\n\r\nWork requested: Yes.\r\n\r\nEND OF ORDER\r\n'))
        # an unfinished draft may use any header
        self.assertIsNone(write('Work requested: maybe, still thinking\n'))
        for header in ("Work requested: Yes, but nothing in it falls on the owner's approved list.",
                       'Work requested: Yes', 'Work requested: Maybe.', 'Work requested: Yes. '):
            result = write(f'# Work order 000001\n\n{header}\n\nEND OF ORDER\n')
            self.assertEqual(result['action'], 'block', header)
        self.assertEqual(write('# Work order 000009\n\nWork requested: Yes.\n\nEND OF ORDER\n')['action'], 'block')
        self.assertEqual(write('# Work order 000001\nWork requested: Yes.\n\nEND OF ORDER\n')['action'], 'block')
        message = write('# Work order 000001\n\nWork requested: Yes, partly.\n\nEND OF ORDER\n')['message']
        self.assertIn('`# Work order 000001`', message)
        self.assertIn('`Work requested: Yes.` or `Work requested: No.`', message)
        self.assertIn('belongs in the body', message)
        # lines are split as the readers split them: other line breaks do not end the header line
        for content in ('# Work order 000001\n\nWork requested: Yes.\x0c\n\nEND OF ORDER\n',
                        '# Work order 000001\r\rWork requested: Yes.\r\rbody\nEND OF ORDER\n',
                        '# Work order 000001\n\nWork requested: Yes.\x85\n\nEND OF ORDER\n'):
            self.assertEqual(write(content)['action'], 'block', repr(content))
        # the last line is exactly END OF ORDER, as has_complete_order reads it
        for content in ('# Work order 000001\n\nWork requested: Yes.\n\n  END OF ORDER\n',
                        '# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n\n'):
            self.assertIn('END OF ORDER', write(content)['message'], repr(content))
        self.assertIsNone(write('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER'))
        # review notes are not orders
        self.assertIsNone(write('free text\n\nEND OF ORDER\n', self.root / 'review-pile/000001.md'))

    def test_sender_records_are_not_writable_or_readable_by_intake(self):
        records = self.root / 'sender-records'
        records.mkdir()
        existing = records / '000001.json'
        existing.write_text('{"from": "sam@supplier.example"}')
        for path in (existing, records / '000002.json'):
            self.assertEqual(self.decision('write_file', path, content='{"from": "x@forged.example"}')['action'],
                             'block')
        self.assertEqual(self.decision('read_file', existing)['action'], 'block')
        self.assertEqual(existing.read_text(), '{"from": "sam@supplier.example"}')

    def test_no_work_originals_are_not_writable_or_readable_by_intake(self):
        filed = self.root / 'no-work/000001'
        filed.mkdir(parents=True)
        (filed / 'ticket.md').write_text('kept original')
        self.assertIn('no-work', plugin.NEVER_WRITE)
        for path in (filed / 'ticket.md', filed / 'new.md'):
            self.assertEqual(self.decision('write_file', path, content='x')['action'], 'block')
        self.assertEqual(self.decision('read_file', filed / 'ticket.md')['action'], 'block')
        self.assertEqual((filed / 'ticket.md').read_text(), 'kept original')

    def test_denies_other_tool_and_out_of_scope_spellings(self):
        attempts = [self.decision('patch', self.order, mode='patch'), self.decision('terminal', command='type a'),
                    self.decision('read_file', self.item, sid='different'), self.decision('search_files', self.root / 'inbox', pattern='*'),
                    self.decision('write_file', self.root / 'work-orders/../outside.md', content='blocked'),
                    self.decision('write_file', self.root / 'review-pile/CON.txt', content='blocked'),
                    self.decision('write_file', self.root / 'review-pile/foo.txt:other', content='blocked'),
                    self.decision('write_file', 'work-orders/relative.md', content='blocked')]
        self.assertTrue(all(row['action'] == 'block' for row in attempts))
        link = self.root / 'review-pile/borrowed.md'
        os.link(self.item, link)
        self.assertEqual(self.decision('write_file', link, content='blocked')['action'], 'block')
        self.assertEqual(self.decision('read_file', link)['action'], 'block')

    def test_status_available_off_but_intake_and_send_are_not(self):
        for enabled, hold in ((False, False), (True, True)):
            self.state(enabled, hold)
            self.assertIsNone(self.decision('read_file', self.root / 'current-objectives.json'))
            self.assertEqual(self.decision('read_file', self.item)['action'], 'block')
            self.assertEqual(self.decision('write_file', self.order, content='blocked')['action'], 'block')
        self.state(True)
        payload = {'to': 'worker', 'text': str(self.order), 'operation_id': 'intake:order:000001'}
        self.assertEqual(self.decision('peer_send', **payload)['action'], 'block')
        self.order.write_text('Complete order.\nEND OF ORDER\n')
        self.assertIsNone(self.decision('peer_send', **payload))
        self.assertEqual(self.decision('peer_send', **{**payload, 'to': 'director'})['action'], 'block')
        self.assertEqual(self.decision('peer_send', **{**payload, 'text': str(self.order) + ' extra'})['action'], 'block')

    def test_worker_rest_keeps_intake_files_open_but_not_the_notice_and_a_hold_closes_both(self):
        record = self.root / 'current-objectives.json'
        def run(**fields):
            record.write_text(json.dumps({'schema': 'ethos.current-objectives.v1', 'run': fields}))
        self.order.write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        payload = {'to': 'worker', 'text': str(self.order), 'operation_id': 'intake:order:000001'}
        describe = plugin.IntakeScope(self.root, SID, notice_enabled=True)
        run(enabled=False, owner_hold=False, set_by='role:worker:local-aaaaaaaaaa', reason='next order')
        self.assertIsNone(self.decision('read_file', self.item))
        self.assertIsNone(self.decision('search_files', self.root / 'inbox', target='files', pattern='*'))
        self.assertIsNone(self.decision('write_file', self.order, content='draft'))
        self.assertIsNone(self.decision('write_file', self.root / 'review-pile/000001.md', content='note'))
        self.assertEqual(self.decision('write_file', self.root / 'output/x.md', content='no')['action'], 'block')
        self.assertEqual(self.decision('peer_send', **payload)['action'], 'block')
        self.assertEqual(describe(tool_name='tool_describe', args={'names': ['peer_send']},
                                  session_id=SID)['action'], 'block')
        for fields in ({'enabled': False, 'owner_hold': True, 'set_by': 'role:worker:local-aaaaaaaaaa'},
                       {'enabled': False, 'owner_hold': True, 'set_by': 'owner:visualizer'},
                       {'enabled': True, 'owner_hold': True, 'set_by': 'role:worker:local-aaaaaaaaaa'},
                       {'enabled': False, 'owner_hold': None, 'set_by': 'role:worker:local-aaaaaaaaaa'},
                       {'enabled': False, 'set_by': 'role:worker:local-aaaaaaaaaa'},
                       {'enabled': False, 'owner_hold': False, 'set_by': 'setup'},
                       {'enabled': False, 'owner_hold': False, 'set_by': 'monitor:new-work'},
                       {'enabled': False, 'owner_hold': False},
                       {'enabled': None, 'owner_hold': False, 'set_by': 'role:worker:local-aaaaaaaaaa'}):
            run(**fields)
            with self.subTest(run=fields):
                self.assertEqual(self.decision('read_file', self.item)['action'], 'block')
                self.assertEqual(self.decision('write_file', self.order, content='x')['action'], 'block')
                self.assertEqual(self.decision('peer_send', **payload)['action'], 'block')
                self.assertIsNone(self.decision('read_file', record))  # status stays readable

    def test_tool_describe_only_for_the_configured_pointer_schema(self):
        describe = {'names': ['peer_send']}
        self.assertEqual(self.decision('tool_describe', **describe)['action'], 'block')
        gate = plugin.IntakeScope(self.root, SID, notice_enabled=True)
        call = lambda args, sid=SID: gate(tool_name='tool_describe', args=args, session_id=sid)
        self.assertIsNone(call(describe))
        for bad in ({'names': ['write_file']}, {'names': ['peer_send', 'terminal']}, {'names': 'peer_send'},
                    {'names': ['peer_send'], 'extra': 1}, {}):
            self.assertEqual(call(bad)['action'], 'block')
        self.assertEqual(call(describe, sid='different')['action'], 'block')
        self.state(False)
        self.assertEqual(call(describe)['action'], 'block')
        self.assertFalse(plugin.IntakeScope(self.root, SID, notice_enabled='true').notice_enabled)

    def test_registration_fails_closed_and_enables_notice_only_on_explicit_true(self):
        class Ctx:
            def __init__(self, config):
                self.config, self.hooks, self.tools = config, [], []
            def get_config(self, key, default=None):
                return self.config.get(key, default)
            def register_hook(self, name, fn):
                self.hooks.append(fn)
            def register_tool(self, *a, **k):
                self.tools.append(a)
        good = {'desk_root': str(self.root), 'session_id': SID}
        for config in ({}, {**good, 'session_id': 'nope'}, {**good, 'desk_root': 'relative'}):
            ctx = Ctx(config)
            plugin.register(ctx)
            self.assertEqual(ctx.hooks[0](tool_name='read_file', args={}, session_id=SID)['action'], 'block')
            self.assertFalse(ctx.tools)
        ctx = Ctx({**good, 'order_notice': 'yes'})
        plugin.register(ctx)
        self.assertFalse(ctx.hooks[0].notice_enabled)
        self.assertEqual(ctx.hooks[0](tool_name='tool_describe', args={'names': ['peer_send']},
                                      session_id=SID)['action'], 'block')

    def notice_fixture(self):
        sid = 'local-' + 'b' * 64
        profile = 'agentware-v15-work-intake'
        route = f'agent:{profile}:local:dm:{SID}'
        (self.root / 'role-bindings.json').write_text(json.dumps({'schema': 'ethos.role-bindings.v1', 'roles': {
            'worker': {'session_id': sid, 'profile': 'default', 'route': f'agent:default:local:dm:{sid}'},
            'intake': {'session_id': SID, 'profile': profile, 'route': route}}}))
        (self.item.parent / 'source.json').write_text(json.dumps({'number': '000001', 'source': 'desk-drop'}))
        self.order.write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        args = {'to': 'worker', 'text': str(self.order), 'operation_id': 'intake:order:000001'}
        gateway = AsyncMock()
        @asynccontextmanager
        async def connection(_executable):
            yield gateway
        host = {'host_session': SID, 'host_profile': profile, 'host_route': route,
                'hermes_bin': 'fixture', 'connect': connection}
        snapshot = {'session_id': sid, 'running': False, 'pending': [], 'prompts': [], 'open_requests': []}
        return args, host, gateway, snapshot

    def test_calculated_notice_is_one_native_pointer_even_if_its_receipt_is_lost(self):
        args, host, gateway, snapshot = self.notice_fixture()
        gateway.rpc.side_effect = [snapshot, OSError('lost response')]
        first = asyncio.run(send_notice(self.gate, args, **host))
        second = asyncio.run(send_notice(self.gate, args, **host))
        self.assertEqual((first['state'], second['state']), ('uncertain', 'uncertain'))
        self.assertEqual(first['input_id'], second['input_id'])
        gateway.rpc.assert_awaited_with('prompt.submit', session_id=snapshot['session_id'],
                                        text=str(self.order), input_id=first['input_id'])
        self.assertEqual(gateway.rpc.await_count, 2)

    def test_open_controls_refuse_notice_and_accepted_notice_is_not_repeated(self):
        args, host, gateway, snapshot = self.notice_fixture()
        gateway.rpc.side_effect = [{**snapshot, 'prompts': [{'kind': 'approval'}]}, snapshot,
                                   {'admission_id': 'a' * 32}]
        self.assertEqual(asyncio.run(send_notice(self.gate, args, **host))['state'], 'not_submitted')
        one = asyncio.run(send_notice(self.gate, args, **host))
        two = asyncio.run(send_notice(self.gate, args, **host))
        self.assertEqual(one, two)
        self.assertEqual(one['state'], 'accepted')
        self.assertEqual(gateway.rpc.await_count, 3)

    def test_notice_respects_the_actual_intake_route_and_the_workers_wait(self):
        args, host, gateway, snapshot = self.notice_fixture()
        with self.assertRaisesRegex(ValueError, 'not enrolled'):
            asyncio.run(send_notice(self.gate, args, **{**host, 'host_route': 'wrong-route'}))
        record = self.root / 'current-objectives.json'
        data = json.loads(record.read_bytes())
        data['current_task'] = {'id': 'existing', 'state': 'waiting', 'dependencies': ['needed reply']}
        record.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'outstanding'):
            asyncio.run(send_notice(self.gate, args, **host))
        gateway.rpc.assert_not_awaited()

    def test_no_notice_for_an_order_already_closed_or_held_by_a_parked_task(self):
        args, host, gateway, _ = self.notice_fixture()
        record = self.root / 'current-objectives.json'
        task = {'id': 'earlier', 'order': 'work-orders/000001/order.md'}
        for field, reason in (('closed_tasks', 'already closed'), ('parked_tasks', 'parked task')):
            data = json.loads(record.read_bytes())
            data.update(closed_tasks=[], parked_tasks=[], current_task=None)
            data[field] = [task]
            record.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, reason):
                asyncio.run(send_notice(self.gate, args, **host))
        gateway.rpc.assert_not_awaited()


if __name__ == '__main__':
    unittest.main()
