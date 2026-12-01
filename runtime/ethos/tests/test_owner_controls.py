import asyncio
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
import uuid
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor  # noqa: E402
import objectives  # noqa: E402
import owner_controls  # noqa: E402

WORKER = 'local-' + 'a' * 64
OWNER_SID = 'sid:S-1-5-21-1000-1000-1000-1001'

# CREATE TABLE statements copied read-only from the installed Hermes state.db (sessions, messages,
# session_admissions). Indexes and triggers that need other tables are left out.
HERMES_DDL = '''
CREATE TABLE sessions (
    id TEXT PRIMARY KEY, source TEXT NOT NULL, user_id TEXT, session_key TEXT, chat_id TEXT, chat_type TEXT,
    thread_id TEXT, display_name TEXT, origin_json TEXT, expiry_finalized INTEGER DEFAULT 0, model TEXT,
    model_config TEXT, system_prompt TEXT, system_prompt_hash TEXT, parent_session_id TEXT,
    started_at REAL NOT NULL, ended_at REAL, end_reason TEXT, message_count INTEGER DEFAULT 0,
    tool_call_count INTEGER DEFAULT 0, input_tokens INTEGER DEFAULT 0, output_tokens INTEGER DEFAULT 0,
    cache_read_tokens INTEGER DEFAULT 0, cache_write_tokens INTEGER DEFAULT 0, reasoning_tokens INTEGER DEFAULT 0,
    cwd TEXT, git_branch TEXT, git_repo_root TEXT, git_metadata_generation INTEGER NOT NULL DEFAULT 0,
    billing_provider TEXT, billing_base_url TEXT, billing_mode TEXT, estimated_cost_usd REAL,
    actual_cost_usd REAL, cost_status TEXT, cost_source TEXT, pricing_version TEXT, title TEXT,
    title_source TEXT, last_activity_at REAL, last_activity_description TEXT, last_activity_provenance TEXT,
    api_call_count INTEGER DEFAULT 0, handoff_state TEXT, handoff_platform TEXT, handoff_error TEXT,
    compression_failure_cooldown_until REAL, compression_failure_error TEXT,
    compression_fallback_streak INTEGER NOT NULL DEFAULT 0, compression_ineffective_count INTEGER NOT NULL DEFAULT 0,
    compression_recovery_deadline REAL, profile_name TEXT, rewind_count INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0, pinned INTEGER NOT NULL DEFAULT 0, hidden INTEGER NOT NULL DEFAULT 0,
    last_read_at REAL, tool_names TEXT, "created_source" TEXT,
    "compression_overload_streak" INTEGER NOT NULL DEFAULT 0, "transport_profile" TEXT,
    "auto_archived" INTEGER NOT NULL DEFAULT 0, "runtime_revision" INTEGER NOT NULL DEFAULT 0,
    "runtime_generation" INTEGER NOT NULL DEFAULT 0, "transcript_revision" INTEGER NOT NULL DEFAULT 0,
    "prompt_cache_clock" TEXT,
    FOREIGN KEY (parent_session_id) REFERENCES sessions(id),
    FOREIGN KEY (system_prompt_hash) REFERENCES system_prompts(hash)
);
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL REFERENCES sessions(id), role TEXT NOT NULL,
    content TEXT, tool_call_id TEXT, tool_calls TEXT, tool_name TEXT, effect_disposition TEXT,
    timestamp REAL NOT NULL, token_count INTEGER, finish_reason TEXT, reasoning TEXT, reasoning_content TEXT,
    reasoning_details TEXT, codex_reasoning_items TEXT, codex_message_items TEXT, platform_message_id TEXT,
    observed INTEGER DEFAULT 0, _compressed_summary INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1,
    compacted INTEGER NOT NULL DEFAULT 0, api_content TEXT, display_kind TEXT, display_metadata TEXT,
    "display_identity" BLOB, "display_order" INTEGER, "message_uid" TEXT, "absorbed_message_uids" TEXT,
    "tool_call_uids" TEXT, "tool_call_uid" TEXT);
CREATE TABLE session_admissions (
    seq INTEGER PRIMARY KEY AUTOINCREMENT, admission_id TEXT NOT NULL UNIQUE, request_id TEXT NOT NULL,
    principal_id TEXT NOT NULL, target_session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE RESTRICT,
    lineage_json TEXT NOT NULL, payload_json TEXT NOT NULL, payload_digest TEXT NOT NULL,
    intent TEXT NOT NULL CHECK (intent IN ('queue','steer','redirect')),
    status TEXT NOT NULL CHECK (status IN ('queued','started','unknown','terminal')),
    outcome TEXT, owner_epoch INTEGER, generation INTEGER,
    UNIQUE (principal_id, target_session_id, request_id),
    CHECK (status != 'started' OR (owner_epoch IS NOT NULL AND generation IS NOT NULL))
);
'''


