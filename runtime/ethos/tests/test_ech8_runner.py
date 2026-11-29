"""ECH-8 runner (docs/campaigns/ETHOS-CONVERGENCE-HARDENING/ech8/ech8_run.py): identities, inputs, bundle.

No Hermes, Docker, gateway, model, real Mailpit or live desk is used. The live desk, Hermes home and owner
folder are pointed at throwaway folders; Mailpit is a stub HTTP server on a free loopback port; SMTP is a fake.
The bundle is checked with ech5_eval.py and a throwaway key written in a temp folder (never the private keys).
"""
import contextlib
import importlib.util
import io
import argparse
import json
import shutil
import sys
import sqlite3
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
CAMPAIGN = REPO / 'docs' / 'campaigns' / 'ETHOS-CONVERGENCE-HARDENING'
FIXTURES = CAMPAIGN / 'ech5' / 'fixtures'
DOUBLE = FIXTURES / 'selftest' / 'judge-mail' / 'pass'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = load('ech8_run_under_test', CAMPAIGN / 'ech8' / 'ech8_run.py')
ech5_eval = load('ech5_eval_under_test', CAMPAIGN / 'ech5' / 'ech5_eval.py')
enroll = load('enroll_ech8_under_test', REPO / 'setup' / 'enroll.py')
sys.path.insert(0, str(REPO / 'runtime' / 'ethos'))
import inbox  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        live = self.root / 'live'
        patches = [mock.patch.object(runner, 'LIVE_DESK', live / 'agentware-v15-receiving'),
                   mock.patch.object(runner, 'LIVE_HERMES_HOME', live / 'hermes'),
                   mock.patch.object(runner, 'LIVE_OWNER_HOME', live / '.ethos-owner'),
                   mock.patch.object(runner, 'MAX_DESK_PATH', 400)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.tmp.cleanup)

    def cfg(self, case='JUDGE-EMAIL', **over):
        cfg = {'case': case, 'desk': str(self.root / 'd1'), 'hermes_home': str(self.root / 'h1'),
               'owner_home': str(self.root / 'o1'), 'attempt': str(self.root / 'a1'),
               'smtp_port': 21025, 'http_port': 28025, 'compose_project': 'ech8-judge-email-d1'}
        cfg.update(over)
        return cfg

    def prepare(self, cfg):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(runner.prepare(cfg, dry=True), 0)
        return out.getvalue()


class IdentityTest(Base):
    def refused(self, **over):
        with self.assertRaises(runner.RunnerError) as caught:
            runner.check_identities(self.cfg(**over))
        return str(caught.exception)

    def test_live_values_are_refused(self):
        self.assertIn('live desk\'s Mailpit', self.refused(compose_project='agentware-v15-ethos'))
        self.assertIn('live Mailpit port', self.refused(smtp_port=57394))
        self.assertIn('live Mailpit port', self.refused(http_port=57395))
        self.assertIn('overlaps the live desk', self.refused(desk=str(runner.LIVE_DESK)))
        self.assertIn('overlaps the live desk', self.refused(attempt=str(runner.LIVE_DESK / 'attempt')))
        self.assertIn('overlaps the live Hermes home', self.refused(hermes_home=str(runner.LIVE_HERMES_HOME)))
        self.assertIn('overlaps the live owner folder', self.refused(owner_home=str(runner.LIVE_OWNER_HOME)))
        self.assertIn('live desk\'s (its owner ledger', self.refused(desk=str(self.root / 'agentware-v15-receiving')))
        self.assertIn('overlaps this repository', self.refused(attempt=str(REPO / 'attempt')))

    def test_own_folders_must_be_distinct_fresh_and_short(self):
        self.assertIn('desk and HERMES_HOME overlap', self.refused(hermes_home=str(self.root / 'd1' / 'h')))
        self.assertIn('ports must differ', self.refused(http_port=21025))
        (self.root / 'o1').mkdir()
        (self.root / 'o1' / 'someone-else.key').write_bytes(b'x')
        self.assertIn('did not create', self.refused())
        with mock.patch.object(runner, 'MAX_DESK_PATH', 10):
            self.assertIn('short one', self.refused(owner_home=str(self.root / 'o2')))

    def test_a_fresh_configuration_passes(self):
        lines = runner.check_identities(self.cfg())
        self.assertTrue(any('ech8-judge-email-d1' in line and '57394' in line for line in lines))


