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

os.environ['ETHOS_ARCHIVE_SETTLE_SECONDS'] = '0'  # these suites archive right after writing; settle tests set their own
ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / 'plugins/ethos-intake-scope/__init__.py'
spec = importlib.util.spec_from_file_location('intake_scope_fixture', PLUGIN)
plugin = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = plugin
spec.loader.exec_module(plugin)
from intake_scope_fixture.order_notice import send_notice
import intake_scope_fixture.order_notice as notice_module  # noqa: E402
sys.path.insert(0, str(ROOT))
import inbox as inbox_module  # noqa: E402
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
        (self.item.parent / 'source.json').write_text(json.dumps({'number': '000001', 'source': 'desk-drop'}))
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
        payload = {'to': 'worker', 'text': str(self.order), 'operation_id': 'intake:order:000001'}
        describe = plugin.IntakeScope(self.root, SID, notice_enabled=True)
        run(enabled=False, owner_hold=False, set_by='role:worker:local-aaaaaaaaaa', reason='next order')
        self.assertIsNone(self.decision('read_file', self.item))
        self.assertIsNone(self.decision('search_files', self.root / 'inbox', target='files', pattern='*'))
        self.assertIsNone(self.decision('write_file', self.order, content='draft'))
        self.assertIsNone(self.decision('write_file', self.root / 'review-pile/000001.md', content='note'))
        # ECH-6: a complete order is closed to Intake writes, so the draft check comes first
        self.order.write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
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

    def notice_fixture(self, archive=True):
        sid = 'local-' + 'b' * 64
        profile = 'agentware-v15-work-intake'
        route = f'agent:{profile}:local:dm:{SID}'
        (self.root / 'role-bindings.json').write_text(json.dumps({'schema': 'ethos.role-bindings.v1', 'roles': {
            'worker': {'session_id': sid, 'profile': 'default', 'route': f'agent:default:local:dm:{sid}'},
            'intake': {'session_id': SID, 'profile': profile, 'route': route}}}))
        (self.item.parent / 'source.json').write_text(json.dumps({'number': '000001', 'source': 'desk-drop'}))
        self.order.write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        if archive:  # ECH-6: the pointer goes only to an archived, manifest-bound package
            (self.root / 'no-work').mkdir(exist_ok=True)
            inbox_module.complete_orders(self.root / 'inbox', self.root / 'work-orders', self.root / 'originals',
                                         self.root / 'no-work')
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


    # --- ECH-6 H-04: current-item guard and the archived package -----------------------------------

    def capture(self, number):
        item = self.root / 'inbox' / number
        item.mkdir(parents=True, exist_ok=True)
        (item / 'ticket.md').write_text('synthetic ticket')
        (item / 'source.json').write_text(json.dumps({'number': number, 'source': 'desk-drop'}))

    def test_intake_writes_only_the_current_eligible_items_order_and_notes(self):
        self.capture('000002')
        complete = '# Work order {}\n\nWork requested: Yes.\n\nEND OF ORDER\n'
        self.assertIsNone(self.decision('write_file', self.order, content='draft'))
        self.assertIsNone(self.decision('write_file', self.root / 'review-pile/000001/note.md', content='n'))
        for path, content in ((self.root / 'work-orders/000002/order.md', complete.format('000002')),
                              (self.root / 'work-orders/000002/counts.txt', 'count=10\n'),
                              (self.root / 'review-pile/000002/note.md', 'early note'),
                              (self.root / 'work-orders/000099/order.md', complete.format('000099'))):
            with self.subTest(path=path.relative_to(self.root).as_posix()):
                result = self.decision('write_file', path, content=content)
                self.assertEqual(result['action'], 'block')
                self.assertIn('current', result['message'])
        self.assertFalse((self.root / 'work-orders/000002').exists())
        # once 000001 is archived, 000002 is the current eligible item (PUB-01; the monitor's rule)
        self.order.write_text(complete.format('000001'))
        (self.root / 'no-work').mkdir(exist_ok=True)
        inbox_module.complete_orders(self.root / 'inbox', self.root / 'work-orders', self.root / 'originals',
                                     self.root / 'no-work')
        self.assertIsNone(self.decision('write_file', self.root / 'work-orders/000002/order.md', content='draft'))
        self.assertIsNone(self.decision('write_file', self.root / 'review-pile/000002/note.md', content='n'))

    def test_a_complete_order_folder_is_closed_to_intake(self):
        self.assertIsNone(self.decision('write_file', self.order, content='draft v1'))
        self.order.write_text('draft v1')
        self.assertIsNone(self.decision('write_file', self.order, content='draft v2'))
        self.order.write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        for path, content in ((self.order, '# Work order 000001\n\nWork requested: No.\n\nEND OF ORDER\n'),
                              (self.order, 'back to a draft'),
                              (self.root / 'work-orders/000001/counts.txt', 'count=99\n'),
                              (self.root / 'work-orders/000001/extra.txt', 'count=99\n')):
            with self.subTest(path=path.name, content=content[:20]):
                result = self.decision('write_file', path, content=content)
                self.assertEqual(result['action'], 'block')
                self.assertIn('complete', result['message'])
                self.assertIn('owner or operator', result['message'])
                self.assertNotIn('review-pile note', result['message'])

    def test_a_complete_order_older_than_its_item_stays_writable_for_that_item(self):
        self.order.write_text('# Work order 000001\n\nWork requested: Yes.\n\nEND OF ORDER\n')
        early = (self.item.parent / 'source.json').stat().st_mtime - 60
        os.utime(self.order, (early, early))  # the monitor wakes Intake to write this item's order again
        self.assertIsNone(self.decision('write_file', self.order, content='draft for the captured item'))

    def test_pub01_a_later_item_waits_until_the_completed_item_is_archived(self):
        self.capture('000002')
        self.order.write_text('# Work order 000001\n\nWorkrequested placeholder\n\nEND OF ORDER\n')
        later = self.root / 'work-orders/000002/order.md'
        result = self.decision('write_file', later, content='draft')
        self.assertEqual(result['action'], 'block')
        self.assertIn('000001 is complete and not yet archived', result['message'])
        (self.root / 'no-work').mkdir(exist_ok=True)
        inbox_module.complete_orders(self.root / 'inbox', self.root / 'work-orders', self.root / 'originals',
                                     self.root / 'no-work')
        self.assertTrue((self.root / 'originals/000001').is_dir())
        self.assertIsNone(self.decision('write_file', later, content='draft'))

    def test_an_item_the_monitor_parked_passes_the_guard_to_the_next_item(self):
        self.capture('000002')
        state = self.root / '.monitor/state.json'
        state.parent.mkdir()
        state.write_text(json.dumps({'receipts': {'intake:000001': {'attempts': 10, 'parked': {'at': 1}}}}))
        self.assertIsNone(self.decision('write_file', self.root / 'work-orders/000002/order.md', content='draft'))
        self.assertEqual(self.decision('write_file', self.order, content='draft')['action'], 'block')
        state.write_text('{truncated')  # unreadable monitor state: the plain first-waiting rule
        self.assertIsNone(self.decision('write_file', self.order, content='draft'))
        self.assertEqual(self.decision('write_file', self.root / 'work-orders/000002/order.md',
                                       content='draft')['action'], 'block')

    def test_the_notice_requires_an_archived_package_that_still_matches_its_manifest(self):
        args, host, gateway, _ = self.notice_fixture(archive=False)
        (self.root / 'no-work').mkdir(exist_ok=True)
        counts = self.root / 'work-orders/000001/counts.txt'
        counts.write_text('count=10\n')
        from unittest.mock import patch
        with patch.object(notice_module, 'ARCHIVE_WAIT_SECONDS', 0.2):
            with self.assertRaisesRegex(ValueError, 'not archived'):
                asyncio.run(send_notice(self.gate, args, **host))
        self.item.parent.rename(self.root / 'originals/000001')  # a pre-ECH-6 archive: no manifest
        with self.assertRaisesRegex(ValueError, 'unbound'):
            asyncio.run(send_notice(self.gate, args, **host))
        (self.root / 'originals/000001').rename(self.item.parent)
        inbox_module.complete_orders(self.root / 'inbox', self.root / 'work-orders', self.root / 'originals',
                                     self.root / 'no-work')
        self.assertTrue((self.root / 'originals/000001/package.json').is_file())
        counts.write_text('count=99\n')  # a full-access change after archive
        with self.assertRaisesRegex(ValueError, 'differs from its archive manifest'):
            asyncio.run(send_notice(self.gate, args, **host))
        gateway.rpc.assert_not_awaited()

    def test_the_notice_waits_briefly_for_the_spool_to_archive_the_item(self):
        import threading
        from unittest.mock import patch
        args, host, gateway, snapshot = self.notice_fixture(archive=False)
        gateway.rpc.side_effect = [snapshot, {'admission_id': 'a' * 32}]
        archive = threading.Timer(0.5, inbox_module.complete_orders, args=(
            self.root / 'inbox', self.root / 'work-orders', self.root / 'originals', self.root / 'no-work'))
        (self.root / 'no-work').mkdir(exist_ok=True)
        with patch.object(notice_module, 'ARCHIVE_WAIT_SECONDS', 5):
            archive.start()
            try:
                result = asyncio.run(send_notice(self.gate, args, **host))
            finally:
                archive.join()
        self.assertEqual(result['state'], 'accepted')

    def test_the_notice_is_refused_when_the_archive_does_not_come_in_time(self):
        from unittest.mock import patch
        import time as clock
        args, host, gateway, _ = self.notice_fixture(archive=False)
        start = clock.monotonic()
        with patch.object(notice_module, 'ARCHIVE_WAIT_SECONDS', 0.6):
            with self.assertRaisesRegex(ValueError, 'not archived'):
                asyncio.run(send_notice(self.gate, args, **host))
        self.assertGreaterEqual(clock.monotonic() - start, 0.5)
        gateway.rpc.assert_not_awaited()


if __name__ == '__main__':
    unittest.main()