class FakeGateway:
    def __init__(self):
        self.calls = []

    async def rpc(self, method, **params):
        self.calls.append((method, params))
        if method == 'session.resume':
            return {'session_id': params['session_id'], 'running': False, 'pending': [],
                    'open_requests': [], 'prompts': []}, None
        if method == 'prompt.submit':
            return {'admission_id': 'adm-wake'}, None
        return None, {'message': 'invalid_params'}

    async def close(self):
        pass

    transport_failed = False


class OwnerControlsBase(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve())
        self.addCleanup(scratch.cleanup)
        base = Path(scratch.name)
        self.root = base / 'desk'
        self.root.mkdir()
        self.home = base / 'hermes'
        self.home.mkdir()
        self.owner_home = base / 'owner'
        env = patch.dict(os.environ, {'ETHOS_OWNER_HOME': str(self.owner_home)})
        env.start()
        self.addCleanup(env.stop)
        self.ledger_dir = owner_controls.default_ledger_dir(self.root)
        (self.root / 'role-bindings.json').write_text(json.dumps(
            {'schema': 'ethos.role-bindings.v1', 'roles': {'worker': {'session_id': WORKER}}}))
        objectives.prepare(self.root, 'Synthetic owner control fixture.', 'rolling')
        self.db = self.home / 'state.db'
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.executescript(HERMES_DDL)
            conn.execute('INSERT INTO sessions (id, source, user_id, started_at) VALUES (?, ?, ?, ?)',
                         (WORKER, 'local', OWNER_SID, time.time()))
        self.message('user', 'stop')  # history: never applied
        self.message('user', 'start')

    # --- fixture rows -----------------------------------------------------------------------------

    def message(self, role, content, *, aid=None, kind=None, meta=None, active=1):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            return conn.execute(
                'INSERT INTO messages (session_id, role, content, timestamp, platform_message_id, active, '
                'display_kind, display_metadata) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                (WORKER, role, content, time.time(), aid, active, kind,
                 json.dumps(meta) if meta is not None else None)).lastrowid

    def admit(self, request_id, principal, payload, outcome='completed', status='terminal'):
        aid = uuid.uuid4().hex
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute(
                'INSERT INTO session_admissions (admission_id, request_id, principal_id, target_session_id, '
                'lineage_json, payload_json, payload_digest, intent, status, outcome, owner_epoch, generation) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                (aid, request_id, principal, WORKER, '{}', json.dumps(payload), 'digest', 'queue', status,
                 outcome, 1, 1))
        return aid

    def desktop(self, text, *, outcome='completed', active=1):
        request = str(uuid.uuid4())
        payload = {'text': text, 'cli_turn_v1': {'clarify_batch': True},
                   'surface_v1': {'client': {'kind': 'desktop', 'name': 'hermes-desktop'}}}
        aid = self.admit(request, OWNER_SID, payload, outcome=outcome)
        return self.message('user', text, aid=aid, meta={'submission_id': request}, active=active), aid

    def crosstalk(self, text):
        request = json.dumps(['plugin', 'crosstalk', uuid.uuid4().hex])
        aid = self.admit(request, 'automation:agent:crosstalk', {'local_automation_v1': {'text': text}})
        return self.message('user', text, aid=aid, meta={'submission_id': request})

    def scripted(self, text):
        request = str(uuid.uuid4())
        aid = self.admit(request, OWNER_SID, {'text': text})
        return self.message('user', text, aid=aid, meta={'submission_id': request})

    def steer(self, text):
        return self.message('user', text, kind='steer')

    # --- helpers ----------------------------------------------------------------------------------

    def apply(self, **kwargs):
        return owner_controls.apply_owner_inputs(self.root, self.home, self.ledger_dir, **kwargs)

    def run_state(self):
        return objectives.load(self.root)['run']

    def held(self):
        """Prime the cursor past history, then hold the desk through the owner's chat."""
        self.apply()
        self.desktop('stop')
        self.assertEqual([r['action'] for r in self.apply()['applied']], ['stop'])
        self.assertTrue(self.run_state()['owner_hold'])

    def ledger(self):
        return json.loads((self.ledger_dir / 'controls.json').read_text())