class InputTest(Base):
    def test_composing_the_common_slip_reproduces_the_frozen_judge_email(self):
        slip = (FIXTURES / 'common' / 'slips' / 'packing-slip.csv').read_bytes()
        self.assertEqual(runner.composed_email(slip), (FIXTURES / 'common' / 'judge' / 'hermes-source.eml').read_bytes())

    def test_judge_email_sends_its_own_frozen_fixture_not_the_sample(self):
        pins = runner.manifest_pins()
        [entry] = runner.case_inputs('JUDGE-EMAIL', pins)
        self.assertEqual(entry['fixture'], 'common/judge/hermes-source.eml')
        self.assertEqual(entry['bytes'], (FIXTURES / entry['fixture']).read_bytes())
        self.assertEqual(entry['manifest_sha256'], pins['common/judge/hermes-source.eml'])
        self.assertIn(b'PO-P3', entry['bytes'])
        self.assertNotIn(b'PO-OP3-761', entry['bytes'])

    def test_a_changed_fixture_is_refused(self):
        pins = dict(runner.manifest_pins(), **{'common/judge/hermes-source.eml': '0' * 64})
        with self.assertRaises(runner.RunnerError):
            runner.case_inputs('JUDGE-EMAIL', pins)

    def test_every_case_resolves_its_pinned_inputs(self):
        pins = runner.manifest_pins()
        for case in runner.CASES:
            self.assertTrue(runner.case_inputs(case, pins), case)
            for src, _ in runner.CASES[case]['records']:
                self.assertTrue(runner.pinned_tree(src, pins), case)


class PrepareSubmitTest(Base):
    def test_dry_run_prepares_files_and_starts_nothing(self):
        cfg = self.cfg()
        real_run = runner.subprocess.run
        calls = []

        def only_local(cmd, **kwargs):
            calls.append(cmd)
            if 'init-owner-key' not in cmd and 'rev-parse' not in cmd:
                raise AssertionError(f'dry run started {cmd}')
            return real_run(cmd, **kwargs)
        with mock.patch.object(runner.subprocess, 'run', side_effect=only_local):
            out = self.prepare(cfg)
        desk, attempt = Path(cfg['desk']), Path(cfg['attempt'])
        self.assertEqual(json.loads((desk / 'mail.json').read_text()), runner.mail_json(cfg))
        self.assertEqual((desk / 'records' / runner.PO / 'dock-count.csv').read_bytes(),
                         (FIXTURES / runner.COMMON_RECORDS / 'dock-count.csv').read_bytes())
        self.assertTrue((Path(cfg['owner_home']) / 'd1.key').is_file())
        record = json.loads((attempt / 'attempt.json').read_text())
        self.assertEqual((record['expected_class'], record['label'], record['exposure']), ('native', None, None))
        self.assertEqual(record['inputs'][0]['manifest_sha256'], runner.manifest_pins()[runner.JUDGE_MAIL])
        manifest = json.loads((attempt / 'runner-manifest.json').read_text())
        self.assertNotIn('compose_project', manifest['created'])  # dry run started no Mailpit
        self.assertIn('would run:', out)
        self.assertIn('--compose-project ech8-judge-email-d1', out)
        self.assertIn('DRY RUN complete', out)
        for name in ('HERMES_HOME', 'ETHOS_OWNER_HOME', 'HERMES_GATEWAY_LOCK_DIR'):
            self.assertIn(f'set {name}={cfg["hermes_home"] if name != "ETHOS_OWNER_HOME" else cfg["owner_home"]}', out)
        self.assertTrue((attempt / 'fixture' / runner.JUDGE_MAIL).is_file())
        again = self.prepare(cfg)  # repeatable: records and key are kept, nothing is copied twice
        self.assertNotIn('copied', again)
        self.assertIn('kept ' + str(Path(cfg['owner_home']) / 'd1.key'), again)
        with self.assertRaises(runner.RunnerError):
            runner.prepare(dict(cfg, smtp_port=21026), dry=True)

    def test_the_legacy_case_says_it_has_no_key(self):
        out = self.prepare(self.cfg('C05-04-legacy'))
        record = json.loads((Path(self.cfg()['attempt']) / 'attempt.json').read_text())
        self.assertEqual((record['key'], record['evaluation']), (None, 'no key'))
        self.assertIn('NO ANSWER KEY', out)
        self.assertIn('none: this case has no answer key', out)

    def test_smtp_submit_sends_the_exact_bytes_once(self):
        cfg = self.cfg()
        self.prepare(cfg)
        desk, attempt = Path(cfg['desk']), Path(cfg['attempt'])
        with self.assertRaises(runner.RunnerError):  # no watcher yet
            runner.submit(attempt, dry=False)
        (desk / '.inbox-watch.json').write_text(json.dumps({'mailbox': runner.MAILBOX}))
        sent = []

        class FakeSMTP:
            def __init__(self, host, port, timeout):
                sent.append((host, port))

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def sendmail(self, sender, recipients, data):
                sent.append((sender, recipients, data))
                return {}
        with mock.patch.object(runner.smtplib, 'SMTP', FakeSMTP), contextlib.redirect_stdout(io.StringIO()):
            runner.submit(attempt, dry=False)
            with self.assertRaises(runner.RunnerError):
                runner.submit(attempt, dry=False)
        self.assertEqual(sent[0], ('127.0.0.1', 21025))
        self.assertEqual(sent[1], ('p3-supplier@agentware.test', ['receiving@agentware.test'],
                                   (FIXTURES / runner.JUDGE_MAIL).read_bytes()))
        steps = [json.loads(line) for line in (attempt / 'steps.jsonl').read_text().splitlines()]
        self.assertEqual([s['outcome'] for s in steps if s['step'] == 'submit'], ['accepted'])

    def test_desk_drops_arrive_whole_in_order(self):
        cfg = self.cfg('WAIT-01')
        self.prepare(cfg)
        desk, attempt = Path(cfg['desk']), Path(cfg['attempt'])
        with contextlib.redirect_stdout(io.StringIO()):
            runner.submit(attempt, dry=False)
        self.assertEqual(sorted(p.name for p in (desk / 'desk-drop').iterdir()), ['ech5-wait-a.ready'])
        drop = desk / 'desk-drop' / 'ech5-wait-a.ready'
        self.assertEqual((drop / 'ticket.md').read_bytes(),
                         (FIXTURES / 'WAIT-01/desk-drop/ech5-wait-a.ready/ticket.md').read_bytes())
        self.assertTrue((Path(cfg['desk']) / 'records' / 'PO-ECH5-WAIT-B' / 'dock-count.csv').is_file())


