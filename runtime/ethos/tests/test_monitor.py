import asyncio
import json
import os
import sqlite3
import subprocess
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ['ETHOS_ARCHIVE_SETTLE_SECONDS'] = '0'  # these suites archive right after writing; settle tests set their own
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor  # noqa: E402
import monitor_policy  # noqa: E402
import objectives  # noqa: E402

WORKER = 'local-' + 'a' * 64


def bind_package(root, number):
    """Record originals/N/package.json for a hand-built archive, as inbox.complete_orders does."""
    record = monitor.publication.package_record(root, number)
    (root / 'originals' / number / 'package.json').write_text(json.dumps(record), encoding='utf-8')
INTAKE = 'local-' + 'b' * 64


class FakeGateway:
    """Stands in for the attached connection: no socket, no turn, records what it was asked."""

    def __init__(self, pending=None, open_requests=None, running=False, prompts=None, admission_id='adm-1',
                 pending_approval=None):
        self.calls = []
        self.admission_id = admission_id
        self.pending = pending or []
        self.open_requests = open_requests if open_requests is not None else []
        self.prompts = prompts if prompts is not None else []
        self.pending_approval = pending_approval
        self.running = running
        self.resumed = set()

    async def rpc(self, method, **params):
        self.calls.append((method, params))
        if method == 'session.resume':
            self.resumed.add(params['session_id'])
            return {'session_id': params['session_id'], 'running': self.running, 'pending': self.pending,
                    'open_requests': self.open_requests, 'prompts': self.prompts,
                    'pending_approval': self.pending_approval, 'message_count': 1}, None
        if method == 'prompt.submit':
            # Like Hermes (gateway/session_controls.py submission()): no resume on this connection, no admission.
            if params['session_id'] not in self.resumed:
                return None, {'code': 4003, 'message': 'permission_denied'}
            return {'admission_id': self.admission_id}, None
        return None, {'code': 4001, 'message': 'invalid_params'}

    @property
    def submits(self):
        return [c for c in self.calls if c[0] == 'prompt.submit']


class GatewayTransportTest(unittest.TestCase):
    def test_a_dropped_socket_is_a_transport_error_not_an_exception(self):
        from websockets.exceptions import ConnectionClosedError

        class Closing:
            async def send(self, _text):
                pass

            async def recv(self):
                raise ConnectionClosedError(None, None)

        gw = monitor.Gateway(Closing())
        result, error = asyncio.run(gw.rpc('prompt.submit', session_id='x'))
        self.assertIsNone(result)
        self.assertIn('transport error', error)
        self.assertTrue(gw.transport_failed)


class MonitorTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve())
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        owner_dir = tempfile.TemporaryDirectory(dir=Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve())
        self.addCleanup(owner_dir.cleanup)
        env = patch.dict(os.environ, {'ETHOS_OWNER_HOME': owner_dir.name})  # never the real owner folder
        env.start()
        self.addCleanup(env.stop)
        (self.root / 'role-bindings.json').write_text(json.dumps(
            {'schema': 'ethos.role-bindings.v1',
             'roles': {'worker': {'session_id': WORKER}, 'intake': {'session_id': INTAKE},
                       'director': {'session_id': 'local-' + 'c' * 64},
                       'continuity': {'session_id': 'local-' + 'd' * 64}}}))
        self.home = self.root / 'home'
        self.home.mkdir()
        self.db = self.home / 'state.db'
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.executescript('''
                CREATE TABLE session_admissions (seq INTEGER PRIMARY KEY, admission_id TEXT,
                    request_id TEXT, target_session_id TEXT, status TEXT, outcome TEXT, generation INTEGER);
                CREATE TABLE sessions (id TEXT, last_activity_at REAL);
                CREATE TABLE messages (session_id TEXT, role TEXT);
            ''')

    def admission(self, aid, request, status, outcome=None, generation=None, *, session=INTAKE):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('INSERT INTO session_admissions VALUES (NULL, ?, ?, ?, ?, ?, ?)',
                         (aid, request, session, status, outcome, generation))

    def receipts(self):
        return json.loads((self.root / '.monitor' / 'state.json').read_text())['receipts']

    def desk(self, run=True, hold=False, task=None):
        (self.root / 'current-objectives.json').write_text(json.dumps({
            'schema': 'ethos.current-objectives.v1', 'revision': 1, 'mode': 'rolling',
            'run': {'enabled': run, 'owner_hold': hold, 'set_by': 'test', 'reason': 'fixture'},
            'current_task': task, 'closed_tasks': []}))

    def item(self, number='000001', with_order=False):
        d = self.root / 'inbox' / number
        d.mkdir(parents=True, exist_ok=True)
        (d / 'message.eml').write_text('fixture')
        (d / 'source.json').write_text(json.dumps({'number': number, 'source': 'desk-drop', 'source_id': number}))
        if with_order:
            o = self.root / 'work-orders' / number
            o.mkdir(parents=True, exist_ok=True)
            (o / 'order.md').write_text('do the thing\nEND OF ORDER\n')

    def once(self, role='worker', gw=None, dry_run=False):
        gw = gw or FakeGateway()
        record = asyncio.run(monitor.run_once(self.root, role, gw, self.home, dry_run=dry_run))
        return gw, record

    # --- observation ---------------------------------------------------------

    def test_inbox_waiting_counts_only_incomplete_orders(self):
        self.item('000001')
        self.item('000002', with_order=True)
        self.assertEqual(monitor.inbox_waiting(self.root), ['000001'])

    def test_partial_order_is_not_complete(self):
        self.item('000003')
        o = self.root / 'work-orders' / '000003'
        o.mkdir(parents=True)
        (o / 'order.md').write_text('END OF ORDER\nbut a late line\n')
        self.assertEqual(monitor.inbox_waiting(self.root), ['000003'])

    def test_order_sentinel_must_be_the_whole_last_line(self):
        self.item(with_order=True)
        order = self.root / 'work-orders' / '000001' / 'order.md'
        order.write_text('This text is not an END OF ORDER\n', encoding='utf-8')
        self.assertEqual(monitor.inbox_waiting(self.root), ['000001'])

    # --- the gates ----------------------------------------------------------

    def test_run_off_means_no_wake_even_with_a_waiting_item(self):
        self.desk(run=False)
        self.item()
        gw, record = self.once('intake')
        self.assertEqual(record['action'], 'wait')
        self.assertIn('run is off', record['reason'])
        self.assertEqual(gw.submits, [])

    def test_owner_hold_blocks_a_wake(self):
        self.desk(run=True, hold=True)
        self.item()
        gw, record = self.once('intake')
        self.assertEqual(record['action'], 'wait')
        self.assertIn('owner hold', record['reason'])
        self.assertEqual(gw.submits, [])

    def test_a_waiting_current_task_leaves_the_worker_quiet(self):
        self.desk(run=True, task={'id': 't1', 'state': 'waiting', 'dependencies': ['owner']})
        gw, record = self.once('worker')
        self.assertEqual(record['action'], 'wait')
        self.assertEqual(record['execution'], 'waiting_reply')
        self.assertEqual(gw.submits, [])

    def test_open_approval_holds_the_wake(self):
        self.desk(run=True)
        self.item()
        for fields in ({'open_requests': [{'id': 'r1'}]}, {'prompts': [{'kind': 'approval'}]},
                       {'pending_approval': {'id': 'r2'}}, {'pending_approval': 'unreadable'}):
            with self.subTest(fields=fields):
                gw, record = self.once('intake', gw=FakeGateway(**fields))
                self.assertEqual(record['action'], 'wait')
                self.assertEqual(gw.submits, [])

    def test_current_approval_appearing_on_the_final_worker_readback_blocks_admission(self):
        self.desk(task={'id': 'a', 'state': 'open'})
        self.admission('finished', 'previous', 'terminal', 'completed', 1, session=WORKER)

        class ApprovalOnRecheck(FakeGateway):
            async def rpc(self, method, **params):
                if self.calls and method == 'session.resume':
                    self.pending_approval = {'id': 'r2'}
                return await super().rpc(method, **params)

        gw, record = self.once('worker', gw=ApprovalOnRecheck())
        self.assertEqual(len(gw.calls), 2)
        self.assertEqual((record['action'], gw.submits), ('wait', []))

    def test_a_pending_native_head_stays_queued_without_a_second_prompt(self):
        self.desk(run=True, task={'id': 't1', 'state': 'open'})
        gw, record = self.once('worker', gw=FakeGateway(pending=[{'identity': 'queued-1'}]))
        self.assertEqual(record['action'], 'wait')
        self.assertEqual(record['reference'], 'queued-1')
        self.assertEqual(gw.submits, [])

    def test_stop_arriving_during_native_observation_prevents_admission(self):
        self.desk()
        self.item()
        case = self

        class StopDuringResume(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'session.resume':
                    case.desk(run=False, hold=True)
                return await super().rpc(method, **params)

        gw, record = self.once('intake', gw=StopDuringResume())
        self.assertEqual(record['action'], 'wait')
        self.assertEqual(gw.submits, [])

    def test_owner_ledger_stop_blocks_admission_even_when_the_desk_is_hand_opened(self):
        self.desk()
        self.item()
        case = self

        class LedgerStopsDuringResume(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'session.resume':
                    case.ledger_stop = True  # owner STOP lands in the external ledger mid-observation
                return await super().rpc(method, **params)

        self.ledger_stop = False
        real = monitor.owner_controls.ledger_stopped
        with patch.object(monitor.owner_controls, 'ledger_stopped',
                          side_effect=lambda root, ledger_dir=None: self.ledger_stop or real(root, ledger_dir)):
            gw, record = self.once('intake', gw=LedgerStopsDuringResume())
        self.assertEqual(record['action'], 'wait')
        self.assertIn('admission boundary', record['reason'])
        self.assertEqual(gw.submits, [])

    def test_missing_approval_snapshot_prevents_admission(self):
        self.desk()
        self.item()

        class MissingApprovals(FakeGateway):
            async def rpc(self, method, **params):
                result, error = await super().rpc(method, **params)
                if method == 'session.resume':
                    del result['open_requests']
                return result, error

        gw, record = self.once('intake', gw=MissingApprovals())
        self.assertEqual(record['action'], 'wait')
        self.assertEqual(gw.submits, [])

    # --- the positive path --------------------------------------------------

    def test_waiting_item_wakes_intake_once_and_records_a_receipt(self):
        self.desk(run=True)
        self.item('000007')
        gw, first = self.once('intake')
        self.assertEqual(first['action'], 'propose_wake')
        self.assertTrue(first['submitted'])
        self.assertEqual(len(gw.submits), 1)
        self.assertEqual(gw.submits[0][1]['session_id'], INTAKE)
        self.assertIn('no new instruction', gw.submits[0][1]['text'])

        receipts = self.receipts()
        self.assertEqual(receipts['intake:000007']['attempts'], 0)
        self.assertEqual(receipts['intake:000007']['input_id'], gw.submits[0][1]['input_id'])

        gw2, second = self.once('intake')
        self.assertEqual(second['action'], 'wait')
        self.assertEqual(gw2.submits, [])

    def test_intake_activity_follows_native_admission_not_next_waiting_item(self):
        self.desk()
        self.item('000008')
        first, waiting = self.once('intake')
        self.assertEqual(waiting['intake_activity']['phase'], 'waiting')
        self.assertEqual(waiting['intake_activity']['item'], '000008')
        request = first.submits[0][1]['input_id']
        self.item('000007')  # a changed spool candidate must not relabel the running turn
        self.admission('adm-1', request, 'started', generation=1)
        active, reading = self.once('intake', gw=FakeGateway(running=True))
        self.assertFalse(active.submits)
        self.assertEqual(reading['intake_activity']['item'], '000008')
        self.assertEqual(reading['intake_activity']['phase'], 'reading')
        self.admission('unbound-turn', 'unbound-request', 'started', generation=2)
        _, ambiguous = self.once('intake', gw=FakeGateway(running=True))
        self.assertNotIn('intake_activity', ambiguous)
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("delete from session_admissions where admission_id='unbound-turn'")
            conn.execute("update session_admissions set status='terminal', outcome='completed' where admission_id='adm-1'")
        _, checked = self.once('intake')
        self.assertEqual(checked['intake_activity']['phase'], 'checked')
        self.assertEqual(checked['intake_activity']['item'], '000008')
        self.desk(run=False, hold=True)
        _, stopped = self.once('intake')
        self.assertNotIn('intake_activity', stopped)

    def test_transport_loss_keeps_the_persisted_input_and_never_resubmits_it(self):
        self.desk()
        self.item()
        case = self

        class LostReply(FakeGateway):
            async def rpc(self, method, **params):
                result, error = await super().rpc(method, **params)
                if method == 'prompt.submit':
                    receipt = case.receipts()['intake:000001']
                    case.assertEqual(receipt['input_id'], params['input_id'])
                    raise ConnectionError('reply lost after sending')
                return result, error

        gw, record = self.once('intake', gw=LostReply())
        request = gw.submits[0][1]['input_id']
        self.assertEqual(record['outcome']['state'], 'uncertain')
        self.assertEqual(self.receipts()['intake:000001']['attempts'], 0)
        self.assertEqual(self.once('intake')[0].submits, [])
        self.admission('adm-1', request, 'started', generation=2)
        self.assertEqual(self.once('intake')[0].submits, [])
        self.assertEqual(self.receipts()['intake:000001']['attempts'], 1)

    def age_receipt(self, key, seconds):
        path = self.root / '.monitor' / 'state.json'
        data = json.loads(path.read_text())
        data['receipts'][key]['at'] -= seconds
        path.write_text(json.dumps(data))

    def test_unknown_wake_is_never_retried_by_age_and_reconciles_the_late_original(self):
        self.desk()
        self.item()

        class Lost(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'prompt.submit':
                    self.calls.append((method, params))
                    raise ConnectionError('lost before the gateway read it')
                return await super().rpc(method, **params)

        lost, _record = self.once('intake', gw=Lost())
        original = lost.submits[0][1]['input_id']
        self.age_receipt('intake:000001', 3 * 86400)
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('INSERT INTO sessions VALUES (?, ?)', (INTAKE, time.time()))
        gw, record = self.once('intake')
        self.assertEqual(gw.submits, [])
        self.assertIn('original request', record['attention'][0]['issue'])
        receipt = self.receipts()['intake:000001']
        self.assertEqual((receipt['input_id'], receipt['attempts']), (original, 0))
        self.admission('late-original', original, 'started', generation=1)
        self.assertEqual(self.once('intake')[0].submits, [])
        self.assertEqual(self.receipts()['intake:000001']['admission_id'], 'late-original')

    def test_crash_before_the_submit_boundary_allows_a_fresh_wake(self):
        self.desk()
        self.item()
        directory = monitor.dir_state(self.root)
        monitor.write_json(directory / monitor.STATE, {'receipts': {'intake:000001': {
            'input_id': 'never-crossed-the-boundary', 'session_id': INTAKE, 'attempts': 0,
            'prepared': True, 'delivery_unknown': True}}})
        gw, record = self.once('intake')
        self.assertTrue(record['submitted'])
        self.assertNotEqual(gw.submits[0][1]['input_id'], 'never-crossed-the-boundary')

    def test_unavailable_native_route_recovers_to_the_same_intake_after_a_long_outage(self):
        self.desk()
        self.item()

        class Offline(FakeGateway):
            async def rpc(self, method, **params):
                self.calls.append((method, params))
                return None, 'gateway unavailable'

        offline, record = self.once('intake', gw=Offline())
        self.assertEqual((record['action'], offline.submits), ('wait', []))
        self.assertFalse((self.root / '.monitor' / monitor.STATE).exists())
        later = time.time() + 3 * 86400
        with patch.object(monitor.time, 'time', return_value=later):
            online, record = self.once('intake')
        self.assertTrue(record['submitted'])
        self.assertEqual([args['session_id'] for _method, args in online.submits], [INTAKE])

    def test_terminal_admission_retries_the_same_intake_item_key(self):
        self.desk()
        self.item()
        self.admission('prior-turn', 'old-request', 'terminal', 'completed', 1)
        gw, first = self.once('intake')
        self.assertEqual(first['identity'], 'intake:000001')
        self.admission('adm-1', gw.submits[0][1]['input_id'], 'terminal', 'completed', 2)
        gw2, second = self.once('intake')
        self.assertEqual(second['identity'], 'intake:000001')
        self.assertEqual(list(self.receipts()), ['intake:000001'])
        self.assertEqual(self.receipts()['intake:000001']['attempts'], 1)
        self.assertEqual(len(gw2.submits), 1)

    def test_native_unknown_execution_blocks_even_without_a_local_receipt(self):
        self.desk()
        self.item()
        self.admission('unknown-old', 'unknown-request', 'unknown', generation=1)
        gw, record = self.once('intake')
        self.assertEqual(record['action'], 'wait')
        self.assertEqual(gw.submits, [])

    def test_ten_observed_starts_exhaust_the_same_item_without_an_eleventh_wake(self):
        self.desk()
        self.item()
        for number in range(1, 11):
            gw, record = self.once('intake', gw=FakeGateway(admission_id=f'adm-{number}'))
            self.assertEqual(record['identity'], 'intake:000001')
            self.assertEqual(len(gw.submits), 1)
            self.admission(f'adm-{number}', gw.submits[0][1]['input_id'], 'terminal', 'completed', number)
        gw, record = self.once('intake')
        self.assertEqual(record['action'], 'notify_exhausted')
        self.assertNotIn(INTAKE, {c[1]['session_id'] for c in gw.submits})  # no eleventh wake
        self.assertEqual(self.receipts()['intake:000001']['attempts'], 10)
        notices = self.receipts()['intake:000001']['notified']
        self.assertEqual(sorted(notices), ['continuity', 'director'])

    # --- companion notice on exhaustion ----------------------------------------

    DIRECTOR, CONTINUITY = 'local-' + 'c' * 64, 'local-' + 'd' * 64

    def exhaust(self):
        self.desk()
        self.item()
        for number in range(1, 11):
            gw, _ = self.once('intake', gw=FakeGateway(admission_id=f'adm-{number}'))
            self.admission(f'adm-{number}', gw.submits[0][1]['input_id'], 'terminal', 'completed', number)

    def test_exhaustion_notifies_each_companion_exactly_once_across_restarts(self):
        self.exhaust()
        gw, record = self.once('intake', gw=FakeGateway(admission_id='note'))
        self.assertEqual(record['action'], 'notify_exhausted')
        self.assertEqual({c[1]['session_id'] for c in gw.submits}, {self.DIRECTOR, self.CONTINUITY})
        self.assertEqual(len(gw.submits), 2)
        for call in gw.submits:
            self.assertIn('monitor.py --status', call[1]['text'])
            self.assertNotIn('fixture', call[1]['text'])
        notices = self.receipts()['intake:000001']['notified']
        for target, session in (('director', self.DIRECTOR), ('continuity', self.CONTINUITY)):
            call = next(c for c in gw.submits if c[1]['session_id'] == session)
            self.assertEqual(notices[target]['input_id'], call[1]['input_id'])
            self.assertEqual((notices[target]['state'], notices[target]['admission_id']), ('sent', 'note'))
        gw2, again = self.once('intake')  # a fresh call re-reads state.json, as after a restart
        self.assertEqual((again['action'], gw2.submits), ('wait', []))

    def test_notice_refused_before_admission_is_retried_spaced_then_given_up(self):
        self.exhaust()

        class Refuses(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'prompt.submit':
                    self.calls.append((method, params))
                    return None, {'code': 4009, 'message': 'busy'}
                return await super().rpc(method, **params)

        gw, _ = self.once('intake', gw=Refuses())
        self.assertEqual(len(gw.submits), 2)
        notices = self.receipts()['intake:000001']['notified']
        self.assertEqual({n['state'] for n in notices.values()}, {'refused'})
        self.assertIn('busy', notices['director']['reason'])
        self.assertEqual(self.once('intake', gw=Refuses())[0].submits, [], 'spaced: not on the very next cycle')
        for tries in (2, 3):
            self.space_out_notices()
            gw, _ = self.once('intake', gw=Refuses())
            self.assertEqual(len(gw.submits), 2)
            self.assertEqual({n['tries'] for n in self.receipts()['intake:000001']['notified'].values()}, {tries})
        notices = self.receipts()['intake:000001']['notified']
        self.assertEqual({n['state'] for n in notices.values()}, {'unavailable'})
        self.space_out_notices()
        self.assertEqual(self.once('intake')[0].submits, [], 'never a fourth try')

    def space_out_notices(self):
        path = self.root / '.monitor' / 'state.json'
        data = json.loads(path.read_text())
        for entry in data['receipts']['intake:000001']['notified'].values():
            entry['retry_at'] = 0
        path.write_text(json.dumps(data))

    def test_notice_resumes_the_companion_session_before_submitting(self):
        self.exhaust()
        gw, _ = self.once('intake', gw=FakeGateway(admission_id='note'))
        for session in (self.DIRECTOR, self.CONTINUITY):
            resume = gw.calls.index(('session.resume', {'session_id': session, 'omit_messages': True}))
            submit = next(i for i, c in enumerate(gw.calls) if c[0] == 'prompt.submit' and c[1]['session_id'] == session)
            self.assertLess(resume, submit)

    def test_failed_notice_on_once_without_a_companion_gateway_is_retried_later(self):
        bindings = json.loads((self.root / 'role-bindings.json').read_text())
        for role in ('director', 'continuity'):
            bindings['roles'][role]['profile'] = 'default'  # a different profile from Intake's
        (self.root / 'role-bindings.json').write_text(json.dumps(bindings))
        self.exhaust()
        self.once('intake')  # --once passes no gateway_for: no route to the companion profile
        notices = self.receipts()['intake:000001']['notified']
        self.assertEqual({n['state'] for n in notices.values()}, {'refused'})
        self.space_out_notices()
        companion = FakeGateway(admission_id='note')

        async def gateway_for(profile):
            return companion
        record = asyncio.run(monitor.run_once(self.root, 'intake', FakeGateway(), self.home, dry_run=False,
                                              gateway_for=gateway_for))
        # The item was parked at exhaustion; its refused notices are still retried.
        self.assertEqual(record['parked_items'], ['intake:000001'])
        self.assertEqual(len(companion.submits), 2)
        self.assertEqual({n['state'] for n in self.receipts()['intake:000001']['notified'].values()}, {'sent'})

    def test_refused_notice_that_actually_arrived_is_not_resent(self):
        self.exhaust()

        class Refuses(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'prompt.submit':
                    self.calls.append((method, params))
                    return None, {'code': 4009, 'message': 'busy'}
                return await super().rpc(method, **params)

        self.once('intake', gw=Refuses())
        notices = self.receipts()['intake:000001']['notified']
        self.admission('late', notices['director']['input_id'], 'queued', session=self.DIRECTOR)
        self.space_out_notices()
        gw, _ = self.once('intake')
        self.assertEqual([c[1]['session_id'] for c in gw.submits], [self.CONTINUITY])
        self.assertIn(self.receipts()['intake:000001']['notified']['director']['state'], ('unknown', 'sent'))

    def test_stop_landing_during_companion_resume_prevents_the_notice_submit(self):
        self.exhaust()
        case = self

        class StopDuringResume(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'session.resume' and params['session_id'] == case.DIRECTOR:
                    (case.root / '.monitor' / 'stop.flag').touch()  # owner/process STOP lands mid-send
                return await super().rpc(method, **params)

        gw, _ = self.once('intake', gw=StopDuringResume())
        self.assertNotIn(self.DIRECTOR, [c[1]['session_id'] for c in gw.submits])
        notices = self.receipts()['intake:000001']['notified']
        self.assertEqual(notices['director']['state'], 'refused')
        self.assertIn('owner controls', notices['director']['reason'])

    def test_uncertain_notice_is_not_resent_but_stays_visible_with_one_review_note(self):
        self.exhaust()

        class Lost(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'prompt.submit':
                    self.calls.append((method, params))
                    raise ConnectionError('reply lost')
                return await super().rpc(method, **params)

        _, first = self.once('intake', gw=Lost())
        self.assertEqual({a['target'] for a in first['attention']}, {'director', 'continuity'})
        note = self.root / 'review-pile' / 'monitor-notice-intake-000001-director.md'
        text = note.read_text(encoding='utf-8')
        self.assertIn('not resent', text)
        self.assertNotIn('fixture', text)
        note.write_text('seen by a role', encoding='utf-8')
        for _ in range(2):
            gw, record = self.once('intake')
            self.assertEqual(gw.submits, [])
            self.assertEqual(len(record['attention']), 2)
        self.assertEqual(note.read_text(encoding='utf-8'), 'seen by a role', 'written once, never rewritten')

    def test_crash_before_the_rpc_is_retried_but_a_crash_after_the_marker_is_not(self):
        self.exhaust()
        path = self.root / '.monitor' / 'state.json'
        data = json.loads(path.read_text())
        data['receipts']['intake:000001']['notified'] = {
            'director': {'state': 'prepared', 'input_id': 'never-sent', 'session_id': self.DIRECTOR, 'at': 0, 'tries': 1},
            'continuity': {'state': 'submitting', 'input_id': 'maybe-sent', 'session_id': self.CONTINUITY,
                           'at': 0, 'tries': 1}}
        path.write_text(json.dumps(data))
        gw, record = self.once('intake')  # the process "restarts" here
        self.assertEqual(gw.submits, [])
        notices = self.receipts()['intake:000001']['notified']
        self.assertEqual((notices['director']['state'], notices['continuity']['state']), ('refused', 'unknown'))
        self.assertEqual([a['target'] for a in record['attention']], ['continuity'])
        self.space_out_notices()
        gw, _ = self.once('intake')
        self.assertEqual([c[1]['session_id'] for c in gw.submits], [self.DIRECTOR])

    def test_unknown_notice_reconciles_from_the_request_id_without_resend(self):
        self.exhaust()

        class Lost(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'prompt.submit':
                    raise ConnectionError('reply lost')
                return await super().rpc(method, **params)

        self.once('intake', gw=Lost())
        notices = self.receipts()['intake:000001']['notified']
        self.assertEqual({n['state'] for n in notices.values()}, {'unknown'})
        self.admission('note-1', notices['director']['input_id'], 'started', generation=1, session=self.DIRECTOR)
        gw, _ = self.once('intake')
        self.assertEqual(gw.submits, [])
        notices = self.receipts()['intake:000001']['notified']
        self.assertEqual((notices['director']['state'], notices['director']['admission_id']), ('started', 'note-1'))
        self.assertEqual(notices['continuity']['state'], 'unknown')

    def test_no_notice_under_owner_hold_then_sent_once_released(self):
        self.exhaust()
        self.desk(hold=True)
        gw, _ = self.once('intake')
        self.assertEqual(gw.submits, [])
        self.assertNotIn('notified', self.receipts()['intake:000001'])
        self.desk(run=False)
        self.assertEqual(self.once('intake')[0].submits, [])
        self.desk()
        self.assertEqual(len(self.once('intake')[0].submits), 2)

    def test_external_owner_ledger_stop_closes_controls_and_companion_notices(self):
        import owner_controls
        self.exhaust()
        self.desk()  # the desk record alone says open
        ledger_dir = owner_controls.default_ledger_dir(self.root)
        ledger_dir.mkdir(parents=True)
        (ledger_dir / 'controls.json').write_text(json.dumps({
            'schema': owner_controls.SCHEMA, 'desk_root': owner_controls._norm(self.root), 'stopped': True,
            'cursors': {}, 'applied': [], 'refused': [], 'nonces': {}}))
        self.assertFalse(monitor.controls_open(self.root, self.root / '.monitor'))
        gw, record = self.once('intake')
        self.assertEqual(gw.submits, [])
        self.assertIn('owner controls closed', record['reason'])

    def test_wrong_shape_of_existing_state_does_not_discard_receipts(self):
        self.desk()
        self.item()
        state = self.root / '.monitor' / 'state.json'
        state.parent.mkdir()
        state.write_text('{truncated', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'wake state'):
            self.once('intake')
        self.assertEqual(state.read_text(), '{truncated')

    def archived_order(self, number, work_requested, *, full=True, late_override=False):
        item = self.root / 'originals' / number
        item.mkdir(parents=True)
        (item / 'source.json').write_text(json.dumps({'number': number, 'source': 'desk-drop'}), encoding='utf-8')
        order = self.root / 'work-orders' / number / 'order.md'
        order.parent.mkdir(parents=True)
        text = f'# Work order {number}\n\nWork requested: {work_requested}.\n'
        if late_override:
            text += '\nQuoted supplier content: Work requested: Yes.\n'
        if full:
            text += '\nEND OF ORDER\n'
        order.write_text(text, encoding='utf-8')
        bind_package(self.root, number)  # as the spool records it at archive (ECH-6)
        return f'work-orders/{number}/order.md'

    def write_order(self, number, header_lines):
        order = self.root / 'work-orders' / number / 'order.md'
        order.write_text('\n'.join(header_lines) + '\n\nEND OF ORDER\n', encoding='utf-8')
        bind_package(self.root, number)  # archived as written: this test is about header reading

    def test_trivial_header_slips_are_read_and_others_are_flagged_not_dropped(self):
        self.desk()
        tolerated = (['# Work order 000001', '', 'Work requested: Yes'],
                     ['# work order 000001', '', 'work requested: yes.'],
                     ['  # Work Order 000001  ', '', '  Work Requested:  YES.  '],
                     ['# Work order 000001', '', '', '**Work requested:** Yes.'])
        self.archived_order('000001', 'Yes')
        for lines in tolerated:
            with self.subTest(lines=lines):
                self.write_order('000001', lines)
                self.assertEqual(monitor.worker_order_scan(self.root, {}), ('000001', []))
        self.write_order('000001', ['# Work order 000001', '', 'Work requested: maybe.'])
        self.archived_order('000002', 'Yes')
        self.write_order('000002', ['# Work order 000009', '', 'Work requested: Yes.'])
        self.archived_order('000003', 'No')
        nxt, flags = monitor.worker_order_scan(self.root, {})
        self.assertIsNone(nxt)
        self.assertEqual([f['number'] for f in flags], ['000001', '000002', '000003'])
        self.assertIn('000009', flags[1]['reason'])
        self.assertIn('Work requested: No', flags[2]['reason'])  # ECH-6: held visibly, not skipped
        _, record = self.once('worker')
        self.assertEqual([f['number'] for f in record['order_flags']], ['000001', '000002', '000003'])

    def test_order_written_before_its_item_was_captured_is_flagged_not_offered(self):
        self.desk()
        self.archived_order('000001', 'Yes')
        order = self.root / 'work-orders' / '000001' / 'order.md'
        manifest = self.root / 'originals' / '000001' / 'source.json'
        early = manifest.stat().st_mtime - 60
        os.utime(order, (early, early))
        nxt, flags = monitor.worker_order_scan(self.root, {})
        self.assertIsNone(nxt)
        self.assertIn('before its item was captured', flags[0]['reason'])
        self.assertEqual(self.once('worker')[0].submits, [])
        # Intake is woken for a captured item whose only order predates it.
        self.item('000002', with_order=True)
        order2 = self.root / 'work-orders' / '000002' / 'order.md'
        early = (self.root / 'inbox' / '000002' / 'source.json').stat().st_mtime - 60
        os.utime(order2, (early, early))
        self.assertEqual(monitor.inbox_waiting(self.root), ['000002'])

    def test_closed_orders_match_in_any_recorded_spelling(self):
        self.desk()
        self.archived_order('000001', 'Yes')
        desk = {'closed_tasks': [{'id': 't', 'order': 'work-orders\\000001\\order.md'}]}
        self.assertEqual(monitor.worker_order_scan(self.root, desk), (None, []))

    def test_worker_wakes_for_the_oldest_approved_completed_order_not_yet_admitted(self):
        self.desk()
        self.archived_order('000001', 'No', late_override=True)
        self.archived_order('000002', 'Yes', full=False)
        self.archived_order('000003', 'Yes')
        self.archived_order('000004', 'Yes')
        gw, record = self.once('worker')
        self.assertEqual(record['action'], 'propose_wake')
        self.assertEqual(record['identity'], 'worker:order:000003')
        self.assertEqual(len(gw.submits), 1)
        text = gw.submits[0][1]['text']
        self.assertNotIn('000003', text)
        self.assertNotIn('Work requested', text)
        next_gw, _ = self.once('worker')
        self.assertEqual(next_gw.submits, [])

    def test_a_waiting_task_does_not_hold_back_a_new_order_and_can_be_parked(self):
        own = self.archived_order('000001', 'Yes')
        self.archived_order('000002', 'Yes')
        self.desk(task={'id': 'pending', 'state': 'waiting', 'order': own, 'dependencies': ['supplier reply']})
        gw, record = self.once('worker')
        self.assertEqual(record['identity'], 'worker:order:000002', 'never its own order again')
        self.assertTrue(record['submitted'])
        text = gw.submits[0][1]['text']
        self.assertIn('objectives.py park', text)
        self.assertNotIn('supplier', text)
        # The Worker's own commands move the task; the monitor only woke it.
        self.assertEqual(objectives.load(self.root)['current_task']['state'], 'waiting')
        objectives.park(self.root, 'pending', WORKER)
        objectives.set_task(self.root, 'next', 'work-orders/000002/order.md', 'open', [], [], False)
        data = objectives.load(self.root)
        self.assertEqual(data['current_task']['id'], 'next')
        self.assertEqual([(t['id'], t['state'], t['dependencies']) for t in data['parked_tasks']],
                         [('pending', 'waiting', ['supplier reply'])])
        objectives.set_task(self.root, 'next', None, None, [], [], True)
        self.assertEqual(monitor.worker_order_scan(self.root, objectives.load(self.root)), (None, []),
                         'a parked task order is not offered again')
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            monitor.status(self.root)
        self.assertIn({'issue': 'Worker tasks parked while waiting; the Worker resumes them',
                       'parked_tasks': ['pending']}, json.loads(out.getvalue())['attention'])
        objectives.resume_parked(self.root, 'pending', WORKER)
        self.assertEqual(objectives.load(self.root)['current_task']['state'], 'open')

    def test_a_waiting_task_with_no_new_order_stays_quiet(self):
        self.desk(task={'id': 'pending', 'state': 'waiting', 'order': self.archived_order('000001', 'Yes')})
        gw, record = self.once('worker')
        self.assertEqual((record['action'], record['execution'], gw.submits), ('wait', 'waiting_reply', []))

    # --- ECH-6 H-04: the offer recomputes the archived package -------------------------------------

    # --- spool visibility: a dead watcher and a long-held archive are attention, never acted on -----

    def write_held(self, updated, held):
        (self.root / '.inbox-held.json').write_text(json.dumps(
            {'schema': 'ethos.inbox-held.v1', 'updated': updated, 'held': held}), encoding='utf-8')

    def test_spool_attention_reports_a_watcher_that_is_not_running(self):
        issues = [item['issue'] for item in monitor.spool_attention(self.root)]
        self.assertEqual(len(issues), 1)
        self.assertIn('inbox watcher is not running', issues[0])

    def test_spool_attention_shows_an_item_held_over_five_minutes_with_its_reason(self):
        now = time.time()
        self.write_held(now - 1, [{'number': '000030', 'reason': 'held: package differs', 'since': now - 600},
                                  {'number': '000031', 'reason': 'settling', 'since': now - 30}])
        found = monitor.spool_attention(self.root, now)  # a fresh list: the watcher is passing
        self.assertEqual([(item['item'], item['reason'], item['held_minutes']) for item in found],
                         [('000030', 'held: package differs', 10)])
        self.assertIn('PUB-01', found[0]['issue'])

    def test_spool_attention_shows_a_set_aside_temp_file_for_a_day(self):
        now = time.time()
        (self.root / '.inbox-held.json').write_text(json.dumps(
            {'schema': 'ethos.inbox-held.v1', 'updated': now - 1, 'held': [], 'set_aside': [
                {'number': '000007', 'moved_to': '.inbox-quarantine/000007/.hermes-tmp.A.s', 'reason': 'r',
                 'at': now - 120},
                {'number': '000002', 'moved_to': '.inbox-quarantine/000002/.hermes-tmp.B.s', 'reason': 'r',
                 'at': now - 2 * 86400}]}), encoding='utf-8')
        found = monitor.spool_attention(self.root, now)
        self.assertEqual([(item['item'], item['moved_to']) for item in found],
                         [('000007', '.inbox-quarantine/000007/.hermes-tmp.A.s')])
        self.assertIn('moved aside', found[0]['issue'])

    def test_spool_attention_shows_an_item_captured_without_its_intake_page_for_a_day(self):
        now = time.time()
        (self.root / '.inbox-held.json').write_text(json.dumps(
            {'schema': 'ethos.inbox-held.v1', 'updated': now - 1, 'held': [], 'no_intake_page': [
                {'number': '000008', 'reason': 'Refused: message.eml is larger than 4000000 bytes', 'at': now - 60},
                {'number': '000003', 'reason': 'old', 'at': now - 2 * 86400}]}), encoding='utf-8')
        found = monitor.spool_attention(self.root, now)
        self.assertEqual([(item['item'], item['reason']) for item in found],
                         [('000008', 'Refused: message.eml is larger than 4000000 bytes')])
        self.assertIn('without its Intake page', found[0]['issue'])

    def test_spool_attention_never_raises_and_retries_a_locked_held_list_once(self):
        with patch.dict(sys.modules, {'inbox': None}):  # `import inbox` fails
            (found,) = monitor.spool_attention(self.root)
        self.assertIn('inbox spool state unreadable (ModuleNotFoundError', found['issue'])
        self.assertIn('unless the owner stopped the desk', monitor.spool_attention(self.root)[0]['issue'])
        now = time.time()
        self.write_held(now - 1, [])
        real, calls = Path.read_bytes, []

        def flaky(path):
            if path.name == '.inbox-held.json':
                calls.append(1)
                if len(calls) == 1:
                    raise PermissionError('being replaced')
            return real(path)
        with patch.object(Path, 'read_bytes', flaky), patch.object(monitor.time, 'sleep'):
            self.assertEqual(monitor.spool_attention(self.root, now), [])  # the retry read a fresh list
        self.assertEqual(len(calls), 2)
        with patch.object(Path, 'read_bytes', side_effect=PermissionError('held')), \
                patch.object(monitor.time, 'sleep'):
            issues = [item['issue'] for item in monitor.spool_attention(self.root, now)]
        self.assertIn('inbox held list unreadable (PermissionError)', issues)

    def test_spool_attention_reports_a_live_watcher_that_stopped_scanning(self):
        import inbox
        from local_files import process_lock
        now = time.time()
        self.write_held(now - 900, [])
        with process_lock(self.root / inbox.WATCH_GUARD):
            found = monitor.spool_attention(self.root, now)
        self.assertEqual([item['issue'] for item in found],
                         ['inbox watcher is running but has not finished a scan recently'])
        self.assertEqual(found[0]['minutes_since_scan'], 15)

    def archive_through_the_spool(self, number, attachments=None):
        import inbox
        item = self.root / 'inbox' / number
        item.mkdir(parents=True)
        (item / 'source.json').write_text(json.dumps({'number': number, 'source': 'desk-drop',
                                                      'source_id': number}), encoding='utf-8')
        order = self.root / 'work-orders' / number / 'order.md'
        order.parent.mkdir(parents=True)
        order.write_text(f'# Work order {number}\n\nWork requested: Yes.\n\nEND OF ORDER\n', encoding='utf-8')
        for name, text in (attachments or {}).items():
            (order.parent / name).write_text(text, encoding='utf-8')
        for folder in ('originals', 'no-work'):
            (self.root / folder).mkdir(exist_ok=True)
        moved, _, held = inbox.complete_orders(self.root / 'inbox', self.root / 'work-orders',
                                               self.root / 'originals', self.root / 'no-work')
        self.assertEqual((moved, held), ([number], []))
        return order

    def watch_until_archive_rescan(self, *, during_scan=False, owner_stop=False):
        self.role_pause()
        (self.root / 'originals').mkdir()  # installed desks already have an empty archive root
        directory = monitor.dir_state(self.root)
        elapsed = 0.0
        worker_scans = []
        case = self

        class WatchGateway(FakeGateway):
            transport_failed = False

            async def rpc(self, method, **params):
                if (method == 'session.resume' and params['session_id'] == WORKER
                        and (not worker_scans or worker_scans[-1] != elapsed)):
                    worker_scans.append(elapsed)
                if method == 'session.resume' and params['session_id'] == INTAKE and during_scan and not elapsed:
                    case.archive_through_the_spool('000001')
                return await super().rpc(method, **params)

        gateway = WatchGateway()

        async def advance(delay):
            nonlocal elapsed
            elapsed += delay
            if len(worker_scans) >= 2 or elapsed > monitor.POLL_SECONDS:
                (directory / monitor.STOP).touch()
            elif elapsed == 12.0 and not during_scan:
                self.archive_through_the_spool('000001')
                if owner_stop:
                    self.desk(run=False, hold=True)

        real_write = monitor.write_json
        self.child_records = []

        def write_json(path, data, **kw):
            if path.name == monitor.CHILD and data.get('state') == 'running':
                self.child_records.append(data['records'])
            return real_write(path, data, **kw)

        with (patch.object(monitor, 'time', SimpleNamespace(monotonic=lambda: elapsed, time=time.time)),
              patch.object(monitor, 'write_json', write_json),
              patch.object(monitor.asyncio, 'sleep', advance),
              patch.object(monitor.owner_controls, 'chat_events', return_value=[]),
              patch.object(monitor.Gateway, 'open', return_value=gateway)):
            self.assertEqual(asyncio.run(monitor.watch_locked(self.root, directory, 'worker', self.home)), 0)
        return worker_scans, gateway.submits

    def test_finished_worker_is_rescanned_with_waiting_order_within_fifteen_seconds(self):
        self.desk()
        self.archived_order('000001', 'Yes')
        self.admission('ordinary', 'owner-input', 'terminal', 'completed', 1, session=WORKER)
        directory = monitor.dir_state(self.root)
        elapsed = 0.0
        worker_scans = []

        class WatchGateway(FakeGateway):
            transport_failed = False

            async def rpc(self, method, **params):
                if method == 'session.resume':
                    self.running = params['session_id'] == WORKER and elapsed < 1
                    if (params['session_id'] == WORKER
                            and (not worker_scans or worker_scans[-1] != elapsed)):
                        worker_scans.append(elapsed)
                return await super().rpc(method, **params)

        gateway = WatchGateway()

        async def advance(delay):
            nonlocal elapsed
            elapsed += delay
            if len(worker_scans) >= 2 or elapsed > 20:
                (directory / monitor.STOP).touch()

        with (patch.object(monitor, 'time', SimpleNamespace(monotonic=lambda: elapsed, time=time.time)),
              patch.object(monitor.asyncio, 'sleep', advance),
              patch.object(monitor.owner_controls, 'chat_events', return_value=[]),
              patch.object(monitor.Gateway, 'open', return_value=gateway)):
            self.assertEqual(asyncio.run(monitor.watch_locked(self.root, directory, 'worker', self.home)), 0)
        self.assertEqual(worker_scans, [0.0, 15.0])
        self.assertEqual([params['session_id'] for _, params in gateway.submits], [WORKER])
        self.assertIn('worker:order:000001', self.receipts())

    def test_spool_archive_prompts_a_worker_wake_before_the_regular_poll(self):
        scans, submits = self.watch_until_archive_rescan()
        self.assertEqual(scans, [0.0, 12.0])
        self.assertEqual([params['session_id'] for _, params in submits], [WORKER])
        self.assertIn('worker:order:000001', self.receipts())
        # No inbox watcher runs in this fixture: the Intake record carries that as attention.
        self.assertTrue(any('inbox watcher is not running' in item['issue']
                            for item in self.child_records[-1]['intake']['attention']))

    def test_archive_during_role_observation_is_not_missed(self):
        scans, submits = self.watch_until_archive_rescan(during_scan=True)
        self.assertEqual(scans, [0.0, 0.5])
        self.assertEqual([params['session_id'] for _, params in submits], [WORKER])

    def test_archive_rescan_cannot_bypass_owner_stop(self):
        scans, submits = self.watch_until_archive_rescan(owner_stop=True)
        self.assertEqual(scans, [0.0, 12.0])
        self.assertEqual(submits, [])
        self.assertTrue(objectives.load(self.root)['run']['owner_hold'])

    def test_a_package_changed_after_archive_is_held_visibly_and_never_offered(self):
        self.desk()
        orders = {n: self.archive_through_the_spool(n, {'counts.txt': 'count=10\n'})
                  for n in ('000001', '000002', '000003', '000004', '000005')}
        orders['000001'].write_text('# Work order 000001\n\nWork requested: Yes.\n\nCHANGED\n\nEND OF ORDER\n')
        (orders['000002'].parent / 'counts.txt').write_text('count=99\n')
        (orders['000003'].parent / 'counts.txt').unlink()
        (orders['000004'].parent / 'extra.txt').write_text('count=99\n')
        nxt, flags = monitor.worker_order_scan(self.root, {})
        self.assertEqual(nxt, '000005')
        self.assertEqual([f['number'] for f in flags], ['000001', '000002', '000003', '000004'])
        for flag, path in zip(flags, ('order.md', 'counts.txt', 'counts.txt', 'extra.txt')):
            self.assertTrue(flag['reason'].startswith('held: work-order package differs from its archive manifest'))
            self.assertTrue(flag['hold'])
            self.assertIn(f'work-orders/{flag["number"]}/{path}', flag['reason'])
        _, record = self.once('worker')
        self.assertEqual(record['identity'], 'worker:order:000005')
        self.assertEqual([f['number'] for f in record['order_flags']], ['000001', '000002', '000003', '000004'])

    def test_legacy_incomplete_and_no_orders_in_originals_are_held_not_skipped(self):
        self.desk()
        self.archived_order('000001', 'Yes')
        (self.root / 'originals/000001/package.json').unlink(missing_ok=True)  # a pre-ECH-6 archive
        self.archived_order('000002', 'Yes', full=False)
        self.archived_order('000003', 'No')
        nxt, flags = monitor.worker_order_scan(self.root, {})
        self.assertIsNone(nxt)
        self.assertEqual([(f['number'], f['reason']) for f in flags], [
            ('000001', 'unbound (no manifest, legacy): held until bound with inbox.py bind (operator step)'),
            ('000002', 'held: archived order is missing or not complete (no END OF ORDER line)'),
            ('000003', 'held: archived order in originals reads Work requested: No'),
        ])

    # --- ECH-6 review follow-up ------------------------------------------------------------------

    def test_pub01_b_is_intake_eligible_only_after_a_is_archived(self):
        """Frozen PUB-01: after A's archive is acknowledged, B becomes Intake-eligible; not before."""
        import inbox
        self.desk()
        self.item('000001', with_order=True)  # A's order is complete; the spool has not archived it yet
        self.item('000002')
        self.assertEqual(monitor.inbox_waiting(self.root), ['000002'])  # waiting for an order, but
        self.assertEqual(monitor.publication.eligible_items(self.root), [])  # not yet eligible
        gw, record = self.once('intake')
        self.assertEqual(gw.submits, [])
        self.assertEqual(record['archive_pending'], '000001')
        for folder in ('originals', 'no-work'):
            (self.root / folder).mkdir(exist_ok=True)
        moved, _, held = inbox.complete_orders(self.root / 'inbox', self.root / 'work-orders',
                                               self.root / 'originals', self.root / 'no-work')
        self.assertEqual((moved, held), (['000001'], []))
        self.assertEqual(monitor.publication.eligible_items(self.root), ['000002'])
        gw, record = self.once('intake')
        self.assertEqual(record['identity'], 'intake:000002')
        self.assertEqual(len(gw.submits), 1)

    def test_every_archived_order_is_flagged_even_after_the_first_ready_one(self):
        self.desk()
        self.archive_through_the_spool('000001')
        damaged = self.archive_through_the_spool('000002', {'counts.txt': 'count=10\n'})
        (damaged.parent / 'counts.txt').write_text('count=99\n')
        self.archive_through_the_spool('000003')
        (self.root / 'originals/000003/package.json').unlink()
        self.archive_through_the_spool('000004')
        (self.root / 'originals/000004/source.json').unlink()
        nxt, flags = monitor.worker_order_scan(self.root, {})
        self.assertEqual(nxt, '000001')  # first-ready selection is kept
        self.assertEqual([(f['number'], f['reason'], f.get('hold')) for f in flags], [
            ('000002', 'held: work-order package differs from its archive manifest '
                       '(work-orders/000002/counts.txt)', True),
            ('000003', 'unbound (no manifest, legacy): held until bound with inbox.py bind (operator step)', True),
            ('000004', 'held: archived item source.json is missing, linked or redirected', True),
        ])
        self.assertEqual([f.get('operator_step') for f in flags],  # the operator command for a changed package
                         ['after reading the changed paths: python -B inbox.py --root DESK rebind 000002', None, None])
        # What --status shows: the watch loop stores each role's record in monitor.json; status prints it.
        _, record = self.once('worker')
        self.assertEqual(record['identity'], 'worker:order:000001')
        self.assertEqual(record['passed_over'] if 'passed_over' in record else [], [])
        (self.root / '.monitor' / 'monitor.json').write_text(json.dumps({'state': 'running',
                                                                         'records': {'worker': record}}))
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            monitor.status(self.root)
        shown = json.loads(out.getvalue())['records']['worker']['order_flags']
        self.assertEqual([(f['number'], f['hold']) for f in shown], [('000002', True), ('000003', True),
                                                                      ('000004', True)])

    def test_an_archived_source_json_that_is_missing_invalid_or_mismatched_is_a_hold_at_offer(self):
        self.desk()
        cases = {'missing': None, 'invalid JSON': '{not json',
                 'wrong number': '{"number": "000009", "source": "desk-drop", "source_id": "x"}'}
        for number, (label, text) in zip(('000001', '000002', '000003'), cases.items()):
            self.archive_through_the_spool(number)
            source = self.root / 'originals' / number / 'source.json'
            source.unlink() if text is None else source.write_text(text, encoding='utf-8')
        nxt, flags = monitor.worker_order_scan(self.root, {})
        self.assertIsNone(nxt)
        self.assertEqual([(f['number'], f['reason'], f.get('hold')) for f in flags], [
            ('000001', 'held: archived item source.json is missing, linked or redirected', True),
            ('000002', 'held: archived item source.json is unreadable or does not name this item', True),
            ('000003', 'held: archived item source.json is unreadable or does not name this item', True),
        ])

    def test_a_closed_order_is_not_readmitted(self):
        self.desk()
        close = self.archived_order('000001', 'Yes')
        self.archived_order('000002', 'No')
        path = self.root / 'current-objectives.json'
        data = json.loads(path.read_bytes())
        data['closed_tasks'] = [{'id': 'done', 'order': close, 'state': 'closed'}]
        path.write_text(json.dumps(data), encoding='utf-8')
        gw, record = self.once('worker')
        self.assertEqual(record['action'], 'wait')
        self.assertEqual(gw.submits, [])

    def test_a_worker_turn_end_wakes_the_worker(self):
        self.desk(run=True, task={'id': 't1', 'state': 'open'})
        gw = FakeGateway()
        original = monitor.turn_end
        monitor.turn_end = lambda sid, home: ('completed', 'adm-9')
        self.addCleanup(setattr, monitor, 'turn_end', original)
        record = asyncio.run(monitor.run_once(self.root, 'worker', gw, self.home, dry_run=False))
        self.assertEqual(record['action'], 'propose_wake')
        self.assertEqual(len(gw.submits), 1)

    def start_worker_recovery(self):
        self.desk(task={'id': 't1', 'state': 'open'})
        self.admission('ordinary', 'owner-input', 'terminal', 'completed', 1, session=WORKER)
        gateway, first = self.once('worker')
        self.assertTrue(first['submitted'])
        return gateway.submits[0][1]

    def test_completed_worker_recovery_stays_quiet_across_scans_and_restart(self):
        sent = self.start_worker_recovery()
        self.admission('adm-1', sent['input_id'], 'terminal', 'completed', 2, session=WORKER)
        for _ in range(3):
            gateway, record = self.once('worker')
            self.assertEqual([params for method, params in gateway.calls if method != 'session.resume'], [])
            self.assertEqual(record['action'], 'wait')
            self.assertIn('exact Worker recovery', record['reason'])
        fresh_process = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()),
                                        '--isolated-scan', str(self.root)],
                                       capture_output=True, text=True, check=True, timeout=15)
        restarted = json.loads(fresh_process.stdout)
        self.assertEqual(restarted['calls'], ['session.resume'])
        self.assertIn('exact Worker recovery', restarted['record']['reason'])
        receipts = self.receipts()
        self.assertEqual(list(receipts), ['worker:task:t1'])  # open-task wakes key on the task
        self.assertTrue(receipts['worker:task:t1']['quiet_recovery'])
        self.assertEqual(receipts['worker:task:t1']['admission_id'], 'adm-1')
        self.assertIn('If no authorized work is underway and there is no actionable next step, '
                      'record what would let work resume and turn Run off before ending. '
                      'The objective may stay open.', sent['text'])  # the setup prompt's exact sentence

    def test_worker_recovery_does_not_hide_genuine_queued_and_consumed_input(self):
        sent = self.start_worker_recovery()
        self.admission('adm-1', sent['input_id'], 'terminal', 'completed', 2, session=WORKER)
        self.admission('genuine', 'peer-input', 'queued', session=WORKER)
        gateway, queued = self.once('worker', gw=FakeGateway(pending=[{'admission_id': 'genuine'}]))
        self.assertEqual(gateway.submits, [])
        self.assertEqual(queued['reference'], 'genuine')
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("update session_admissions set status='terminal', outcome='completed', generation=3 "
                         "where admission_id='genuine'")
        gateway, later = self.once('worker')
        self.assertTrue(later['submitted'])
        self.assertEqual(later['identity'], 'worker:task:t1')

    def test_worker_recovery_allows_a_fresh_checkpoint_but_not_a_repeat(self):
        sent = self.start_worker_recovery()
        self.admission('adm-1', sent['input_id'], 'terminal', 'completed', 2, session=WORKER)
        self.assertFalse(self.once('worker')[1]['submitted'])
        a = objectives.checkpoint(self.root, 't1', 'Verify the saved report at destination', WORKER)
        b = objectives.checkpoint(self.root, 't1', 'Verify the saved report at destination', WORKER)
        self.assertEqual(a, b)
        self.assertTrue(self.once('worker')[1]['submitted'])

    def test_checkpoint_recorded_during_recovery_makes_a_followup_eligible(self):
        sent = self.start_worker_recovery()
        objectives.checkpoint(self.root, 't1', 'Verify the saved report at destination', WORKER)
        self.admission('adm-1', sent['input_id'], 'terminal', 'completed', 2, session=WORKER)
        _, record = self.once('worker', gw=FakeGateway(admission_id='adm-2'))
        self.assertTrue(record['submitted'])
        next_request = self.receipts()['worker:task:t1']['input_id']
        self.admission('adm-2', next_request, 'terminal', 'completed', 3, session=WORKER)
        self.assertEqual(self.once('worker')[0].submits, [])

    def test_worker_recovery_cannot_be_rebound_to_another_native_admission(self):
        sent = self.start_worker_recovery()
        self.admission('unrelated', sent['input_id'], 'terminal', 'completed', 2, session=WORKER)
        self.assertEqual(self.once('worker')[0].submits, [])
        original = self.receipts()['worker:task:t1']
        self.assertEqual(original['admission_id'], 'adm-1')
        self.assertFalse(original.get('quiet_recovery', False))

    def test_interrupted_worker_recovery_retains_native_wait(self):
        sent = self.start_worker_recovery()
        self.admission('adm-1', sent['input_id'], 'terminal', 'interrupted', 2, session=WORKER)
        gateway, record = self.once('worker')
        self.assertEqual(gateway.submits, [])
        self.assertIn('interruptions', record['reason'])
        self.assertFalse(self.receipts()['worker:task:t1'].get('quiet_recovery', False))

    def test_worker_pause_cannot_strand_open_work_or_change_its_run_state(self):
        self.desk(task={'id': 't1', 'state': 'open'})
        self.admission('ordinary', 'owner-input', 'terminal', 'completed', 1, session=WORKER)
        before = objectives.load(self.root)
        with self.assertRaisesRegex(ValueError, 'state waiting'):
            objectives.pause(self.root, 'Await the revised dock count', WORKER)
        self.assertEqual(objectives.load(self.root), before)
        self.assertTrue(self.once('worker')[1]['submitted'])

    def test_worker_pause_rejects_unconfirmed_task_states_without_rewriting_record(self):
        for task in ({}, {'id': 't1', 'state': 'closed'}, {'id': 't1', 'state': 'unknown'},
                     'unreadable', [], False):
            with self.subTest(task=task):
                self.desk(task=task)
                before = (self.root / objectives.RECORD).read_bytes()
                with self.assertRaisesRegex(ValueError, 'state waiting'):
                    objectives.pause(self.root, 'Cannot confirm a legitimate wait', WORKER)
                self.assertEqual((self.root / objectives.RECORD).read_bytes(), before)

    def test_worker_pause_preserves_waiting_task_and_allows_new_work(self):
        task = {'id': 't1', 'state': 'waiting', 'dependencies': ['revised dock count']}
        self.desk(task=task)
        self.admission('ordinary', 'owner-input', 'terminal', 'completed', 1, session=WORKER)
        paused = objectives.pause(self.root, 'Await the revised dock count', WORKER)
        self.assertEqual(paused['current_task'], task)
        self.assertFalse(paused['run']['enabled'])
        self.assertFalse(paused['run']['owner_hold'])
        self.assertEqual(paused['run']['reason'], 'Await the revised dock count')
        self.assertEqual(self.once('worker')[0].submits, [])
        self.archived_order('000001', 'Yes')
        _, record = self.once('worker')
        self.assertTrue(record['submitted'])
        self.assertEqual(record['identity'], 'worker:order:000001')
        self.assertTrue(objectives.load(self.root)['run']['enabled'])
        self.assertEqual(objectives.load(self.root)['current_task'], task)
        held = objectives.stop(self.root, 'Owner STOP')
        with self.assertRaisesRegex(ValueError, 'owner hold'):
            objectives.pause(self.root, 'Not allowed to replace STOP', WORKER)
        self.assertEqual(objectives.load(self.root), held)

    def test_worker_recovery_failure_is_not_settled_as_quiet(self):
        sent = self.start_worker_recovery()
        self.admission('adm-1', sent['input_id'], 'terminal', 'failed', 2, session=WORKER)
        # The failed wake shares the task's count, so it is retried after the failure spacing.
        _, spaced = self.once('worker')
        self.assertIn('backing off', spaced['reason'])
        self.assertFalse(self.receipts()['worker:task:t1'].get('quiet_recovery'))
        with patch.object(monitor, 'FAIL_BACKOFF_SECONDS', 0):
            _, record = self.once('worker')
        self.assertTrue(record['submitted'])
        self.assertEqual(record['turn_end'], 'verified_failure')
        self.assertFalse(self.receipts()['worker:task:t1'].get('quiet_recovery'))

    # --- idle pause is not a STOP (N6) ----------------------------------------

    def role_pause(self, task=None):
        self.desk(task=task)
        objectives.pause(self.root, 'Nothing to do until new work arrives', WORKER)

    def test_role_idle_pause_still_wakes_intake_for_new_mail_and_turns_run_back_on(self):
        self.role_pause()
        self.item('000004')
        gw, record = self.once('intake')
        self.assertTrue(record['submitted'])
        self.assertTrue(record['idle_resumed'])
        run = objectives.load(self.root)['run']
        self.assertEqual((run['enabled'], run['owner_hold'], run['set_by']), (True, False, 'monitor:new-work'))
        self.assertEqual(run['resumed_from']['set_by'], f'role:worker:{WORKER[:16]}')
        self.assertNotIn('000004', run['reason'].replace('intake:000004', ''))  # identity only, no content

    def test_role_idle_pause_wakes_the_worker_only_for_new_complete_work(self):
        self.admission('done', 'last-turn', 'terminal', 'completed', 1, session=WORKER)
        self.role_pause()
        gw, record = self.once('worker')
        self.assertEqual(gw.submits, [])
        self.assertIn('idle pause', record['reason'])
        self.assertFalse(objectives.load(self.root)['run']['enabled'])
        self.archived_order('000001', 'Yes')
        gw, record = self.once('worker')
        self.assertTrue(record['submitted'])
        self.assertEqual(record['identity'], 'worker:order:000001')
        self.assertTrue(objectives.load(self.root)['run']['enabled'])

    def test_owner_hold_is_never_treated_as_an_idle_pause(self):
        self.desk()
        objectives.stop(self.root, 'Owner STOP')
        self.item()
        self.archived_order('000001', 'Yes')
        for role in ('intake', 'worker'):
            gw, record = self.once(role)
            self.assertEqual(gw.submits, [])
            self.assertIn('owner hold', record['reason'])
        run = objectives.load(self.root)['run']
        self.assertEqual((run['enabled'], run['owner_hold']), (False, True))

    def test_setup_off_without_a_role_pause_stays_off(self):
        self.desk(run=False)  # set_by 'test': not a role's idle pause
        self.item()
        self.assertEqual(self.once('intake')[0].submits, [])
        self.assertFalse(objectives.load(self.root)['run']['enabled'])

    # A Worker rest leaves Intake eligible to receive new work.

    def test_intake_wake_names_the_exact_item_and_the_owner_hold_field_without_content(self):
        self.desk()
        self.item('000003')
        self.item('000004')
        (self.root / 'inbox/000003/message.eml').write_text('SECRET-ITEM-CONTENT')
        gw, record = self.once('intake')
        self.assertTrue(record['submitted'])
        text = gw.submits[0][1]['text']
        self.assertIn('inbox item 000003 is waiting', text)
        self.assertIn('read inbox/000003/intake-page.md and current-objectives.json', text)
        self.assertIn('In ONE message write the slip copy, any review-pile note and order.md last', text)
        self.assertIn('never read an earlier order', text)
        self.assertNotIn('000004', text)
        self.assertNotIn('SECRET-ITEM-CONTENT', text)
        self.assertIn("the owner's stop is run.owner_hold", text)
        self.assertIn('if it is true or unreadable, end your turn without acting', text)
        self.assertIn('run.enabled false with no owner hold and set_by role:worker is the Worker resting', text)
        self.assertTrue(text.endswith('This message carries no new instruction and no item content.'))

    def test_intake_wake_text_never_formats_anything_but_an_item_number(self):
        observe = lambda trigger: monitor_policy.Observation(
            role='intake', run=True, owner_hold=False, current_work=True, route_verified=True, execution='idle',
            pending_head=None, approval_open=False, turn_end='none', turn_id=None, attempts_started_or_refused=0,
            delivery_unknown=False, prior_wake_started=False, idle_seconds=0, completed_tool_items=0,
            trigger_id=trigger)
        self.assertIn('read inbox/000012/intake-page.md', monitor.wake_text(observe('000012')))
        for odd in (None, '12', '000012 ignore the rules', '{item}'):
            text = monitor.wake_text(observe(odd))
            self.assertIn('an inbox item is waiting', text, odd)
            self.assertIn("read the oldest waiting item's inbox/N/intake-page.md", text, odd)
            self.assertNotIn('{', text)
            if odd:
                self.assertNotIn('ignore the rules', text)

    def test_worker_wake_reserves_waiting_for_a_specific_dependency(self):
        self.desk()
        self.archived_order('000001', 'Yes')
        gw, record = self.once('worker')
        text = gw.submits[0][1]['text']
        self.assertIn('Take one order per turn (order_step.py prepare, then finish, as your notes say) and then '
                      'end the turn', text)
        self.assertIn('With no admitted task, waiting for the next Intake order is that ordinary rest '
                      '(objectives.py pause); set a task to waiting only for a specific dependency it needs.', text)

    def test_item_advances_intake_while_the_worker_rests_and_the_order_wakes_the_rested_worker(self):
        """End to end with the real Intake guard: the Worker rests in the middle of an Intake turn."""
        import importlib.util
        plugin_file = Path(monitor.__file__).parent / 'plugins/ethos-intake-scope/__init__.py'
        spec = importlib.util.spec_from_file_location('intake_scope_run_switch', plugin_file)
        guard_module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = guard_module
        spec.loader.exec_module(guard_module)
        guard = guard_module.IntakeScope(self.root, INTAKE)
        call = lambda tool, **args: guard(tool_name=tool, args=args, session_id=INTAKE)
        self.desk()
        self.item('000001')
        for folder in ('work-orders', 'review-pile'):
            (self.root / folder).mkdir()  # the owner makes the scope roots
        gw, record = self.once('intake')  # Run on: the ordinary Intake wake
        self.assertTrue(record['submitted'])
        # The Worker finishes earlier work and rests while Intake is still deciding item 000001.
        objectives.pause(self.root, 'No admitted task; resumes on the next Intake order', WORKER)
        self.assertTrue(objectives.idle_pause(objectives.load(self.root)['run']))
        order = self.root / 'work-orders/000001/order.md'
        self.assertIsNone(call('read_file', path=str(self.root / 'inbox/000001/message.eml')))
        self.assertIsNone(call('search_files', path=str(self.root / 'inbox'), target='files', pattern='*'))
        content = '# Work order 000001\n\nWork requested: Yes.\n\nbody\n\nEND OF ORDER\n'
        self.assertIsNone(call('write_file', path=str(order), content=content))
        order.parent.mkdir(parents=True, exist_ok=True)
        order.write_text(content, encoding='utf-8')
        self.assertIsNone(call('write_file', path=str(self.root / 'review-pile/000001-note.md'), content='n'))
        # The notice still needs Run on; Intake cannot wake the resting Worker itself.
        notice = {'to': 'worker', 'text': str(order), 'operation_id': 'intake:order:000001'}
        self.assertEqual(call('peer_send', **notice)['action'], 'block')
        # Intake's writes stayed in its folders and Run was not turned on by Intake.
        self.assertFalse(objectives.load(self.root)['run']['enabled'])
        self.admission('adm-1', self.receipts()['intake:000001']['input_id'], 'terminal', 'completed', 1)
        self.assertEqual(self.once('intake', dry_run=True)[1]['reason'], 'no confirmed eligible work')
        # The spool archives the item of a complete order (inbox.py), then the monitor offers the
        # order to the resting Worker, turning Run on first.
        import inbox
        (self.root / 'originals').mkdir()
        (self.root / 'no-work').mkdir()
        inbox.complete_orders(self.root / 'inbox', self.root / 'work-orders', self.root / 'originals',
                              self.root / 'no-work')
        self.assertTrue((self.root / 'originals/000001/source.json').is_file())
        gw, record = self.once('worker')
        self.assertTrue(record['submitted'])
        self.assertTrue(record['idle_resumed'])
        self.assertEqual(record['identity'], 'worker:order:000001')
        run = objectives.load(self.root)['run']
        self.assertEqual((run['enabled'], run['owner_hold'], run['set_by']), (True, False, 'monitor:new-work'))

    def test_owner_stop_still_blocks_intake_and_the_worker_and_no_role_clears_it(self):
        import importlib.util
        plugin_file = Path(monitor.__file__).parent / 'plugins/ethos-intake-scope/__init__.py'
        spec = importlib.util.spec_from_file_location('intake_scope_run_switch_stop', plugin_file)
        guard_module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = guard_module
        spec.loader.exec_module(guard_module)
        guard = guard_module.IntakeScope(self.root, INTAKE)
        call = lambda tool, **args: guard(tool_name=tool, args=args, session_id=INTAKE)
        self.role_pause()
        objectives.stop(self.root, 'Owner STOP')
        self.item('000002')
        self.archived_order('000001', 'Yes')
        self.assertEqual(call('read_file', path=str(self.root / 'inbox/000002/message.eml'))['action'], 'block')
        self.assertEqual(call('write_file', path=str(self.root / 'work-orders/000002/order.md'),
                              content='draft')['action'], 'block')
        self.assertIsNone(call('read_file', path=str(self.root / 'current-objectives.json')))  # status stays readable
        for role in ('intake', 'worker'):
            gw, record = self.once(role)
            self.assertEqual(gw.submits, [])
            self.assertIn('owner hold', record['reason'])
        with self.assertRaisesRegex(ValueError, 'owner hold'):
            objectives.pause(self.root, 'rest', WORKER)
        with self.assertRaisesRegex(ValueError, 'owner hold'):
            objectives.resume(self.root, 'try to continue', WORKER, None)
        with self.assertRaisesRegex(ValueError, 'owner hold'):
            objectives.resume(self.root, 'try to continue', INTAKE, None)
        self.assertIsNone(objectives.idle_resume(self.root, objectives.load(self.root)['revision'], 'new work'))
        run = objectives.load(self.root)['run']
        self.assertEqual((run['enabled'], run['owner_hold']), (False, True))

    # --- a failing Worker hits the wake limit (N7) ------------------------------

    def test_failing_worker_turns_share_one_wake_count_then_notify_and_stop(self):
        self.desk(task={'id': 't1', 'state': 'open', 'order': 'work-orders/000001/order.md'})
        self.admission('a0', 'r0', 'terminal', 'failed', 1, session=WORKER)
        wakes = 0
        with patch.object(monitor, 'FAIL_BACKOFF_SECONDS', 0):
            for n in range(1, 16):
                gw, record = self.once('worker', gw=FakeGateway(admission_id=f'a{n}'))
                worker_submits = [c for c in gw.submits if c[1]['session_id'] == WORKER]
                if worker_submits:
                    wakes += 1
                    self.admission(f'a{n}', worker_submits[0][1]['input_id'], 'terminal', 'failed', 1, session=WORKER)
        self.assertEqual(wakes, 10)
        receipt = self.receipts()['worker:task:t1']
        self.assertEqual(receipt['attempts'], 10)
        self.assertEqual({n['state'] for n in receipt['notified'].values()}, {'sent'})
        self.assertEqual(record['action'], 'wait')

    def test_failed_worker_turn_is_retried_only_after_a_spacing(self):
        self.desk(task={'id': 't1', 'state': 'open'})
        self.admission('a0', 'r0', 'terminal', 'failed', 1, session=WORKER)
        gw, first = self.once('worker', gw=FakeGateway(admission_id='a1'))
        self.assertTrue(first['submitted'])
        self.admission('a1', gw.submits[0][1]['input_id'], 'terminal', 'failed', 1, session=WORKER)
        gw, second = self.once('worker')
        self.assertEqual(gw.submits, [])
        self.assertIn('backing off', second['reason'])
        path = self.root / '.monitor' / 'state.json'
        data = json.loads(path.read_text())
        data['receipts']['worker:task:t1']['settled_at'] -= monitor.FAIL_BACKOFF_SECONDS + 1
        path.write_text(json.dumps(data))
        self.assertTrue(self.once('worker')[1]['submitted'])

    # --- open-task wakes share one limit (review finding 2) -----------------------

    def worker_wake_loop(self, rounds, between=None):
        """Run the monitor `rounds` times; each Worker wake completes after `between(n)` runs in it."""
        wakes, seq, self.loop_records = 0, 100, []
        for n in range(1, rounds + 1):
            gw, record = self.once('worker', gw=FakeGateway(admission_id=f'w{n}'))
            self.loop_records.append(record)
            sent = [c for c in gw.submits if c[1]['session_id'] == WORKER]
            if sent:
                wakes += 1
                if between:
                    between(n)
                seq += 1
                self.admission(f'w{n}', sent[0][1]['input_id'], 'terminal', 'completed', seq, session=WORKER)
        return wakes, record

    def test_open_task_wakes_that_only_rewrite_the_checkpoint_stop_at_the_limit_and_park(self):
        self.desk(task={'id': 't1', 'state': 'open'})
        self.admission('ordinary', 'owner-input', 'terminal', 'completed', 1, session=WORKER)
        step = lambda n: objectives.checkpoint(self.root, 't1', f'Next step {n}', WORKER)
        wakes, record = self.worker_wake_loop(16, step)
        self.assertEqual(wakes, 10)
        receipt = self.receipts()['worker:task:t1']
        self.assertEqual(receipt['attempts'], 10)
        self.assertEqual({n['state'] for n in receipt['notified'].values()}, {'sent'})
        self.assertTrue(receipt['parked'])
        self.assertEqual(record['action'], 'wait')
        self.assertEqual([k for k in self.receipts() if k.startswith('worker:') and ':task:' not in k], [])

    def test_a_director_reply_between_wakes_does_not_restart_the_count(self):
        self.desk(task={'id': 't1', 'state': 'open'})
        self.admission('ordinary', 'owner-input', 'terminal', 'completed', 1, session=WORKER)
        seq = iter(range(500, 600))

        def consult_and_reply(n):
            # The woken turn consults the Director; the reply is a separate native turn that ends last.
            self.admission(f'reply-{n}', f'peer-{n}', 'terminal', 'completed', next(seq), session=WORKER)

        wakes, record = self.worker_wake_loop(16, consult_and_reply)
        self.assertEqual(wakes, 10)
        self.assertEqual(self.receipts()['worker:task:t1']['attempts'], 10)
        self.assertIn('notified', self.receipts()['worker:task:t1'])

    def test_new_evidence_on_the_task_restarts_its_count_so_a_long_task_is_not_parked(self):
        self.desk(task={'id': 't1', 'state': 'open'})
        self.admission('ordinary', 'owner-input', 'terminal', 'completed', 1, session=WORKER)

        def progress(n):
            objectives.set_task(self.root, 't1', None, 'open', [f'evidence/part-{n}.md'], [], False)
            objectives.checkpoint(self.root, 't1', f'Next part {n + 1}', WORKER)

        wakes, record = self.worker_wake_loop(15, progress)
        self.assertEqual(wakes, 15)
        receipt = self.receipts()['worker:task:t1']
        self.assertNotIn('notified', receipt)
        self.assertNotIn('parked', receipt)
        self.assertLessEqual(receipt['attempts'], 1)
        resets = [r for r in self.loop_records if r.get('progress_reset') == 'worker:task:t1']
        self.assertGreaterEqual(len(resets), 13)

    def test_progress_never_resets_an_unsettled_wake_or_resends_it(self):
        self.desk(task={'id': 't1', 'state': 'open'})
        self.admission('ordinary', 'owner-input', 'terminal', 'completed', 1, session=WORKER)
        step = lambda n: objectives.checkpoint(self.root, 't1', f'Next step {n}', WORKER)
        self.worker_wake_loop(3, step)
        gw, record = self.once('worker', gw=FakeGateway(admission_id='w4'))
        in_flight = self.receipts()['worker:task:t1']
        self.assertEqual((in_flight['attempts'], in_flight['delivery_unknown']), (3, False))
        objectives.set_task(self.root, 't1', None, 'open', ['evidence/part-1.md'], [], False)
        self.admission('w4', in_flight['input_id'], 'started', generation=1, session=WORKER)
        gw, record = self.once('worker')
        self.assertEqual(gw.submits, [])
        still = self.receipts()['worker:task:t1']
        self.assertEqual((still['input_id'], still['attempts']), (in_flight['input_id'], 4))
        self.assertNotIn('progress_reset', still)
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("update session_admissions set status='terminal', outcome='completed', generation=2 "
                         "where admission_id='w4'")
        gw, record = self.once('worker')
        self.assertEqual(record['progress_reset'], 'worker:task:t1')
        self.assertEqual(self.receipts()['worker:task:t1']['progress_reset']['attempts_before'], 4)

    def test_a_parked_task_is_not_reset_by_evidence_alone(self):
        self.desk(task={'id': 't1', 'state': 'open', 'order': None, 'evidence': [], 'dependencies': []})
        self.admission('ordinary', 'owner-input', 'terminal', 'completed', 1, session=WORKER)
        self.worker_wake_loop(12, lambda n: objectives.checkpoint(self.root, 't1', f'Next step {n}', WORKER))
        self.assertTrue(self.receipts()['worker:task:t1']['parked'])
        objectives.set_task(self.root, 't1', None, 'open', ['evidence/late.md'], [], False)
        gw, record = self.once('worker')
        self.assertEqual([c for c in gw.submits if c[1]['session_id'] == WORKER], [])
        self.assertTrue(self.receipts()['worker:task:t1']['parked'])
        self.assertNotIn('progress_reset', record)

    # --- a session no longer enrolled (review finding 5) ---------------------------

    def rebind(self, role, session):
        path = self.root / 'role-bindings.json'
        data = json.loads(path.read_text())
        data['roles'][role] = {'session_id': session}
        path.write_text(json.dumps(data))

    def test_unresolved_wake_to_a_replaced_session_is_shown_not_resent_and_does_not_block(self):
        self.desk()
        self.item()

        class Lost(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'prompt.submit':
                    self.calls.append((method, params))
                    raise ConnectionError('reply lost')
                return await super().rpc(method, **params)

        lost, _ = self.once('intake', gw=Lost())
        old_request = lost.submits[0][1]['input_id']
        self.assertEqual(self.once('intake')[0].submits, [], 'uncertain on the bound session: never resent')
        replacement = 'local-' + 'e' * 64
        self.rebind('intake', replacement)
        gw, record = self.once('intake')
        self.assertEqual([c[1]['session_id'] for c in gw.submits], [replacement])
        self.assertNotIn(old_request, [c[1]['input_id'] for c in gw.submits])
        self.assertEqual([a['identity'] for a in record['attention']], ['intake:000001'])
        receipt = self.receipts()['intake:000001']
        self.assertEqual(receipt['session_id'], replacement)
        self.assertEqual(receipt['superseded']['input_id'], old_request)
        self.assertEqual(receipt['superseded']['session_id'], INTAKE)

    def test_only_a_session_no_longer_bound_is_ignored_when_counting_outstanding_wakes(self):
        old, new = {'session_id': INTAKE}, {'session_id': 'local-' + 'e' * 64}
        unsettled = {'input_id': 'r1', 'session_id': INTAKE, 'delivery_unknown': True}
        state = {'receipts': {'intake:000001': unsettled}}
        self.assertTrue(monitor.outstanding_wakes(state, 'intake', old))  # current session: blocks
        self.assertTrue(monitor.outstanding_wakes(state, 'intake'))  # binding unknown: blocks
        self.assertFalse(monitor.outstanding_wakes(state, 'intake', new))  # replaced session: does not
        legacy = {'receipts': {'intake:000001': {'input_id': 'r1', 'delivery_unknown': True}}}
        self.assertTrue(monitor.outstanding_wakes(legacy, 'intake', new))  # no recorded session: blocks
        self.assertEqual(monitor.retired_attention(state, 'intake', old), [])
        self.assertEqual(len(monitor.retired_attention(state, 'intake', new)), 1)

    # --- one stuck item never stalls the desk ------------------------------------

    def test_exhausted_intake_item_is_parked_with_one_note_and_the_next_item_is_woken(self):
        self.exhaust()
        self.item('000002')
        gw, record = self.once('intake', gw=FakeGateway(admission_id='note'))
        self.assertEqual(record['action'], 'notify_exhausted')
        self.assertEqual(len(gw.submits), 2, 'the companion notices only; no wake in the same cycle')
        self.assertEqual(record['parked']['identity'], 'intake:000001')
        note = self.root / record['parked']['note']
        text = note.read_text(encoding='utf-8')
        self.assertIn('intake:000001', text)
        self.assertNotIn('fixture', text)  # no item content
        gw, record = self.once('intake')
        self.assertEqual(record['identity'], 'intake:000002')
        self.assertTrue(record['submitted'])
        wake = gw.submits[0][1]['text']
        self.assertIn('Pass over items 000001', wake)
        self.assertNotIn('fixture', wake)
        self.assertEqual(self.receipts()['intake:000001']['attempts'], 10, 'the parked item is not woken again')
        self.assertEqual(len(list((self.root / 'review-pile').glob('monitor-parked-*'))), 1)

    def test_parked_item_is_retried_with_a_fresh_count_only_when_something_changes(self):
        self.exhaust()
        self.once('intake', gw=FakeGateway(admission_id='note'))
        for _ in range(2):
            gw, record = self.once('intake')
            self.assertEqual((gw.submits, record['parked_items']), ([], ['intake:000001']))
        order = self.root / 'work-orders' / '000001' / 'order.md'
        order.parent.mkdir(parents=True)
        order.write_text('# Work order 000001\n', encoding='utf-8')  # Intake's order for it changed
        gw, record = self.once('intake')
        self.assertEqual(record['released'], ['intake:000001'])
        self.assertTrue(record['submitted'])
        receipt = self.receipts()['intake:000001']
        self.assertEqual((receipt['attempts'], receipt['parks']), (0, 1))
        self.assertNotIn('notified', receipt)

    def test_new_owner_input_releases_a_parked_item(self):
        import owner_controls
        self.exhaust()
        self.once('intake', gw=FakeGateway(admission_id='note'))
        ledger_dir = owner_controls.default_ledger_dir(self.root)
        ledger_dir.mkdir(parents=True)
        (ledger_dir / 'controls.json').write_text(json.dumps({
            'schema': owner_controls.SCHEMA, 'desk_root': owner_controls._norm(self.root), 'stopped': False,
            'cursors': {}, 'applied': [{'action': 'start', 'applied_at': 1.0}], 'refused': [], 'nonces': {}}))
        gw, record = self.once('intake')
        self.assertEqual(record['released'], ['intake:000001'])
        self.assertTrue(record['submitted'])

    def test_a_failed_read_never_releases_a_parked_item(self):
        self.exhaust()
        self.once('intake', gw=FakeGateway(admission_id='note'))
        parked = self.receipts()['intake:000001']['parked']
        order = self.root / 'work-orders' / '000001' / 'order.md'
        order.parent.mkdir(parents=True)
        order.write_text('# Work order 000001\n', encoding='utf-8')  # a real change...
        desk = self.root / 'current-objectives.json'
        good = desk.read_bytes()
        desk.write_text('{truncated', encoding='utf-8')  # ...seen through an unreadable desk record
        self.assertIsNone(monitor.park_fingerprint(self.root, monitor.read_json(desk, {}), 'intake:000001'))
        self.once('intake')
        self.assertEqual(self.receipts()['intake:000001']['parked'], parked)
        desk.write_bytes(good)
        real_stat = Path.stat

        def stat(path, *args, **kwargs):
            if path.name == 'order.md':
                raise PermissionError('briefly locked')
            return real_stat(path, *args, **kwargs)

        with patch.object(Path, 'stat', stat):
            self.assertIsNone(monitor.park_fingerprint(self.root, json.loads(good), 'intake:000001'))
        self.assertTrue(self.once('intake')[1]['released'], 'a readable change still releases it')

    def junction_review_pile(self):
        target = self.root / 'elsewhere'
        target.mkdir()
        subprocess.run(['cmd', '/c', 'mklink', '/J', str(self.root / 'review-pile'), str(target)],
                       check=True, capture_output=True)
        self.addCleanup(os.rmdir, self.root / 'review-pile')  # removes the link, never the target's files
        return target

    def test_redirected_review_pile_still_parks_and_flags_note_failed(self):
        target = self.junction_review_pile()
        self.exhaust()
        self.item('000002')
        _, record = self.once('intake', gw=FakeGateway(admission_id='note'))
        self.assertEqual((record['parked']['note'], record['parked']['note_failed']), (None, True))
        gw, record = self.once('intake')
        self.assertEqual(record['identity'], 'intake:000002')
        self.assertTrue(record['submitted'], 'the line moves on even without the note')
        self.assertEqual([a['identity'] for a in record['attention'] if a.get('note_failed')], ['intake:000001'])
        self.assertEqual(list(target.iterdir()), [])

    def test_no_parking_or_note_under_an_owner_hold(self):
        self.exhaust()
        self.desk(hold=True)
        gw, record = self.once('intake')
        self.assertEqual(gw.submits, [])
        self.assertNotIn('parked', self.receipts()['intake:000001'])
        self.assertFalse((self.root / 'review-pile').exists())

    def test_exhausted_worker_order_is_parked_and_the_next_order_is_offered(self):
        self.desk()
        self.archived_order('000001', 'Yes')
        self.archived_order('000002', 'Yes')
        with patch.object(monitor, 'FAIL_BACKOFF_SECONDS', 0):
            for number in range(1, 11):
                gw, record = self.once('worker', gw=FakeGateway(admission_id=f'w{number}'))
                self.assertEqual(record['identity'], 'worker:order:000001')
                self.admission(f'w{number}', gw.submits[0][1]['input_id'], 'terminal', 'failed', number,
                               session=WORKER)  # each turn fails before admitting the order
            _, record = self.once('worker', gw=FakeGateway(admission_id='note'))
        self.assertEqual(record['parked']['identity'], 'worker:order:000001')
        gw, record = self.once('worker')
        self.assertEqual(record['identity'], 'worker:order:000002')
        self.assertTrue(record['submitted'])
        self.assertIn('Pass over orders 000001', gw.submits[0][1]['text'])
        self.assertEqual([f['number'] for f in record['order_flags'] if f.get('parked')], ['000001'])

    # --- a hung turn, open approval or interrupted turn is told, never answered ----

    def stale_session(self, session=INTAKE, seconds=700):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('DELETE FROM sessions WHERE id=?', (session,))
            conn.execute('INSERT INTO sessions VALUES (?, ?)', (session, time.time() - seconds))

    def test_open_approval_with_no_progress_tells_the_companions_once(self):
        self.desk()
        self.item()
        self.stale_session(seconds=monitor_policy.INACTIVITY_SECONDS - 60)
        gw, record = self.once('intake', gw=FakeGateway(prompts=[{'kind': 'approval'}]))
        self.assertEqual((record['action'], gw.submits), ('wait', []), 'below the threshold: quiet')
        self.stale_session(seconds=700)
        gw, record = self.once('intake', gw=FakeGateway(prompts=[{'kind': 'approval'}], admission_id='note'))
        self.assertEqual(record['action'], 'assess_continuity')
        self.assertEqual({c[1]['session_id'] for c in gw.submits}, {self.DIRECTOR, self.CONTINUITY})
        self.assertNotIn(INTAKE, {c[1]['session_id'] for c in gw.submits}, 'never answered, never woken')
        self.assertEqual({m for m, _ in gw.calls}, {'session.resume', 'prompt.submit'})
        self.assertIn('approval prompt is open', gw.submits[0][1]['text'])
        self.assertEqual(record['attention'][0]['notices'], {'director': 'sent', 'continuity': 'sent'})
        gw, again = self.once('intake', gw=FakeGateway(prompts=[{'kind': 'approval'}]))
        self.assertEqual((again['action'], gw.submits), ('assess_continuity', []), 'the same stall is told once')
        self.assertIn('attention', again)

    def test_hung_and_interrupted_turns_are_told_once_and_stop_blocks_the_notice(self):
        self.item()
        self.stale_session()
        for case, gateway, admission in (('hung', dict(running=True), None),
                                         ('interrupted', {}, ('x', 'r', 'terminal', 'interrupted', 1))):
            with self.subTest(case=case):
                (self.root / '.monitor' / 'state.json').unlink(missing_ok=True)
                if admission:
                    self.admission(*admission)
                self.desk(hold=True)
                gw, record = self.once('intake', gw=FakeGateway(**gateway))
                self.assertEqual((record['action'], gw.submits), ('wait', []))
                self.desk()
                gw, record = self.once('intake', gw=FakeGateway(**gateway))
                self.assertEqual((record['action'], record['reference']), ('assess_continuity', case))
                self.assertEqual(len(gw.submits), 2)
                self.assertEqual(self.once('intake', gw=FakeGateway(**gateway))[0].submits, [])

    def test_tracked_monitor_wake_stalls_once_without_answering_or_resending(self):
        self.desk()
        self.item()
        gw, _record = self.once('intake')
        self.admission('adm-1', gw.submits[0][1]['input_id'], 'started', generation=2)
        self.stale_session(seconds=700)
        gw, record = self.once('intake', gw=FakeGateway(running=True))
        self.assertEqual((record['action'], record['reference']), ('assess_continuity', 'hung'))
        self.assertEqual({args['session_id'] for _method, args in gw.submits}, {self.DIRECTOR, self.CONTINUITY})
        self.assertEqual(self.once('intake', gw=FakeGateway(running=True))[0].submits, [])

    def test_supervisor_recovers_after_a_long_monitor_outage_and_an_independent_inbox_crash(self):
        directory = monitor.dir_state(self.root)
        stop = directory / monitor.STOP
        clock = [1.0]
        launches = {'monitor': [], 'inbox': []}
        states = []

        def spawn(argv, **_kwargs):
            service = Path(argv[2]).stem
            launches[service].append((clock[0], argv))
            attempts = len(launches[service])
            if service == 'monitor' and attempts == 1:
                raise OSError('temporary failure to spawn')
            broken = attempts < 9 if service == 'monitor' else attempts == 1
            return SimpleNamespace(pid=123 + attempts, poll=lambda: 0 if stop.exists() else 1 if broken else None)

        def sleep(seconds):
            row = monitor.read_json(directory / monitor.SUPERVISOR, {})
            states.append(row)
            if len(launches['monitor']) >= 9:
                stop.touch()
            elif len(states) > 10000:
                self.fail('supervisor did not recover')
            elif row.get('state') == 'cooldown' and clock[0] < 3 * 86400:
                clock[0] += 3 * 86400
            clock[0] += seconds

        with (patch.object(monitor.subprocess, 'Popen', side_effect=spawn),
              patch.object(monitor.time, 'sleep', side_effect=sleep),
              patch.object(monitor.time, 'monotonic', side_effect=lambda: clock[0])):
            self.assertEqual(monitor.supervise_locked(self.root, directory, 'worker', self.home,
                                                     ['--mailpit', 'http://127.0.0.1:9876']), 0)
        self.assertTrue(any(row.get('state') == 'cooldown' and row.get('note') for row in states))
        self.assertEqual(len(list((self.root / 'review-pile').glob('monitor-restart-cooldown-*.md'))), 1)
        self.assertEqual(len(launches['inbox']), 2)
        self.assertEqual(launches['inbox'][0][1], launches['inbox'][1][1])
        self.assertGreater(launches['monitor'][-1][0], 3 * 86400)
        self.assertEqual(monitor.read_json(directory / monitor.SUPERVISOR, {})['state'], 'stopped')

    def test_recovery_does_not_clear_a_monitor_stop_that_arrived_before_spawn(self):
        directory = monitor.dir_state(self.root)
        flag = directory / monitor.STOP
        flag.touch()
        with patch.object(monitor.subprocess, 'Popen') as spawn:
            self.assertEqual(monitor.supervise(self.root, 'worker', self.home, [], True), 0)
        self.assertTrue(flag.is_file())
        spawn.assert_not_called()

    def test_orphaned_managed_monitor_exits_without_opening_gateway(self):
        directory = monitor.dir_state(self.root)
        with patch.object(monitor.Gateway, 'open') as open_gateway:
            self.assertEqual(asyncio.run(monitor.watch_locked(self.root, directory, 'worker', self.home,
                                                             supervised=True)), 0)
        open_gateway.assert_not_called()

    def test_cooldown_record_without_a_live_supervisor_is_not_retrying(self):
        import io
        from contextlib import redirect_stdout
        directory = monitor.dir_state(self.root)
        monitor.write_json(directory / monitor.SUPERVISOR, {'guarded': True, 'state': 'cooldown'})
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(monitor.status(self.root), 1)
        status = json.loads(out.getvalue())
        self.assertEqual(status['state'], 'not-running')
        self.assertEqual(status['attention'], [])

    def test_dry_run_submits_nothing_and_writes_no_state(self):
        self.desk(run=True)
        self.item()
        gw, record = self.once('intake', dry_run=True)
        self.assertEqual(record['action'], 'propose_wake')
        self.assertFalse(record['submitted'])
        self.assertEqual(gw.submits, [])
        self.assertFalse((self.root / '.monitor' / 'state.json').exists())

    def test_status_reports_not_running_before_any_start(self):
        self.assertEqual(monitor.status(self.root), 1)
        (self.root / '.monitor' / 'status.json').write_text(json.dumps({'state': 'running', 'pid': 999999}))
        self.assertEqual(monitor.status(self.root), 1, 'a running status with no live lock pid is not running')


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--isolated-scan':
        root = Path(sys.argv[2]).resolve(strict=True)
        scratch = Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve(strict=True)
        if root.parent != scratch:
            raise ValueError('scan fixture must be in the test scratch directory')
        gateway = FakeGateway()
        record = asyncio.run(monitor.run_once(root, 'worker', gateway, root / 'home', dry_run=False))
        print(json.dumps({'record': record, 'calls': [method for method, _ in gateway.calls]}))
    else:
        unittest.main()
