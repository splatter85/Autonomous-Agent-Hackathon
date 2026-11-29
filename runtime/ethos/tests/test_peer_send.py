import asyncio
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import peer_send  # noqa: E402
from test_monitor import FakeGateway  # noqa: E402

WORKER, DIRECTOR, CONTINUITY, INTAKE = ('local-' + c * 64 for c in 'abcd')


class PeerSendTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve())
        self.addCleanup(scratch.cleanup)
        base = Path(scratch.name)
        self.root, self.home, owner = base / 'desk', base / 'home', base / 'owner'
        for d in (self.root / 'output', self.root / 'roles/director', self.root / 'roles/continuity', self.home, owner):
            d.mkdir(parents=True)
        env = patch.dict(os.environ, {'ETHOS_OWNER_HOME': str(owner)})  # never the real owner folder
        env.start()
        self.addCleanup(env.stop)
        self.ledger = owner / 'desk' / 'controls.json'
        roles = {'worker': WORKER, 'director': DIRECTOR, 'continuity': CONTINUITY}
        bindings = {r: {'session_id': s, 'profile': 'default', 'route': f'agent:default:local:dm:{s}'}
                    for r, s in roles.items()}
        bindings['intake'] = {'session_id': INTAKE, 'profile': 'agentware-v15-work-intake',
                              'route': f'agent:agentware-v15-work-intake:local:dm:{INTAKE}'}
        (self.root / 'role-bindings.json').write_text(json.dumps({'schema': 'ethos.role-bindings.v1', 'roles': bindings}))
        self.desk(True)
        self.text = self.root / 'output/ask-director.md'
        self.text.write_text('Which reading of the slip should the report use?\n')
        with closing(sqlite3.connect(self.home / 'state.db')) as conn, conn:
            conn.execute('CREATE TABLE session_admissions (seq INTEGER PRIMARY KEY, admission_id TEXT, '
                         'request_id TEXT, target_session_id TEXT, status TEXT, outcome TEXT, generation INTEGER)')
        self.opened = []

    def desk(self, enabled, hold=False):
        (self.root / 'current-objectives.json').write_text(json.dumps({
            'schema': 'ethos.current-objectives.v1', 'run': {'enabled': enabled, 'owner_hold': hold}}))

    def send(self, gw=None, *, sid=WORKER, to='director', text=None, op='w-ask-1'):
        gw = gw or FakeGateway(admission_id='a' * 32)

        async def open_gateway(profile):
            self.opened.append(profile)
            return gw
        result = asyncio.run(peer_send.send(self.root, from_session=sid, to=to, text_file=str(text or self.text),
                                            operation=op, open_gateway=open_gateway))
        return gw, result

    def receipt(self, op='w-ask-1'):
        return json.loads((self.root / '.peer-sends' / f'{op}.json').read_text())

    def test_sends_once_verbatim_under_a_fixed_header_and_never_again(self):
        gw, result = self.send()
        self.assertEqual(result['state'], 'sent')
        (method, params), = gw.submits
        self.assertEqual(params['session_id'], DIRECTOR)
        self.assertEqual(params['text'], '[ETHOS peer message from the worker]\n' + self.text.read_bytes().decode())
        self.assertEqual(params['input_id'], self.receipt()['input_id'])
        self.assertEqual(self.receipt()['admission_id'], 'a' * 32)
        gw2, again = self.send()
        self.assertEqual((again['state'], gw2.submits, len(self.opened)), ('sent', [], 1))

    def test_director_answers_from_its_own_folder_relative_path(self):
        (self.root / 'roles/director/reply.md').write_text('Use the dock count.')
        gw, result = self.send(sid=DIRECTOR, to='worker', text='roles/director/reply.md', op='d-reply-1')
        self.assertEqual(result['state'], 'sent')
        self.assertTrue(gw.submits[0][1]['text'].startswith('[ETHOS peer message from the director]\n'))

    def test_refused_under_owner_stop_but_not_under_an_idle_pause(self):
        self.desk(False, hold=True)
        with self.assertRaisesRegex(peer_send.Refused, 'STOP'):
            self.send()
        self.desk(True)
        self.ledger.parent.mkdir()
        desk = os.path.normcase(os.path.abspath(str(self.root.resolve())))
        self.ledger.write_text(json.dumps({'schema': 'ethos.owner-controls.v1', 'stopped': True, 'cursors': {},
                                           'applied': [], 'nonces': {}, 'desk_root': desk}))
        with self.assertRaisesRegex(peer_send.Refused, 'STOP'):
            self.send()
        self.assertEqual(self.opened, [])
        self.ledger.unlink()
        self.desk(False, hold=False)
        self.assertEqual(self.send()[1]['state'], 'sent')

    def test_unknown_sender_self_and_intake_are_refused(self):
        for sid, to in (('local-' + 'e' * 64, 'director'), (INTAKE, 'worker'), (WORKER, 'worker')):
            with self.assertRaises(peer_send.Refused):
                self.send(sid=sid, to=to)
        with self.assertRaises(peer_send.Refused):
            self.send(to='intake')
        self.assertEqual(self.opened, [])

    def test_text_must_be_small_and_in_the_senders_own_area(self):
        big = self.root / 'output/big.md'
        big.write_bytes(b'x' * (peer_send.MAX_TEXT + 1))
        with self.assertRaisesRegex(peer_send.Refused, 'over'):
            self.send(text=big)
        for sid, path in ((DIRECTOR, self.text), (WORKER, self.root / 'role-bindings.json'),
                          (WORKER, self.root / 'roles/director/x.md')):
            with self.assertRaises((peer_send.Refused, OSError)):
                self.send(sid=sid, to='continuity', text=path)
        self.assertEqual(self.opened, [])

    def test_lost_reply_stays_uncertain_and_is_never_resent(self):
        class Lost(FakeGateway):
            async def rpc(self, method, **params):
                result, error = await super().rpc(method, **params)
                if method == 'prompt.submit':
                    raise ConnectionError('reply lost after sending')
                return result, error

        gw, first = self.send(Lost())
        self.assertEqual((first['state'], len(gw.submits)), ('uncertain', 1))
        gw2, second = self.send()
        self.assertEqual((second['state'], gw2.submits), ('uncertain', []))
        self.assertEqual(peer_send.check(self.root, 'w-ask-1', self.home)['state'], 'uncertain')
        with closing(sqlite3.connect(self.home / 'state.db')) as conn, conn:  # the input did land
            conn.execute('INSERT INTO session_admissions VALUES (NULL, ?, ?, ?, ?, ?, ?)',
                         ('b' * 32, first['input_id'], DIRECTOR, 'started', None, 3))
        checked = peer_send.check(self.root, 'w-ask-1', self.home)
        self.assertEqual((checked['state'], checked['admission_id']), ('sent', 'b' * 32))

    def test_refusal_before_admission_or_busy_target_may_be_tried_again(self):
        class Busy(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'prompt.submit':
                    self.calls.append((method, params))
                    return None, {'code': 4001, 'message': 'session_busy'}
                return await super().rpc(method, **params)

        gw, first = self.send(Busy())
        self.assertEqual((first['state'], len(gw.submits)), ('refused', 1))
        gw, queued = self.send(FakeGateway(pending=[{'admission_id': 'c' * 32}]))
        self.assertEqual((queued['state'], gw.submits), ('refused', []))
        gw, third = self.send()
        self.assertEqual((third['state'], third['attempt']), ('sent', 3))
        self.assertNotEqual(first['input_id'], third['input_id'])

    def test_other_gateway_errors_are_uncertain_and_an_id_is_one_message(self):
        class Storage(FakeGateway):
            async def rpc(self, method, **params):
                if method == 'prompt.submit':
                    self.calls.append((method, params))
                    return None, {'code': 5001, 'message': 'storage_unavailable'}
                return await super().rpc(method, **params)

        self.assertEqual(self.send(Storage())[1]['state'], 'uncertain')
        self.text.write_text('A different question.')
        with self.assertRaisesRegex(peer_send.Refused, 'different message'):
            self.send()

    def test_command_line_check(self):
        self.send()
        with patch('builtins.print'), patch('sys.stderr'):
            self.assertEqual(peer_send.main(['--root', str(self.root), '--check', 'w-ask-1',
                                             '--hermes-home', str(self.home)]), 0)
            with self.assertRaises(SystemExit):
                peer_send.main(['--root', str(self.root), '--check', 'w-ask-1', '--to', 'director'])
            self.assertEqual(peer_send.main(['--root', str(self.root), '--check', '../x']), 2)


if __name__ == '__main__':
    unittest.main()