class ChatControls(OwnerControlsBase):
    def test_first_run_sets_the_cursor_and_never_applies_history(self):
        result = self.apply()
        self.assertEqual(result['applied'], [])
        self.assertFalse(self.run_state()['owner_hold'])
        self.assertEqual(self.ledger()['cursors'][WORKER], 2)

    def test_a_start_interrupted_before_the_desk_is_released_completes_on_the_next_pass(self):
        from unittest.mock import patch
        self.held()
        self.desktop('start')
        with patch.object(owner_controls.objectives, 'owner_release', side_effect=OSError('crash')):
            with self.assertRaises(OSError):
                self.apply()
        self.assertTrue(self.run_state()['owner_hold'])
        self.assertTrue(self.ledger()['stopped'], 'fails closed while the start is pending')
        self.assertIn('pending_start', self.ledger())
        result = self.apply()
        self.assertTrue(result['applied'][0]['recovered'])
        run = self.run_state()
        self.assertEqual((run['enabled'], run['owner_hold']), (True, False))
        self.assertFalse(self.ledger()['stopped'])
        self.assertNotIn('pending_start', self.ledger())
        self.assertEqual(self.apply()['applied'], [])  # applied once, no new STOP adopted
        self.assertFalse(self.run_state()['owner_hold'])

    def test_a_newer_stop_after_a_crashed_start_wins_over_the_pending_start(self):
        from unittest.mock import patch
        self.held()
        self.desktop('start')
        with patch.object(owner_controls.objectives, 'owner_release', side_effect=OSError('crash')):
            with self.assertRaises(OSError):
                self.apply()
        self.assertIn('pending_start', self.ledger())
        owner_controls.objectives.stop(self.root, 'new owner STOP after start crash')
        result = self.apply()
        self.assertEqual(result['applied'], [])
        self.assertIn('superseded', result['refused'][0]['reason'])
        run = self.run_state()
        self.assertEqual((run['enabled'], run['owner_hold']), (False, True))
        self.assertTrue(self.ledger()['stopped'])
        self.assertNotIn('pending_start', self.ledger())
        self.assertEqual(self.apply()['applied'], [])  # the old start is never replayed
        self.assertTrue(self.run_state()['owner_hold'])

    def test_a_stop_landing_right_after_the_pending_start_is_saved_is_never_cleared(self):
        from unittest.mock import patch
        self.held()
        self.desktop('start')
        real_save, fired = owner_controls.save_ledger, []

        def save_then_stop(ledger_dir, data):
            real_save(ledger_dir, data)
            if 'pending_start' in data and not fired:
                fired.append(True)
                owner_controls.objectives.stop(self.root, 'owner STOP racing the start')

        with patch.object(owner_controls, 'save_ledger', side_effect=save_then_stop):
            result = self.apply()
        self.assertTrue(fired)
        self.assertEqual(result['applied'], [])
        self.assertIn('superseded', result['refused'][-1]['reason'])
        run = self.run_state()
        self.assertEqual((run['enabled'], run['owner_hold']), (False, True))
        self.assertTrue(self.ledger()['stopped'])
        self.assertNotIn('pending_start', self.ledger())
        self.assertEqual(self.apply()['applied'], [])
        self.assertTrue(self.run_state()['owner_hold'])

    def test_a_stop_given_after_the_start_was_typed_wins_wherever_it_lands(self):
        from unittest.mock import patch
        self.held()
        self.desktop('start')
        real_events = owner_controls.chat_events

        def read_then_stop(*args, **kwargs):
            events = real_events(*args, **kwargs)
            owner_controls.objectives.stop(self.root, 'owner STOP after the start was read')
            return events

        with patch.object(owner_controls, 'chat_events', side_effect=read_then_stop):
            result = self.apply()
        self.assertEqual(result['applied'], [])
        self.assertIn('superseded', result['refused'][-1]['reason'])
        run = self.run_state()
        self.assertEqual((run['enabled'], run['owner_hold']), (False, True))
        self.assertTrue(self.ledger()['stopped'])
        self.desktop('start')  # a start typed after that STOP releases it
        result = self.apply()
        self.assertEqual([r['action'] for r in result['applied']], ['start'])
        self.assertFalse(self.run_state()['owner_hold'])

    def test_an_older_stop_never_replaces_a_newer_one_so_an_older_start_cannot_release_it(self):
        from unittest.mock import patch
        self.apply()  # first sight: cursor set
        self.desktop('stop')
        self.desktop('start')
        real_events = owner_controls.chat_events

        def read_then_stop(*args, **kwargs):
            events = real_events(*args, **kwargs)
            owner_controls.objectives.stop(self.root, 'newer local STOP after the chat was read')
            return events

        with patch.object(owner_controls, 'chat_events', side_effect=read_then_stop):
            result = self.apply()
        run = self.run_state()
        self.assertEqual((run['enabled'], run['owner_hold']), (False, True))
        self.assertEqual(run['reason'], 'newer local STOP after the chat was read')
        self.assertTrue(self.ledger()['stopped'])
        self.assertIn('superseded', result['refused'][-1]['reason'])

    def test_a_stop_interrupted_before_the_desk_changes_is_reasserted(self):
        from unittest.mock import patch
        self.apply()
        self.desktop('stop')
        with patch.object(owner_controls.objectives, 'stop', side_effect=OSError('crash')):
            with self.assertRaises(OSError):
                self.apply()
        self.assertTrue(self.ledger()['stopped'])
        self.assertTrue(self.apply()['reasserted'])
        self.assertTrue(self.run_state()['owner_hold'])

    def test_desktop_start_releases_the_hold_with_a_receipt(self):
        self.held()
        mid, aid = self.desktop('  START \n')
        applied = self.apply()['applied']
        self.assertEqual(len(applied), 1)
        run = self.run_state()
        self.assertTrue(run['enabled'])
        self.assertFalse(run['owner_hold'])
        self.assertEqual(run['set_by'], 'owner:hermes-desktop:worker-chat')
        receipt = run['owner_input']
        self.assertEqual((receipt['channel'], receipt['session_id'], receipt['admission_id'], receipt['message_id']),
                         ('hermes-desktop:worker-chat', WORKER, aid, mid))
        for key in ('request_id', 'seq', 'typed_at', 'applied_at'):
            self.assertIsNotNone(receipt[key])
        self.assertFalse(self.ledger()['stopped'])

    def test_relayed_and_near_miss_inputs_cannot_start(self):
        self.held()
        self.crosstalk('start')
        self.scripted('start')
        self.steer('start')
        self.desktop('Start please')
        self.desktop('start', outcome='rejected')
        self.desktop('start', active=0)
        result = self.apply()
        self.assertEqual(result['applied'], [])
        self.assertEqual(len(result['refused']), 5, result['refused'])  # the near miss is not a command
        run = self.run_state()
        self.assertTrue(run['owner_hold'])
        self.assertFalse(run['enabled'])
        self.assertTrue(self.ledger()['stopped'])

    def test_stop_is_accepted_from_a_steer_row(self):
        self.apply()
        self.steer('Stop')
        applied = self.apply()['applied']
        self.assertEqual([r['action'] for r in applied], ['stop'])
        self.assertIsNone(applied[0]['admission_id'])
        self.assertTrue(self.run_state()['owner_hold'])

    def test_wrapped_steer_stop_is_accepted_but_wrapped_start_and_other_kinds_are_not(self):
        wrap = '[OUT-OF-BAND USER MESSAGE - typed while you were working]\n{}\n[/OUT-OF-BAND USER MESSAGE]'
        self.apply()
        self.message('user', wrap.format('stop'), kind=None)  # not a steer row: never unwrapped
        self.steer(wrap.format('stop please'))
        self.assertEqual(self.apply()['applied'], [])
        self.assertFalse(self.run_state()['owner_hold'])
        self.steer(wrap.format(' Stop '))
        self.assertEqual([r['action'] for r in self.apply()['applied']], ['stop'])
        self.assertTrue(self.run_state()['owner_hold'])
        self.steer(wrap.format('start'))
        self.assertEqual(self.apply()['applied'], [])
        self.assertTrue(self.run_state()['owner_hold'])

    def test_stop_from_a_letter_or_script_is_not_an_owner_input(self):
        self.apply()
        self.crosstalk('stop')
        self.scripted('stop')
        self.assertEqual(self.apply()['applied'], [])
        self.assertFalse(self.run_state()['owner_hold'])

    def test_an_admission_is_never_applied_twice(self):
        self.held()
        self.desktop('start')
        self.assertEqual(len(self.apply()['applied']), 1)
        objectives.stop(self.root, 'operator stop after the start')
        ledger = self.ledger()
        ledger['cursors'][WORKER] = 0  # even a rewound cursor cannot replay an applied admission
        (self.ledger_dir / 'controls.json').write_text(json.dumps(ledger))
        self.assertEqual(self.apply()['applied'], [])
        self.assertTrue(self.run_state()['owner_hold'])

    def test_stop_then_start_in_one_batch_apply_in_seq_order(self):
        self.held()
        self.desktop('start')
        self.desktop('stop')
        self.assertEqual([r['action'] for r in self.apply()['applied']], ['start', 'stop'])
        self.assertTrue(self.run_state()['owner_hold'])
        self.desktop('stop')
        self.desktop('start')
        self.assertEqual([r['action'] for r in self.apply()['applied']], ['stop', 'start'])
        self.assertTrue(self.run_state()['enabled'])

    def test_start_without_a_hold_is_refused(self):
        self.apply()
        self.desktop('start')
        result = self.apply()
        self.assertEqual(result['applied'], [])
        self.assertEqual(result['refused'][0]['reason'], 'no owner hold in force')
        self.assertFalse(self.run_state()['enabled'])

    def test_hand_edited_desk_cannot_release_a_stop(self):
        self.held()
        record = self.root / 'current-objectives.json'
        data = json.loads(record.read_text())
        data['run'] = {'enabled': True, 'owner_hold': False, 'set_by': 'hand-edit', 'reason': 'carry on'}
        record.write_text(json.dumps(data))
        directory = self.root / '.monitor'
        directory.mkdir(exist_ok=True)
        self.assertFalse(monitor.controls_open(self.root, directory, self.ledger_dir))
        self.assertTrue(self.apply()['reasserted'])
        run = self.run_state()
        self.assertTrue(run['owner_hold'])
        self.assertEqual(run['set_by'], 'owner:hermes-desktop:worker-chat')

    def test_a_local_operator_stop_is_adopted_by_the_ledger(self):
        self.apply()
        objectives.stop(self.root, 'operator stop')
        self.apply()
        self.assertTrue(self.ledger()['stopped'])

    def test_unreadable_ledger_fails_closed(self):
        self.apply()
        (self.ledger_dir / 'controls.json').write_text('{not json')
        self.assertTrue(owner_controls.ledger_stopped(self.root, self.ledger_dir))
        self.assertFalse(owner_controls.apply_safely(self.root, self.home, self.ledger_dir)['ok'])

    def test_ledger_inside_the_desk_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'inside the desk'):
            owner_controls.apply_owner_inputs(self.root, self.home, self.root / 'ledger')