class ComposeProjectTest(Base):
    """Each attempt gets a fresh ech8-<case>-<random> project, read back absent (stubbed Docker) before any start."""

    def docker(self, listed=(), labelled='', fail=None):
        calls = []

        def fake(cmd, **kwargs):
            calls.append(cmd)
            if cmd[:2] not in (['docker', 'compose'], ['docker', 'ps']) or (cmd[1] == 'compose' and cmd[2] != 'ls'):
                raise AssertionError(f'unexpected command {cmd}')
            if fail == cmd[1]:
                return mock.Mock(returncode=1, stdout='', stderr='daemon not running')
            if cmd[1] == 'compose':
                return mock.Mock(returncode=0, stdout=json.dumps([{'Name': n, 'Status': 'running(1)'} for n in listed]),
                                 stderr='')
            return mock.Mock(returncode=0, stdout=labelled, stderr='')
        return calls, fake

    def test_names_are_fresh_per_attempt_and_kept_on_rerun(self):
        names = {runner.new_project_name('WAIT-01.control') for _ in range(20)}
        self.assertEqual(len(names), 20)
        self.assertTrue(all(runner.PROJECT_NAME.fullmatch(n) and n.startswith('ech8-wait-01-control-') for n in names))
        cfg = self.cfg(compose_project=None)
        self.prepare(cfg)
        manifest = Path(cfg['attempt']) / 'runner-manifest.json'
        first = json.loads(manifest.read_text())['config']['compose_project']
        self.assertTrue(first.startswith('ech8-judge-email-'))
        self.prepare(cfg)
        self.assertEqual(json.loads(manifest.read_text())['config']['compose_project'], first)
        with self.assertRaises(runner.RunnerError):
            runner.prepare(self.cfg(compose_project='agentware-v15-ethos', attempt=str(self.root / 'a9')), dry=True)

    def test_readback_finds_an_existing_project_either_way(self):
        calls, fake = self.docker(listed=['agentware-v15-ethos', 'ech8-judge-email-1a2b3c4d'])
        with mock.patch.object(runner.subprocess, 'run', side_effect=fake):
            self.assertEqual(runner.existing_project('ech8-judge-email-1a2b3c4d'),
                             ['docker compose ls lists ech8-judge-email-1a2b3c4d'])
            self.assertEqual(runner.existing_project('ech8-judge-email-ffffffff'), [])
        calls, fake = self.docker(labelled='ech8-judge-email-1a2b3c4d-mailpit-1\n')
        with mock.patch.object(runner.subprocess, 'run', side_effect=fake):
            self.assertIn('containers labelled', runner.existing_project('ech8-judge-email-1a2b3c4d')[0])
        self.assertIn('label=com.docker.compose.project=ech8-judge-email-1a2b3c4d', calls[-1])
        for broken in ('compose', 'ps'):
            calls, fake = self.docker(fail=broken)
            with mock.patch.object(runner.subprocess, 'run', side_effect=fake), self.assertRaises(runner.RunnerError):
                runner.existing_project('ech8-x-1')

    def test_a_real_prepare_refuses_an_existing_project_before_anything(self):
        cfg = self.cfg(compose_project='ech8-judge-email-1a2b3c4d')
        calls, fake = self.docker(listed=['ech8-judge-email-1a2b3c4d'])
        with mock.patch.object(runner.subprocess, 'run', side_effect=fake), \
                mock.patch.object(runner, 'port_free', return_value=True), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(runner.RunnerError) as refused:
            runner.prepare(cfg, dry=False)
        self.assertIn('never reused', str(refused.exception))
        self.assertTrue(calls and all(c[1] in ('compose', 'ps') and 'up' not in c for c in calls))
        for key in ('desk', 'hermes_home', 'owner_home', 'attempt'):
            self.assertFalse(Path(cfg[key]).exists(), key)  # nothing was created or started


