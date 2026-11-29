import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PLUGIN = ROOT / 'plugins/ethos-role-scope/__init__.py'
spec = importlib.util.spec_from_file_location('role_scope_fixture', PLUGIN)
plugin = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = plugin
spec.loader.exec_module(plugin)

WORKER = 'local-' + 'b' * 64
DIRECTOR = 'local-' + 'c' * 64
CONTINUITY = 'local-' + 'd' * 64
OTHER = 'local-' + 'e' * 64  # the Builder or any other chat in the shared profile
SESSIONS = {WORKER: 'worker', DIRECTOR: 'director', CONTINUITY: 'continuity'}


class Ctx:
    def __init__(self, settings):
        self.settings, self.hooks = settings, []

    def get_config(self, key, default=None):
        return self.settings.get(key, default)

    def register_hook(self, name, callback):
        self.hooks.append((name, callback))


class RoleScopeTest(unittest.TestCase):
    def setUp(self):
        base = Path((os.environ.get('TMPDIR') or tempfile.gettempdir())).resolve()
        self.assertFalse(base.is_relative_to(ROOT.parents[1]))
        temp = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'desk'
        owner = Path(temp.name) / 'owner'  # never the real owner folder
        owner.mkdir()
        env = patch.dict(os.environ, {'ETHOS_OWNER_HOME': str(owner)})
        env.start()
        self.addCleanup(env.stop)
        self.ledger = owner / self.root.name / 'controls.json'
        for name in ('inbox/000001', 'originals/000002', 'work-orders/000001', 'sender-records', 'records/PO-1',
                     'output', 'review-pile', 'roles/director', 'roles/continuity', 'roles/intake',
                     'operator/receiving', 'desk-drop', '.monitor'):
            (self.root / name).mkdir(parents=True)
        for name in ('inbox/000001/ticket.md', 'originals/000002/ticket.md', 'work-orders/000001/order.md',
                     'sender-records/000001.json', 'records/PO-1/purchase-order.csv', 'review-pile/old.md',
                     'roles/director/AGENTS.md', 'operator/LESSONS.md', 'role-bindings.json', 'AGENTS.md',
                     'operator/receiving/ledger.py', 'operator/receiving/reconcile.py',
                     'operator/receiving/reply.py', 'desk-drop/x.md', '.monitor/state.json'):
            (self.root / name).write_text('synthetic\n')
        self.state(True)
        self.gate = plugin.RoleScope(self.root, ROOT, SESSIONS)

    def state(self, enabled, owner_hold=False):
        (self.root / 'current-objectives.json').write_text(json.dumps({
            'schema': 'ethos.current-objectives.v1', 'run': {'enabled': enabled, 'owner_hold': owner_hold}}))

    def call(self, tool, path=None, *, sid=WORKER, conversation='', **args):
        if path is not None:
            args['path'] = str(path if Path(path).is_absolute() else self.root / path)
        return self.gate(tool_name=tool, args=args, session_id=sid, conversation_id=conversation)

    def allowed(self, *a, **k):
        result = self.call(*a, **k)
        self.assertIsNone(result, (a, k, result))

    def blocked(self, *a, **k):
        result = self.call(*a, **k)
        self.assertEqual((result or {}).get('action'), 'block', (a, k))
        return result['message']

    def sh(self, line, *, sid=WORKER, **extra):
        return self.call('terminal', sid=sid, command=line, **extra)

    def cmd(self, script, rest):
        path = (ROOT / 'objectives.py') if script == 'objectives' else self.root / 'operator/receiving' / f'{script}.py'
        return f'python -B {path.as_posix()} --root {self.root.as_posix()} {rest}'

    # --- the shared profile --------------------------------------------------------------------

    def test_other_sessions_in_the_shared_profile_pass_through_untouched(self):
        for sid in (OTHER, '', 'local-unknown', 'ethos-disposable-compression-child'):
            self.assertIsNone(self.call('write_file', self.root / 'current-objectives.json', sid=sid, content='x'))
            self.assertIsNone(self.call('terminal', sid=sid, command='rm -rf / ; curl http://example.invalid'))
            self.assertIsNone(self.call('some_future_host_tool', sid=sid))
            self.assertIsNone(self.call('read_file', self.root / 'inbox/000001/ticket.md', sid=sid))
        self.state(True, owner_hold=True)  # STOP holds the roles, not the owner's other chats
        self.assertIsNone(self.call('write_file', self.root / 'output/x.md', sid=OTHER, content='x'))

    def test_compression_child_or_delegate_of_a_role_stays_guarded(self):
        child = '20261129_010203_abcdef'
        self.blocked('write_file', 'current-objectives.json', sid=child, conversation=WORKER, content='x')
        self.allowed('write_file', 'output/report.md', sid=child, conversation=WORKER, content='x')
        self.blocked('write_file', 'output/report.md', sid=child, conversation=DIRECTOR, content='x')

    # --- Worker --------------------------------------------------------------------------------

    def test_worker_reads_the_desk_but_not_raw_material_or_spool_state(self):
        for path in ('work-orders/000001/order.md', 'sender-records/000001.json', 'records/PO-1/purchase-order.csv',
                     'current-objectives.json', 'role-bindings.json', 'operator/LESSONS.md'):
            self.allowed('read_file', path)
        self.allowed('search_files', 'work-orders', pattern='Work requested', target='content')
        for path in ('inbox/000001/ticket.md', 'INBOX/000001/ticket.md', 'originals/000002/ticket.md',
                     'desk-drop/x.md', '.monitor/state.json', 'work-orders/../inbox/000001/ticket.md'):
            self.blocked('read_file', path)
        self.blocked('read_file', 'work-orders/000001/missing.md')
        self.blocked('read_file', 'C:/Windows/win.ini')
        relative = self.gate(tool_name='read_file', args={'path': 'work-orders/000001/order.md'}, session_id=WORKER)
        self.assertEqual(relative['action'], 'block')
        self.blocked('search_files', self.root, pattern='*', target='files')  # the root walks into inbox
        link = self.root / 'output/borrowed.md'
        os.link(self.root / 'inbox/000001/ticket.md', link)
        self.blocked('read_file', link)

    def test_worker_writes_only_output_and_new_review_notes(self):
        self.allowed('write_file', 'output/receiving-report-PO-1.md', content='report')
        self.allowed('write_file', 'output/replies/000001-body.txt', content='body')
        self.blocked('write_file', 'output/calendar/calendar.json', content='{}')  # invite.py owns it
        self.allowed('write_file', 'review-pile/worker-note.md', content='note')
        (self.root / 'output/report.md').write_text('old')
        self.allowed('patch', 'output/report.md', old_string='old', new_string='new')
        for path in ('current-objectives.json', 'role-bindings.json', 'sender-records/000002.json',
                     'inbox/000001/new.md', 'originals/000002/new.md', 'work-orders/000001/order.md',
                     'work-orders/000009/order.md', 'operator/LESSONS.md', 'operator/receiving/reply.py',
                     'AGENTS.md', 'review-pile/old.md', 'review-pile/sub/new.md', 'roles/director/notes.md',
                     'output/receiving-ledger.json', 'OUTPUT/Receiving-Ledger.json', 'output/replies/000001.eml',
                     'output/.hidden', 'output', 'output/../current-objectives.json', 'output/CON.txt',
                     'output/a.md:stream'):
            self.blocked('write_file', path, content='x')
        self.blocked('patch', 'review-pile/old.md', old_string='synthetic', new_string='x')
        self.blocked('patch', 'output/report.md', mode='patch', patch='*** Begin Patch')
        self.blocked('write_file', 'output/x.md', content=['not text'])
        self.blocked('write_file', 'output/x.md', content='x', cross_profile=True)
        # The sandbox SMTP endpoint reply.py and invite.py trust is written by setup only.
        for sid in (WORKER, DIRECTOR, CONTINUITY):
            self.blocked('write_file', 'mail.json', sid=sid, content='{"smtp_host": "127.0.0.1", "smtp_port": 25}')

    def test_unknown_and_unlisted_tools_are_refused_for_roles(self):
        for tool in ('delete_file', 'move_file', 'execute_code', 'memory', 'session_search', 'delegate_task',
                     'process', 'browser_navigate', 'send_message', 'cronjob', 'clarify', 'a_future_tool'):
            self.assertIn('allow-list', self.blocked(tool))
        for sid in (DIRECTOR, CONTINUITY):
            self.blocked('web_search', sid=sid, query='x')
        self.allowed('web_search', query='RFC 4180 CSV quoting')
        self.allowed('todo_list', todos=[])

    def test_worker_terminal_runs_only_the_reviewed_desk_commands(self):
        allowed = [
            self.cmd('objectives', 'status'),
            self.cmd('objectives', f'task --id T1 --order 000001 --state open'),
            self.cmd('objectives', "task --id T1 --close --evidence 'output/receiving-report-PO-1.md'"),
            self.cmd('objectives', f"pause --session {WORKER} --reason 'Waiting for the Director reply'"),
            self.cmd('objectives', f'peer-status director'),
            self.cmd('objectives', 'receipt director ' + 'a' * 32),
            self.cmd('ledger', 'register --order 000001 --slip work-orders/000001/packing-slip.csv --po PO-1 '
                               "--shipment SH-1 --route email --message-id '<m1@supplier.example>'"),
            self.cmd('ledger', 'show --order 000001'),
            self.cmd('reconcile', '--po PO-1 --purchase-order records/PO-1/purchase-order.csv --from-ledger '
                                  '--out output/receiving-report-PO-1.md'),
            self.cmd('reply', 'send --order 000001 --to sam@supplier.example.com --from-address r@desk.example.com '
                              '--smtp-host 127.0.0.1 --smtp-port 1025'),
            self.cmd('reply', 'send --order 000001 --to sam@supplier.example.com --smtp-host 127.0.0.1 '
                              '--smtp-port 1025 --dry-run'),
            self.cmd('reply', 'send --order 000001 --to sam@supplier.example.com'),  # endpoint from mail.json
            self.cmd('reply', 'check --order 000001 --mailpit http://127.0.0.1:8025'),
            self.cmd('reply', 'check --order 000001'),  # Mailpit address from DESK/mail.json
            'python -X utf8 -B "{}" --root "{}" status'.format(ROOT / 'objectives.py', self.root),
        ]
        for line in allowed:
            self.assertIsNone(self.sh(line), line)
        self.assertIsNone(self.sh(allowed[0], workdir=str(self.root), timeout=60))
        refused = [
            'rm -rf output', 'del current-objectives.json', 'python -c "print(1)"',
            allowed[0] + ' ; rm -rf x', allowed[0] + ' && echo x', allowed[0] + ' | tee x', allowed[0] + ' > x',
            allowed[0] + ' $(whoami)', allowed[0] + ' `whoami`', allowed[0] + ' "$HOME"', allowed[0] + ' *',
            allowed[0] + '\nrm x', 'PYTHONPATH=output ' + allowed[0], 'python -I ' + allowed[0][len('python -B '):],
            self.cmd('reply', "settle --order 000001 --not-sent --owner-confirmed --reference 'said so'"),
            self.cmd('objectives', "run --reason 'go'"),
            self.cmd('objectives', "init --mode rolling --objective 'x'"),
            self.cmd('objectives', f"pause --session {OTHER} --reason 'x'"),
            self.cmd('objectives', "pause --sess " + WORKER + " --reason 'x'"),  # argparse abbreviation
            self.cmd('objectives', 'task --id=T1'), self.cmd('objectives', 'status extra'),
            self.cmd('objectives', 'receipt director nothex'), self.cmd('objectives', 'peer-status builder'),
            self.cmd('objectives', 'status').replace(f'--root {self.root.as_posix()}', '--root C:/Windows'),
            self.cmd('objectives', 'status').replace(f'--root {self.root.as_posix()}', '--ro ' + self.root.as_posix()),
            # reply.py drafts the body itself: no body file of any kind is passed.
            self.cmd('reply', 'send --order 000001 --to a@b.example.com --from-address r@desk.example.com '
                              '--body-file output/replies/000001-body.txt --smtp-host 127.0.0.1 --smtp-port 1025'),
            self.cmd('reply', 'send --order 000001 --to a@b.example.com --from-address r@desk.example.com '
                              '--body-file inbox/000001/ticket.md --smtp-host 127.0.0.1 --smtp-port 1025'),
            self.cmd('ledger', 'show --order 000001 --order 000002'),
            f'python -B {(self.root / "output/ledger.py").as_posix()} --root {self.root.as_posix()} show --order 1',
            f'python -B operator/receiving/ledger.py --root {self.root.as_posix()} show --order 1',
            f'python -B /c/{self.root.as_posix()[3:]}/operator/receiving/ledger.py --root {self.root.as_posix()} show',
        ]
        for line in refused:
            self.assertEqual((self.sh(line) or {}).get('action'), 'block', line)
        for extra in ({'background': True}, {'pty': True}, {'workdir': str(self.root / 'output')}):
            self.assertEqual(self.sh(allowed[0], **extra)['action'], 'block', extra)

    def test_reconcile_and_ledger_path_options_are_checked_like_other_paths(self):
        base = '--po P --from-ledger '
        for rest in (
                base + '--purchase-order records/PO-1/purchase-order.csv --dock-count output/dock.csv --out output/ok.md',
                '--po P --purchase-order output/po.csv --dock-count output/dock.csv --slip S1=output/slip.csv '
                '--out output/report.md'):
            self.assertIsNone(self.sh(self.cmd('reconcile', rest)), rest)
        for rest in (
                base + '--purchase-order output/po.csv --dock-count output/dock.csv --out output/receiving-ledger.json',
                base + '--purchase-order output/po.csv --dock-count output/dock.csv --out output/replies/x.eml',
                base + '--purchase-order output/po.csv --dock-count output/dock.csv --out roles/director/x.md',
                base + '--purchase-order output/po.csv --dock-count output/dock.csv --out output/AGENTS.md',
                base + '--purchase-order output/po.csv --dock-count output/dock.csv --verify-report .monitor/r.md',
                base + '--purchase-order .monitor/x.csv --dock-count output/dock.csv',
                base + '--purchase-order output/po.csv --dock-count inbox/000001/ticket.md',
                '--po P --purchase-order output/po.csv --dock-count output/dock.csv --slip S1=originals/000002/t.md',
                '--po P --purchase-order output/po.csv --dock-count output/dock.csv --slip nopath'):
            self.assertEqual((self.sh(self.cmd('reconcile', rest)) or {}).get('action'), 'block', rest)
        self.assertEqual(self.sh(self.cmd('ledger', 'register --order 1 --slip inbox/000001/ticket.md --po P '
                                                    '--shipment S --route email'))['action'], 'block')

    def test_no_role_writes_claude_or_hermes_notes(self):
        for sid, folder in ((WORKER, 'output'), (DIRECTOR, 'roles/director')):
            for name in ('CLAUDE.md', 'claude.md', 'HERMES.md', 'hermes.MD'):
                self.blocked('write_file', f'{folder}/{name}', sid=sid, content='x')

    def test_terminal_timeout_is_a_small_whole_number(self):
        line = self.cmd('objectives', 'status')
        self.assertIsNone(self.sh(line, timeout=600))
        for bad in (601, 86400, 0, -1, 1.5, '60', True, [1]):
            self.assertEqual(self.sh(line, timeout=bad)['action'], 'block', bad)

    def test_whitespace_and_commas_in_a_read_or_search_path_are_refused(self):
        for tool in ('read_file', 'search_files'):
            for name in ('output/a b.md', 'output/a,b.md', 'output/ x', 'output/x\t'):
                self.assertIn('whitespace', self.blocked(tool, self.root / name))

    def test_worker_runs_the_calendar_skill_and_parks_but_never_writes_the_calendar(self):
        (self.root / 'operator/calendar').mkdir()
        (self.root / 'operator/calendar/invite.py').write_text('synthetic\n')
        (self.root / 'work-orders/000001/invite.ics').write_text('synthetic\n')
        script = (self.root / 'operator/calendar/invite.py').as_posix()
        base = f'python -B {script} --root {self.root.as_posix()}'
        for rest in ('inspect --order 000001 --expect-zone America/Chicago',
                     'inspect --order 000001 --invite work-orders/000001/invite.ics',
                     'book --order 000001 --expect-date 2026-12-10',
                     'ask --order 000001 --to a@x.test --from-address d@x.test --smtp-host 127.0.0.1 '
                     '--smtp-port 1025 --dry-run',
                     'ask --order 000001 --to a@x.test',  # SMTP endpoint from DESK/mail.json
                     'check-reply --order 000001 --mailpit http://127.0.0.1:8025',
                     'check-reply --order 000001'):  # Mailpit address from DESK/mail.json
            self.assertIsNone(self.sh(f'{base} {rest}'), rest)
        for rest in ('inspect --order 000001 --invite inbox/000001/ticket.md',
                     'book --order 000001 --calendar output/x.json', 'delete --order 000001'):
            self.assertEqual(self.sh(f'{base} {rest}')['action'], 'block', rest)
        for name in ('output/calendar/calendar.json', 'output/calendar/requests.json',
                     'output/Calendar/replies/000001.eml'):
            self.blocked('write_file', name, content='x')
        self.assertEqual(self.sh(f'python -B {script} --root {self.root.as_posix()} inspect --order 1',
                                 sid=DIRECTOR)['action'], 'block')
        objectives = (ROOT / 'objectives.py').as_posix()
        for sub in ('park', 'resume-parked'):
            self.assertIsNone(self.sh(f'python -B {objectives} --root {self.root.as_posix()} {sub} '
                                      f'--id task-1 --session {WORKER}'), sub)
            self.assertEqual(self.sh(f'python -B {objectives} --root {self.root.as_posix()} {sub} '
                                     f'--id task-1 --session {DIRECTOR}')['action'], 'block', sub)

    def test_a_desk_root_with_a_space_still_reads_and_runs(self):
        spaced = self.root.parent / 'My Desk, two'
        self.root.rename(spaced)
        self.root, self.gate = spaced, plugin.RoleScope(spaced, ROOT, SESSIONS)
        self.allowed('read_file', 'work-orders/000001/order.md')
        self.allowed('search_files', 'work-orders', pattern='Work requested', target='content')
        self.assertIn('whitespace', self.blocked('search_files', spaced / 'output inbox'))
        self.blocked('read_file', 'inbox/000001/ticket.md')
        script = (spaced / 'operator/receiving/ledger.py').as_posix()
        self.assertIsNone(self.sh(f'python -B "{script}" --root "{spaced.as_posix()}" current --po PO-1'))

    def peer(self, rest):
        return f'python -B {(ROOT / "peer_send.py").as_posix()} --root {self.root.as_posix()} {rest}'

    def test_each_role_may_use_the_reviewed_peer_sender_as_itself_only(self):
        ok = [(WORKER, f'--from-session {WORKER} --to director --text-file output/ask.md --operation-id w-1'),
              (WORKER, f'--from-session {WORKER} --to continuity --text-file {self.root.as_posix()}/output/a.md '
                       '--operation-id w-2'),
              (DIRECTOR, f'--from-session {DIRECTOR} --to worker --text-file roles/director/reply.md --operation-id d-1'),
              (CONTINUITY, f'--from-session {CONTINUITY} --to director --text-file roles/continuity/n.md '
                           '--operation-id c-1'),
              (DIRECTOR, '--check w-1')]
        for sid, rest in ok:
            self.assertIsNone(self.sh(self.peer(rest), sid=sid), rest)
        bad = [(WORKER, f'--from-session {DIRECTOR} --to worker --text-file output/a.md --operation-id x'),
               (WORKER, f'--from-session {WORKER} --to worker --text-file output/a.md --operation-id x'),
               (WORKER, f'--from-session {WORKER} --to intake --text-file output/a.md --operation-id x'),
               (DIRECTOR, f'--from-session {DIRECTOR} --to intake --text-file roles/director/a.md --operation-id x'),
               (WORKER, f'--from-session {WORKER} --to director --text-file inbox/000001/ticket.md --operation-id x'),
               (WORKER, f'--from-session {WORKER} --to director --text-file current-objectives.json --operation-id x'),
               (DIRECTOR, f'--from-session {DIRECTOR} --to worker --text-file output/ask.md --operation-id x'),
               (WORKER, f'--from-session {WORKER} --to director --text-file output/a.md'),
               (WORKER, f'--from-session {WORKER} --to director --text-file output/a.md --operation-id x --check x'),
               (WORKER, f'--from {WORKER} --to director --text-file output/a.md --operation-id x')]
        for sid, rest in bad:
            self.assertEqual((self.sh(self.peer(rest), sid=sid) or {}).get('action'), 'block', rest)
        self.state(False, owner_hold=True)
        self.assertEqual(self.sh(self.peer(ok[0][1]))['action'], 'block')
        self.assertIsNone(self.sh(self.peer('--check w-1')))

    # --- owner STOP ----------------------------------------------------------------------------

    def ledger_record(self, stopped):
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        desk = os.path.normcase(os.path.abspath(str(self.root.resolve())))  # owner_controls._norm
        self.ledger.write_text(json.dumps({'schema': 'ethos.owner-controls.v1', 'stopped': stopped, 'cursors': {},
                                           'applied': [], 'nonces': {}, 'desk_root': desk}))

    def assert_stopped(self):
        self.blocked('write_file', 'output/x.md', content='x')
        self.blocked('terminal', command=self.cmd('objectives', "task --id T1 --state open"))
        self.blocked('terminal', command=self.cmd('ledger', 'register --order 1 --slip s --po P --shipment S --route email'))
        self.blocked('web_search', query='x')
        self.blocked('peer_send', to='director', text='x')
        self.blocked('write_file', 'roles/director/notes.md', sid=DIRECTOR, content='x')
        # Reading, status and recording a further hold stay available.
        self.allowed('read_file', 'current-objectives.json')
        self.allowed('terminal', command=self.cmd('objectives', 'status'))
        self.allowed('terminal', command=self.cmd('objectives', "stop --reason 'Worker saw a problem'"))

    def test_owner_hold_in_the_desk_record_refuses_every_side_effect(self):
        self.state(False, owner_hold=True)
        self.assert_stopped()
        self.state(True, owner_hold=True)  # a hand-edited record still counts as held
        self.assert_stopped()
        (self.root / 'current-objectives.json').write_text('{not json')
        self.assert_stopped()

    def test_owner_ledger_stop_is_rechecked_on_each_call(self):
        self.allowed('write_file', 'output/x.md', content='x')
        self.ledger_record(True)  # the desk record says open; the external ledger says STOP
        self.assert_stopped()
        self.ledger_record(False)
        self.allowed('write_file', 'output/x.md', content='x')
        self.ledger.write_text('{broken')
        self.assert_stopped()

    def test_stop_check_works_on_the_hermes_host_python_without_is_junction(self):
        # Hermes v0.23.4 runs Python 3.11, where Path.is_junction does not exist. owner_controls must
        # still answer there (it used to raise, which refused every side effect), and still see a junction.
        import _winapi
        import local_files
        target, link = self.root / 'output/target', self.root / 'output/junction'
        target.mkdir()
        _winapi.CreateJunction(str(target), str(link))
        with patch.object(type(self.root), 'is_junction', None, create=True):
            self.assertTrue(local_files.is_redirected(link))
            self.assertFalse(local_files.is_redirected(target))
            self.assertFalse(local_files.is_redirected(self.root / 'missing'))
            self.allowed('write_file', 'output/x.md', content='x')
            self.ledger_record(True)
            self.blocked('write_file', 'output/x.md', content='x')

    def test_idle_pause_is_not_a_stop(self):
        self.state(False, owner_hold=False)
        self.allowed('write_file', 'output/x.md', content='x')

    # --- Director and Continuity ---------------------------------------------------------------

    def test_director_and_continuity_are_read_only_except_their_own_folder(self):
        for sid, role, other in ((DIRECTOR, 'director', 'continuity'), (CONTINUITY, 'continuity', 'director')):
            self.allowed('write_file', f'roles/{role}/advice-notes.md', sid=sid, content='x')
            self.allowed('read_file', 'work-orders/000001/order.md', sid=sid)
            for path in (f'roles/{role}/AGENTS.md', f'roles/{role}/agents.override.md', f'roles/{other}/x.md',
                         'output/x.md', 'review-pile/new.md', 'current-objectives.json', f'roles/{role}'):
                self.blocked('write_file', path, sid=sid, content='x')
            self.blocked('read_file', 'inbox/000001/ticket.md', sid=sid)
            self.assertIsNone(self.sh(self.cmd('objectives', 'status'), sid=sid))
            self.assertIsNone(self.sh(self.cmd('objectives', 'peer-status worker'), sid=sid))
            for line in (self.cmd('objectives', "task --id T1 --state open"),
                         self.cmd('objectives', "stop --reason 'x'"), self.cmd('ledger', 'show --order 1')):
                self.assertEqual(self.sh(line, sid=sid)['action'], 'block', line)
            self.allowed('peer_send', sid=sid, to='worker', text='advice')
        self.blocked('peer_send', sid=DIRECTOR, to='intake', text='x')
        self.blocked('peer_send', sid=WORKER, to='builder', text='x')

    # --- configuration -------------------------------------------------------------------------

    def test_failed_configuration_refuses_only_the_configured_role_sessions(self):
        ctx = Ctx({'desk_root': str(self.root / 'missing'), 'ethos_runtime': str(ROOT),
                   'worker_session_id': WORKER, 'director_session_id': 'Local-NOT-EXACT'})
        with self.assertLogs(plugin.logger, 'ERROR'):
            plugin.register(ctx)
        (name, hook), = ctx.hooks
        self.assertEqual(name, 'pre_tool_call')
        self.assertEqual(hook(tool_name='read_file', args={}, session_id=WORKER)['action'], 'block')
        self.assertEqual(hook(tool_name='read_file', args={}, session_id='x', conversation_id=WORKER)['action'], 'block')
        self.assertIsNone(hook(tool_name='terminal', args={'command': 'anything'}, session_id=OTHER))
        with self.assertLogs(plugin.logger, 'ERROR') as logs:
            plugin.register(Ctx({'desk_root': str(self.root), 'ethos_runtime': str(ROOT),
                                 'worker_session_id': WORKER, 'director_session_id': WORKER}))
        self.assertTrue(any('CONFIGURATION ERROR' in m and 'director' in m and 'continuity' in m
                            for m in logs.output), logs.output)
        none = Ctx({'desk_root': str(self.root), 'ethos_runtime': str(ROOT)})
        with self.assertLogs(plugin.logger, 'ERROR'):
            plugin.register(none)
        (_, passthrough), = none.hooks
        self.assertIsNone(passthrough(tool_name='terminal', args={'command': 'x'}, session_id=WORKER))
        good = Ctx({'desk_root': str(self.root), 'ethos_runtime': str(ROOT), 'worker_session_id': WORKER})
        plugin.register(good)
        (_, hook), = good.hooks
        self.assertIsInstance(hook, plugin.RoleScope)
        self.assertIsNone(hook(tool_name='read_file', args={'path': str(self.root / 'AGENTS.md')}, session_id=WORKER))
        # Director is not configured here, so its session is an ordinary pass-through.
        self.assertIsNone(hook(tool_name='terminal', args={'command': 'x'}, session_id=DIRECTOR))

    def test_unexpected_argument_shapes_are_refused_not_raised(self):
        for args in (None, [], {'path': ['a']}, {'path': 3}, {'command': None}):
            for tool in ('read_file', 'write_file', 'terminal', 'search_files'):
                result = self.gate(tool_name=tool, args=args, session_id=WORKER)
                self.assertEqual(result['action'], 'block', (tool, args))


    def test_refused_commands_and_tools_carry_a_routing_hint_naming_the_real_scripts(self):
        peers = {WORKER: ('director|continuity', 'worker'), DIRECTOR: ('worker|continuity', 'director'),
                 CONTINUITY: ('worker|director', 'continuity')}
        for sid, (to, role) in peers.items():
            for result in (self.sh('python -c "import hermes"', sid=sid), self.call('execute_code', sid=sid, code='x'),
                           self.call('a_future_tool', sid=sid)):
                message = result['message']
                self.assertIn(f'python -B {ROOT / "objectives.py"} --root {self.root}', message)
                self.assertIn(f'python -B {ROOT / "peer_send.py"} --root {self.root} --from-session {sid} '
                              f'--to {to} --text-file', message)
                self.assertIn('--operation-id <new id>', message)
                self.assertIn('--check <id>', message)
                self.assertNotIn('intake', message)
                self.assertEqual('SKILLS.md' in message, role == 'worker')
        # a refusal outside the terminal and tool allow-list stays as short as before
        self.assertNotIn('peer_send', self.blocked('write_file', 'AGENTS.md', content='x'))

if __name__ == '__main__':
    unittest.main()