class VisualizerControls(OwnerControlsBase):
    def setUp(self):
        super().setUp()
        self.key = owner_controls.default_key_path(self.root)
        owner_controls.init_owner_key(self.root, self.home)
        self.apply()
        self.folder = self.root / '.monitor' / 'owner-controls'

    def test_signed_stop_and_start_apply_and_file_moves_to_processed(self):
        path = owner_controls.sign_control(self.root, 'stop', self.home)
        applied = self.apply()['applied']
        self.assertEqual([(r['action'], r['channel']) for r in applied], [('stop', 'visualizer')])
        self.assertTrue((self.folder / 'processed' / path.name).exists())
        self.assertFalse(path.exists())
        owner_controls.sign_control(self.root, 'start', self.home)
        self.apply()
        run = self.run_state()
        self.assertTrue(run['enabled'])
        self.assertEqual(run['set_by'], 'owner:visualizer')

    def reject(self, path, reason):
        result = self.apply()
        self.assertEqual(result['applied'], [])
        self.assertEqual(result['refused'][0]['reason'], reason)
        self.assertTrue((self.folder / 'rejected' / path.name).exists())
        self.assertIn(reason, (self.folder / 'rejected' / f'{path.name}.reason').read_text())

    def test_signed_stop_survives_missing_database_and_old_chat_start_on_recovery(self):
        self.desktop('start')  # not yet read; predates the independent signed STOP
        before = dict(self.ledger()['cursors'])
        signed = owner_controls.sign_control(self.root, 'stop', self.home)
        backup = self.db.with_suffix('.offline')
        self.db.rename(backup)
        try:
            result = owner_controls.apply_safely(self.root, self.home, self.ledger_dir)
            self.assertFalse(result['ok'])  # no other admission during the outage
            self.assertEqual([r['action'] for r in result['applied']], ['stop'])
            self.assertTrue(self.ledger()['stopped'])
            self.assertTrue(self.run_state()['owner_hold'])
            self.assertEqual(self.ledger()['cursors'], before)
            self.assertTrue((self.folder / 'processed' / signed.name).is_file())
            start = owner_controls.sign_control(self.root, 'start', self.home)
            self.assertFalse(owner_controls.apply_safely(self.root, self.home, self.ledger_dir)['ok'])
            self.assertTrue((self.folder / 'rejected' / start.name).is_file())
        finally:
            backup.rename(self.db)
        self.assertFalse(self.apply()['applied'])
        self.assertTrue(self.run_state()['owner_hold'])
        self.desktop('start')  # a genuinely new command can now release it
        self.assertEqual([r['action'] for r in self.apply()['applied']], ['start'])

    def test_unreadable_store_with_bad_signature_and_wrong_desk_cannot_stop(self):
        for change in ({'mac': '0' * 64}, {'desk_id': '0' * 32}):
            path = owner_controls.sign_control(self.root, 'stop', self.home)
            data = json.loads(path.read_text())
            path.write_text(json.dumps(dict(data, **change)))
            with patch.object(owner_controls, 'read_rows', side_effect=RuntimeError('unreadable')):
                result = owner_controls.apply_safely(self.root, self.home, self.ledger_dir)
            self.assertFalse(result['ok'])
            self.assertFalse(self.run_state()['owner_hold'])
            self.assertFalse(result['applied'])
            self.assertTrue((self.folder / 'rejected' / path.name).is_file())

    def test_ill_formed_commands_do_not_hide_a_valid_stop_in_same_batch(self):
        for change in ({'mac': chr(233)}, {'issued_at': 10**350}):
            path = owner_controls.sign_control(self.root, 'stop', self.home)
            path.write_text(json.dumps(dict(json.loads(path.read_text()), **change)))
        stop = owner_controls.sign_control(self.root, 'stop', self.home)
        result = self.apply()
        self.assertEqual([r['action'] for r in result['applied']], ['stop'])
        self.assertEqual(len(result['refused']), 2)
        self.assertTrue(self.run_state()['owner_hold'])
        self.assertTrue((self.folder / 'processed' / stop.name).is_file())

    def test_pending_start_does_not_transiently_release_before_already_waiting_stop(self):
        self.held()
        self.desktop('start')
        with patch.object(owner_controls.objectives, 'owner_release', side_effect=OSError('crash')):
            with self.assertRaises(OSError):
                self.apply()
        owner_controls.sign_control(self.root, 'stop', self.home)
        with patch.object(owner_controls.objectives, 'owner_release', side_effect=AssertionError('released')):
            summary = self.apply()
        self.assertEqual([r['action'] for r in summary['applied']], ['stop'])
        self.assertTrue(self.run_state()['owner_hold'])
        self.assertNotIn('pending_start', self.ledger())

    def test_no_partial_file_and_no_clobber_during_publication(self):
        # deterministic collision with an existing filename, and a poll while the scratch is open
        self.folder.mkdir(parents=True, exist_ok=True)
        collision = self.folder / ('%020d.json' % 7)
        real_fsync = os.fsync
        opened = []
        def observe_before_publish(fd):
            real_fsync(fd)
            opened.extend(p.name for p in self.folder.glob('*.json'))
        with patch.object(owner_controls.os, 'fsync', side_effect=observe_before_publish):
            owner_controls.sign_control(self.root, 'stop', self.home)
        self.assertEqual(opened, [])
        collision.write_bytes(b'an earlier control')
        with patch.object(owner_controls.secrets, 'randbits', side_effect=[7, 8]):
            target = owner_controls.sign_control(self.root, 'stop', self.home)
        self.assertNotEqual(target, collision)
        self.assertEqual(collision.read_bytes(), b'an earlier control')
        self.assertEqual(json.loads(target.read_text())['action'], 'stop')

    def test_stop_applies_while_gateway_waits_without_cancelling_admitted_work(self):
        async def exercise():
            async def held_gateway():
                owner_controls.sign_control(self.root, 'stop', self.home)
                self.assertTrue(monitor.control_file_waiting(self.root / '.monitor'))
                self.assertFalse(monitor.controls_open(self.root, self.root / '.monitor'))
                for _ in range(100):
                    await asyncio.sleep(.01)
                    if self.run_state()['owner_hold']:
                        return 'already-admitted work completed'
                self.fail('slow gateway operation masked the pending signed STOP')
            return await monitor.await_with_owner_controls(held_gateway(), self.root, self.home)
        with patch.object(monitor, 'OWNER_POLL_SECONDS', .02):
            self.assertEqual(asyncio.run(exercise()), 'already-admitted work completed')
        self.assertTrue(self.ledger()['stopped'])

    def test_bad_signature_is_rejected(self):
        path = owner_controls.sign_control(self.root, 'start', self.home)
        data = json.loads(path.read_text())
        data['action'] = 'stop'
        path.write_text(json.dumps(data))
        self.reject(path, 'bad signature')
        self.assertFalse(self.run_state()['owner_hold'])

    def test_only_a_stale_start_is_rejected(self):
        path = owner_controls.sign_control(self.root, 'start', self.home, now=time.time() - 301)
        self.reject(path, 'stale control')

    def test_signed_stop_waiting_through_a_weekend_applies_on_recovery(self):
        path = owner_controls.sign_control(self.root, 'stop', self.home, now=time.time() - 3 * 86400)
        self.assertEqual(self.apply()['applied'][0]['action'], 'stop')
        self.assertTrue((self.folder / 'processed' / path.name).exists())
        self.assertTrue(self.ledger()['stopped'])
        self.assertTrue(self.run_state()['owner_hold'])

    def test_delayed_stop_cannot_override_a_newer_applied_start(self):
        stale = owner_controls.sign_control(self.root, 'stop', self.home, now=time.time() - 3 * 86400)
        content = stale.read_bytes()
        stale.unlink()
        owner_controls.sign_control(self.root, 'stop', self.home)
        self.apply()
        owner_controls.sign_control(self.root, 'start', self.home)
        self.apply()
        stale.write_bytes(content)
        self.reject(stale, 'superseded: a newer owner start was already applied')
        self.assertTrue(self.run_state()['enabled'])

    def test_delayed_stop_cannot_override_a_newer_start_recovered_in_the_same_pass(self):
        self.held()
        self.desktop('start')
        with patch.object(owner_controls.objectives, 'owner_release', side_effect=OSError('crash')):
            with self.assertRaises(OSError):
                self.apply()
        stale = owner_controls.sign_control(self.root, 'stop', self.home, now=time.time() - 3 * 86400)
        summary = self.apply()
        self.assertEqual([r['action'] for r in summary['applied']], ['start'])
        self.assertTrue((self.folder / 'rejected' / stale.name).exists())
        self.assertTrue(self.run_state()['enabled'])

    def test_replayed_control_is_rejected(self):
        path = owner_controls.sign_control(self.root, 'stop', self.home)
        copy = path.read_bytes()
        self.apply()
        owner_controls.sign_control(self.root, 'start', self.home)
        self.apply()
        self.assertTrue(self.run_state()['enabled'])
        replay = self.folder / f'{time.time_ns()}.json'
        replay.write_bytes(copy)
        self.reject(replay, 'replayed control')
        self.assertTrue(self.run_state()['enabled'])

    def test_key_path_inside_the_desk_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'inside the desk'):
            owner_controls.init_owner_key(self.root, self.home, self.root / 'owner.key')
        with self.assertRaisesRegex(ValueError, 'inside the Hermes home'):
            owner_controls.init_owner_key(self.root, self.home, self.home / 'owner.key')
        repo = self.owner_home.parent / 'repo'
        (repo / '.git').mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'Git work tree'):
            owner_controls.init_owner_key(self.root, self.home, repo / 'owner.key')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            owner_controls.init_owner_key(self.root, self.home)

    def test_a_key_copied_into_the_desk_cannot_sign(self):
        inside = self.root / 'copied.key'
        inside.write_bytes(self.key.read_bytes())
        with self.assertRaisesRegex(ValueError, 'inside the desk'):
            owner_controls.sign_control(self.root, 'stop', self.home, key_path=inside)