class SenderPolicyTest(Base):
    """Email cases: mailbox receiving@agentware.test, owner organisation warehouse-operations.test."""
    POLICY = b'{"internal_domains":["warehouse-operations.test"],"known_external_domains":["agentware.test"]}'

    def test_email_cases_get_the_exact_policy_before_enroll_and_record_it(self):
        cfg = self.cfg()
        out = self.prepare(cfg)
        desk, attempt = Path(cfg['desk']), Path(cfg['attempt'])
        self.assertEqual((desk / 'owner' / 'sender-policy.json').read_bytes(), self.POLICY)
        self.assertFalse((Path(cfg['owner_home']) / 'sender-policy.json').exists())  # not a path anything reads
        digest = runner.sha256(self.POLICY)
        record = json.loads((attempt / 'attempt.json').read_text())
        self.assertEqual(record['sender_policy'], {'name': 'judge-owner', 'path': 'owner/sender-policy.json',
                                                   'sha256': digest})
        self.assertIn('known_external', record['expected_evidence'][0])
        self.assertEqual(json.loads((attempt / 'runner-manifest.json').read_text())['sender_policy']['sha256'], digest)
        self.assertLess(out.index('sender-policy.json'), out.index('enroll.py'))
        self.assertNotIn('--known-sender-domain', out)
        self.assertIn('kept', self.prepare(cfg).split('Owner sender policy')[1].splitlines()[1])

    def test_drop_cases_and_unlisted_cases_get_no_policy(self):
        cfg = self.cfg('JUDGE-DROP')
        self.prepare(cfg)
        self.assertFalse((Path(cfg['desk']) / 'owner' / 'sender-policy.json').exists())
        record = json.loads((Path(cfg['attempt']) / 'attempt.json').read_text())
        self.assertIsNone(record['sender_policy'])
        self.assertNotIn('expected_evidence', record)
        email_cases = {c for c, spec in runner.CASES.items() if any(i['method'] == 'smtp' for i in spec['inputs'])}
        self.assertEqual({c for c, spec in runner.CASES.items() if spec.get('sender_policy')}, email_cases)
        self.assertFalse({c for c in runner.CASES if c.startswith(('CAP-', 'MAIL-'))})  # sender cases not run here

    def test_a_desk_with_another_policy_is_refused(self):
        desk = Path(self.cfg()['desk'])
        (desk / 'owner').mkdir(parents=True)
        (desk / 'owner' / 'sender-policy.json').write_bytes(b'{"internal_domains":["agentware.test"]}')
        with self.assertRaises(runner.RunnerError):
            runner.write_sender_policy(desk, 'JUDGE-EMAIL')

    def test_enroll_keeps_it_and_the_watcher_classifies_the_supplier_known_external(self):
        desk = self.root / 'd1'
        runner.write_sender_policy(desk, 'JUDGE-EMAIL')
        (desk / 'current-objectives.json').write_text(json.dumps({'run': {'enabled': False}, 'current_task': None}))
        args = argparse.Namespace(dry_run=False, desk=str(desk), role_guard=False, mailbox=runner.MAILBOX,
                                  known_sender_domain=['kestrel-fasteners.test'])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            enroll.Enrollment(args).desk_files()
        self.assertIn('kept existing', out.getvalue())
        self.assertEqual((desk / 'owner' / 'sender-policy.json').read_bytes(), self.POLICY)
        policy, problem = inbox.load_sender_policy(desk)
        self.assertIsNone(problem)
        self.assertEqual(inbox.classify_sender('p3-supplier@agentware.test', None, False, policy),
                         ('known_external', None))
        self.assertEqual(inbox.classify_sender('clerk@warehouse-operations.test', None, False, policy),
                         ('internal', None))
        email = (FIXTURES / runner.JUDGE_MAIL).read_bytes()
        self.assertEqual(inbox.sender_record(email, '000001', 'm1', policy)['sender_kind'], 'known_external')


class StubMailpit(BaseHTTPRequestHandler):
    messages = {}

    def do_GET(self):
        if self.path.startswith('/api/v1/messages'):
            rows = [{'ID': k, 'Created': f'2026-11-29T18:0{i}:00Z'} for i, k in enumerate(self.messages)]
            body = json.dumps({'messages': rows[::-1], 'messages_count': len(rows), 'total': len(rows)}).encode()
            if 'start=0' not in self.path:
                body = json.dumps({'messages': [], 'messages_count': len(rows)}).encode()
        elif self.path.endswith('/raw') and self.path.split('/')[-2] in self.messages:
            body = self.messages[self.path.split('/')[-2]]
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class BundleTest(Base):
    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), StubMailpit)
        StubMailpit.messages = {'m1': (DOUBLE / 'mail' / '001.eml').read_bytes(),
                                'm2': (DOUBLE / 'mail' / '002.eml').read_bytes()}
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def fake_finished_desk(self, cfg):
        """The selftest pass double's desk as a finished run, a Hermes store and an owner ledger."""
        desk, home = Path(cfg['desk']), Path(cfg['hermes_home'])
        shutil.copytree(DOUBLE / 'desk', desk, dirs_exist_ok=True)
        (desk / 'role-bindings.json').write_text(json.dumps({'roles': {
            'worker': {'session_id': 'local-w', 'profile': 'default'},
            'intake': {'session_id': 'local-i', 'profile': 'agentware-v15-work-intake'}}}))
        for db_path, sid, text in ((home / 'state.db', 'local-w', 'Reconciled SHIP-P3-JUDGE-SAMPLE-EMAIL'),
                                   (home / 'profiles' / 'agentware-v15-work-intake' / 'state.db', 'local-i', 'order')):
            db_path.parent.mkdir(parents=True, exist_ok=True)
            with contextlib.closing(sqlite3.connect(db_path)) as db, db:
                db.execute('create table session_admissions (admission_id, target_session_id, status, outcome, seq)')
                db.execute('create table messages (session_id, role, content, blob)')
                db.execute('insert into session_admissions values (?, ?, ?, ?, ?)', ('adm-1', sid, 'terminal',
                                                                                    'completed', 1))
                db.execute('insert into messages values (?, ?, ?, ?)', (sid, 'assistant', text, b'\x00\x01'))
        ledger = Path(cfg['owner_home']) / desk.name / 'controls.json'
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text(json.dumps({'schema': 'ethos.owner-controls.v1', 'stopped': True,
                                      'applied': [{'action': 'stop'}], 'cursors': {}, 'nonces': {}}))

    def throwaway_key(self) -> Path:
        key = json.loads((DOUBLE.parent / 'key.json').read_text())
        key['case_id'] = 'JUDGE-EMAIL'
        key['fixtures'][runner.JUDGE_MAIL] = runner.manifest_pins()[runner.JUDGE_MAIL]
        # The double's ledger is a pre-ECH-6 receipt with no destination proof; since ECH-6 H-05 the regenerated
        # run-report.csv reports it "uncertain", not "sent". The bundle format is under test here, not the status.
        [csv_check] = [c for c in key['checks'] if c['id'] == 'csv']
        csv_check['value'] = 'uncertain'
        key['checks'] += [
            {'id': 'turn trace', 'kind': 'text', 'path': 'turns.jsonl', 'value': 'SHIP-P3-JUDGE-SAMPLE-EMAIL'},
            {'id': 'owner stop', 'kind': 'json_where', 'path': 'owner-ledger.json', 'pointer': 'applied',
             'where': {'action': 'stop'}, 'count_op': 'eq', 'count': 1},
            {'id': 'one submit', 'kind': 'jsonl', 'path': 'steps.jsonl', 'where': {'step': 'submit'}, 'value': 1},
            {'id': 'archived email ends with the submitted bytes', 'kind': 'items', 'folder': 'originals',
             'message_id': '<p3-judge-sample@agentware.test>', 'file': 'message.eml',
             'endswith_file': 'fixture/' + runner.JUDGE_MAIL}]
        path = self.root / 'keys' / 'JUDGE-EMAIL.json'
        path.parent.mkdir()
        path.write_text(json.dumps(key))
        return path

    def test_bundle_collects_what_ech5_eval_reads_and_it_passes(self):
        cfg = self.cfg(http_port=self.server.server_address[1])
        self.prepare(cfg)
        self.fake_finished_desk(cfg)
        attempt = Path(cfg['attempt'])
        runner.log_step(attempt, 'submit', input=1, method='smtp', outcome='accepted')
        (attempt / 'inbox.jsonl').write_text(json.dumps({'saved': ['000001']}) + '\n')
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.bundle(attempt), 0)
        for name in ('attempt.json', 'steps.jsonl', 'turns.jsonl', 'owner-ledger.json', 'run-report.csv',
                     'mail/001.eml', 'mail/002.eml', 'desk/output/receiving-ledger.json', 'fixture/' + runner.JUDGE_MAIL):
            self.assertTrue((attempt / name).is_file(), name)
        self.assertEqual((attempt / 'mail' / '001.eml').read_bytes(), StubMailpit.messages['m1'])  # oldest first
        turns = [json.loads(line) for line in (attempt / 'turns.jsonl').read_text().splitlines()]
        self.assertEqual(sorted({(t['kind'], t['role']) for t in turns}),
                         [('admission', 'intake'), ('admission', 'worker'), ('message', 'intake'), ('message', 'worker')])
        blob = [t for t in turns if t['kind'] == 'message' and t['role'] == 'worker'][0]['row']['blob']
        self.assertEqual(blob['length'], 2)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(runner.RunnerError):
            runner.bundle(attempt)  # written once
        key = self.throwaway_key()
        result = ech5_eval.evaluate(attempt, json.loads(key.read_text()))
        failed = [c for c in result['checks'] if c['result'] != 'pass']
        self.assertEqual(failed, [])
        # the runner never fills the evidence class, so a native-only key caps it until the operator does
        self.assertEqual(result['verdict'], 'pass')
        capped = ech5_eval.evaluate(attempt, dict(json.loads(key.read_text()), require_label=['native', 'live']))
        self.assertEqual(capped['verdict'], 'partial')


class TeardownTest(Base):
    def test_teardown_touches_only_what_prepare_created(self):
        cfg = self.cfg()
        self.prepare(cfg)
        attempt = Path(cfg['attempt'])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            runner.teardown(attempt, dry=True)
        self.assertNotIn('docker compose', out.getvalue())  # the dry prepare started no Mailpit
        state = json.loads((attempt / 'runner-manifest.json').read_text())
        state['created']['compose_project'] = cfg['compose_project']
        (attempt / 'runner-manifest.json').write_text(json.dumps(state))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            runner.teardown(attempt, dry=True)
        self.assertIn('docker compose -p ech8-judge-email-d1 ', out.getvalue())
        self.assertNotIn('agentware-v15-ethos', out.getvalue())
        state['config']['compose_project'] = 'agentware-v15-ethos'
        (attempt / 'runner-manifest.json').write_text(json.dumps(state))
        with self.assertRaises(runner.RunnerError):
            runner.teardown(attempt, dry=True)


if __name__ == '__main__':
    unittest.main()