class HeldMonitor(OwnerControlsBase):
    def test_resume_still_refuses_while_held(self):
        self.held()
        with self.assertRaisesRegex(ValueError, 'owner hold'):
            objectives.resume(self.root, 'carry on', None, 'owner said go')

    def watch_cycle(self):
        """One real watch-loop cycle against a Worker whose turn just ended: a wake is eligible if open."""
        gateway = FakeGateway()
        stop_flag = self.root / '.monitor' / 'stop.flag'
        stop_flag.unlink(missing_ok=True)
        original = monitor.run_once

        async def opened(_profile=None):
            return gateway

        async def run_once(*args, **kwargs):
            try:
                return await original(*args, **kwargs)
            finally:
                stop_flag.touch()  # one cycle only; set after the admission boundary has been checked

        with patch.object(monitor.Gateway, 'open', side_effect=opened), \
                patch.object(monitor, 'run_once', side_effect=run_once), \
                patch.object(monitor, 'turn_end', return_value=('completed', 'adm-9')):
            code = asyncio.run(monitor.watch_locked(self.root, monitor.dir_state(self.root), 'worker', self.home))
        self.assertEqual(code, 0)
        return [c for c in gateway.calls if c[0] == 'prompt.submit']

    def test_a_held_desk_makes_the_watch_loop_submit_nothing(self):
        self.held()
        record = self.root / 'current-objectives.json'
        data = json.loads(record.read_text())
        data['run'] = {'enabled': True, 'owner_hold': False, 'set_by': 'hand-edit', 'reason': 'go'}
        data['current_task'] = {'id': 't1', 'state': 'open'}
        record.write_text(json.dumps(data))
        self.assertEqual(self.watch_cycle(), [])
        self.assertTrue(self.run_state()['owner_hold'])
        # Control: the owner's own Desktop start opens the same desk and the same cycle wakes the Worker.
        self.desktop('start')
        submits = self.watch_cycle()
        self.assertEqual(len(submits), 1)
        self.assertEqual(self.run_state()['set_by'], 'owner:hermes-desktop:worker-chat')


if __name__ == '__main__':
    unittest.main()
