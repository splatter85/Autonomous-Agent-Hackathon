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
import socket
import subprocess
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
            self.assertEqual(kwargs['env']['HERMES_HOME'], cfg['hermes_home'])  # never the shell's live home
            if 'init-owner-key' not in cmd and 'rev-parse' not in cmd:
                raise AssertionError(f'dry run started {cmd}')
            return real_run(cmd, **kwargs)
        with mock.patch.object(runner.subprocess, 'run', side_effect=only_local),                 mock.patch.dict(runner.os.environ, {'HERMES_HOME': str(self.root / 'live' / 'hermes')}):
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
        self.assertNotIn('set HERMES_HOME', out)  # cmd.exe-only lines; PowerShell would keep the live home
        self.assertNotIn('AGENTWARE_COMPOSE_PROJECT', out)
        self.assertFalse((runner.LIVE_OWNER_HOME / 'd1.key').exists())
        self.assertIn('scout', record['expected_class_source'])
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
            def __init__(self, host, port, timeout, local_hostname=None):
                assert local_hostname == 'localhost', local_hostname  # never this machine's host name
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
        args = argparse.Namespace(dry_run=False, desk=str(desk), role_guard=False, resume=False, mailbox=runner.MAILBOX,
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


class PathAliasTest(Base):
    """M1: junctions, \\\\?\\ prefixes and the starting shell's homes are seen through."""

    def refused(self, **over):
        with self.assertRaises(runner.RunnerError) as caught:
            runner.check_identities(self.cfg(**over))
        return str(caught.exception)

    def test_a_junction_to_the_live_desk_is_refused(self):
        try:
            import _winapi
            make = _winapi.CreateJunction
        except (ImportError, AttributeError):
            self.skipTest('no junctions here')
        runner.LIVE_DESK.mkdir(parents=True)
        make(str(runner.LIVE_DESK.parent), str(self.root / 'j'))
        self.assertIn('overlaps the live desk', self.refused(attempt=str(self.root / 'j' / runner.LIVE_DESK.name / 'a')))

    def test_an_extended_length_prefix_is_refused(self):
        self.assertIn('overlaps the live Hermes home', self.refused(hermes_home='\\\\?\\' + str(runner.LIVE_HERMES_HOME)))
        self.assertIn('overlaps the live desk', self.refused(attempt='\\\\?\\' + str(runner.LIVE_DESK / 'a')))

    def test_the_starting_shells_homes_are_live_too(self):
        shell_home, shell_owner = self.root / 'shell-hermes', self.root / 'shell-owner'
        with mock.patch.object(runner, 'START_HOMES', [(shell_home, "the starting shell's HERMES_HOME"),
                                                       (shell_owner, "the starting shell's ETHOS_OWNER_HOME")]):
            self.assertIn("starting shell's HERMES_HOME", self.refused(hermes_home=str(shell_home)))
            self.assertIn("starting shell's ETHOS_OWNER_HOME", self.refused(owner_home=str(shell_owner / 'x')))

    def test_project_names_compare_case_insensitively(self):
        self.assertIn('live desk\'s Mailpit', self.refused(compose_project='AGENTWARE-V15-ETHOS'))


class ExecTest(Base):
    """H1: owner steps run through `exec`, whose child gets the disposable environment whatever the shell holds."""

    def setUp(self):
        super().setUp()
        self.config = self.cfg()
        self.prepare(self.config)
        self.attempt = Path(self.config['attempt'])
        self.envs = []

    def fake(self, cmd, **kwargs):
        self.envs.append(kwargs.get('env'))
        return mock.Mock(returncode=7, stdout='', stderr='')

    def test_exec_runs_with_the_disposable_environment_and_returns_its_code(self):
        live = {'HERMES_HOME': str(self.root / 'live' / 'hermes'), 'ETHOS_OWNER_HOME': str(runner.LIVE_OWNER_HOME),
                'AGENTWARE_COMPOSE_PROJECT': 'agentware-v15-ethos'}
        with mock.patch.dict(runner.os.environ, live), \
                mock.patch.object(runner.subprocess, 'run', side_effect=self.fake):
            code = runner.main(['exec', '--attempt', str(self.attempt), '--', 'hermes', 'model'])
        self.assertEqual(code, 7)
        env = self.envs[0]
        self.assertEqual(env['HERMES_HOME'], self.config['hermes_home'])
        self.assertEqual(env['ETHOS_OWNER_HOME'], self.config['owner_home'])
        self.assertEqual(env['HERMES_GATEWAY_LOCK_DIR'], str(Path(self.config['hermes_home']) / 'gateway-locks'))
        self.assertNotIn('AGENTWARE_COMPOSE_PROJECT', env)

    def test_exec_refuses_when_the_manifest_points_at_live_values(self):
        state = json.loads((self.attempt / 'runner-manifest.json').read_text())
        state['config']['hermes_home'] = str(runner.LIVE_HERMES_HOME)
        (self.attempt / 'runner-manifest.json').write_text(json.dumps(state))
        with mock.patch.object(runner.subprocess, 'run', side_effect=self.fake), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(runner.main(['exec', '--attempt', str(self.attempt), '--', 'hermes', 'model']), 2)
        self.assertEqual(self.envs, [])

    def test_exec_can_keep_stdout_as_evidence_in_the_attempt_folder_only(self):
        with mock.patch.object(runner.subprocess, 'run', side_effect=self.fake) as run:
            runner.main(['exec', '--attempt', str(self.attempt), '--stdout', 'inbox.jsonl', '--', 'python', '-V'])
        self.assertEqual(Path(run.call_args.kwargs['stdout'].name), self.attempt / 'inbox.jsonl')
        for name in ('..\\x.jsonl', 'attempt.json', 'runner-manifest.json', 'steps.jsonl', 'other.jsonl'):
            with contextlib.redirect_stderr(io.StringIO()), \
                    mock.patch.object(runner.subprocess, 'run', side_effect=self.fake) as run:
                self.assertEqual(runner.main(['exec', '--attempt', str(self.attempt), '--stdout', name, '--',
                                              'python', '-V']), 2, name)
                run.assert_not_called()
        self.assertEqual(json.loads((self.attempt / 'runner-manifest.json').read_text())['config']['case'],
                         'JUDGE-EMAIL')

    def test_model_and_provider_credentials_never_reach_the_disposable_env(self):
        shell = {'OPENAI_API_KEY': 'k1', 'OPENAI_BASE_URL': 'u', 'ANTHROPIC_API_KEY': 'k2', 'ANTHROPIC_AUTH': 'a',
                 'OPENROUTER_API_KEY': 'k3', 'DEEPSEEK_API_KEY': 'k4', 'DeepSeek_Region': 'r',
                 'HF_TOKEN': 't', 'GITHUB_TOKEN': 't2', 'SOME_SECRET': 's', 'GEMINI_API_KEY': 'g',
                 'SSH_SIGNING_KEY': 'k5', 'DB_PASSWORD': 'p', 'AZURE_CREDENTIALS': 'c', 'AWS_REGION': 'r2',
                 'AWS_PROFILE': 'r3', 'GOOGLE_APPLICATION_CREDENTIALS': 'C:/x.json',
                 'ECH8_KEEP_ME': 'kept', 'HERMES_GIT_BASH_PATH': 'C:/git/bash.exe', 'HTTPS_PROXY': 'http://p:1',
                 'NO_PROXY': 'localhost', 'SystemRoot': 'C:/Windows'}
        kept = {'ECH8_KEEP_ME', 'HERMES_GIT_BASH_PATH', 'HTTPS_PROXY', 'NO_PROXY', 'SYSTEMROOT'}
        with mock.patch.dict(runner.os.environ, shell), \
                mock.patch.object(runner.subprocess, 'run', side_effect=self.fake):
            runner.main(['exec', '--attempt', str(self.attempt), '--', 'hermes', 'model'])
            direct = runner.env_for(self.config)
        for env in (self.envs[0], direct):
            names = {k.upper() for k in env}
            self.assertEqual({k.upper() for k in shell if k.upper() in names}, kept)
            self.assertIn('PATH', {k.upper() for k in env})
            self.assertEqual(env['HERMES_HOME'], self.config['hermes_home'])

    def test_every_printed_owner_step_goes_through_exec(self):
        out = self.prepare(self.config)
        steps = out.split('Then, ')[1].split('Evaluation')[0]
        commands = [line.strip().replace('ech8_run.py" ', 'ech8_run.py ')
                    for line in steps.splitlines() if line.startswith('      ')]
        own = ('ech8_run.py submit ', 'ech8_run.py bundle ', 'ech8_run.py teardown ')
        self.assertTrue(commands)
        for line in commands:
            if not any(word in line for word in own):
                attempt = subprocess.list2cmdline([self.config['attempt']])
                self.assertIn(f'ech8_run.py exec --attempt {attempt} --', line)
        self.assertIn('-- hermes gateway stop', steps)
        self.assertIn('-- hermes -p agentware-v15-work-intake gateway stop', steps)
        self.assertNotIn('set ', steps)
        self.assertNotIn('AGENTWARE_COMPOSE_PROJECT', out)
        position = {name: next(i for i, line in enumerate(commands) if test(line)) for name, test in (
            ('monitor stop', lambda line: 'monitor.py' in line and line.endswith('--stop')),
            ('watcher stop', lambda line: 'inbox.py' in line and line.endswith(' stop')),
            ('bundle', lambda line: 'ech8_run.py bundle ' in line))}
        self.assertLess(position['monitor stop'], position['bundle'])
        self.assertLess(position['watcher stop'], position['bundle'])


class RealPrepareTest(Base):
    """L3/M2: the non-dry path with Setup, enroll and Docker stubbed."""

    def stub(self, setup_effect=None):
        calls = []
        cfg = self.config

        def fake(cmd, **kwargs):
            calls.append((cmd, kwargs))
            self.assertEqual(kwargs.get('env', {}).get('HERMES_HOME'), cfg['hermes_home'], cmd)
            text = ' '.join(map(str, cmd))
            if cmd[:3] == ['docker', 'compose', 'ls']:
                return mock.Mock(returncode=0, stdout='[]', stderr='')
            if cmd[:2] == ['docker', 'ps']:
                return mock.Mock(returncode=0, stdout='', stderr='')
            if 'bootstrap.py' in text:
                manifest = json.loads((Path(cfg['attempt']) / 'runner-manifest.json').read_text())
                self.assertEqual(manifest['created'].get('compose_project'), cfg['compose_project'])  # before Setup
                if setup_effect:
                    raise setup_effect
                return mock.Mock(returncode=0, stdout='[6/6] Mailpit up\n      Mail endpoints: already names', stderr='')
            return mock.Mock(returncode=0, stdout='abc\n', stderr='')
        return calls, fake

    def setUp(self):
        super().setUp()
        self.config = self.cfg()

    def test_the_real_prepare_records_what_it_started(self):
        calls, fake = self.stub()
        with mock.patch.object(runner.subprocess, 'run', side_effect=fake), \
                mock.patch.object(runner, 'port_free', return_value=True), \
                mock.patch.dict(runner.os.environ, {'HERMES_HOME': str(runner.LIVE_HERMES_HOME)}), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(runner.prepare(self.config, dry=False), 0)
        manifest = json.loads((Path(self.config['attempt']) / 'runner-manifest.json').read_text())
        self.assertEqual(manifest['created']['compose_project'], self.config['compose_project'])
        self.assertEqual(manifest['created']['hermes_gateway'], self.config['hermes_home'])
        ran = [' '.join(map(str, c)) for c, _ in calls]
        self.assertTrue(any('enroll.py' in r for r in ran))
        self.assertIn('PREPARED', out.getvalue())

    def test_a_setup_timeout_leaves_the_project_recorded_for_teardown(self):
        calls, fake = self.stub(setup_effect=runner.subprocess.TimeoutExpired('bootstrap', 900))
        with mock.patch.object(runner.subprocess, 'run', side_effect=fake), \
                mock.patch.object(runner, 'port_free', return_value=True), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(runner.RunnerError):
            runner.prepare(self.config, dry=False)
        manifest = json.loads((Path(self.config['attempt']) / 'runner-manifest.json').read_text())
        self.assertEqual(manifest['created']['compose_project'], self.config['compose_project'])

    def test_the_hermes_store_is_opened_read_only(self):
        desk, home = Path(self.config['desk']), Path(self.config['hermes_home'])
        desk.mkdir()
        (desk / 'role-bindings.json').write_text(json.dumps({'roles': {'worker': {'session_id': 's', 'profile': 'default'}}}))
        home.mkdir()
        with contextlib.closing(sqlite3.connect(home / 'state.db')) as db:
            db.execute('create table session_admissions (target_session_id)')
            db.execute('create table messages (session_id)')
        seen = []
        real_connect = sqlite3.connect

        def connect(target, *args, **kwargs):
            seen.append((target, kwargs.get('uri')))
            return real_connect(target, *args, **kwargs)
        with mock.patch.object(runner.sqlite3, 'connect', side_effect=connect):
            runner.turns_readback(desk, home)
        self.assertTrue(seen and all(str(t).endswith('?mode=ro') and uri for t, uri in seen))


class FixtureSetTest(Base):
    """M3 and L5: the fixture folder must hold exactly its pinned files; the composer must still match."""

    def test_a_missing_or_unpinned_file_is_refused(self):
        pins = runner.manifest_pins()
        extra = dict(pins, **{runner.COMMON_RECORDS + '/missing.csv': '0' * 64})
        with self.assertRaises(runner.RunnerError) as caught:
            runner.pinned_tree(runner.COMMON_RECORDS, extra)
        self.assertIn('missing.csv', str(caught.exception))
        fewer = {k: v for k, v in pins.items() if not k.endswith('records/PO-P3-JUDGE-SAMPLE-EMAIL/dock-count.csv')}
        with self.assertRaises(runner.RunnerError):
            runner.pinned_tree(runner.COMMON_RECORDS, fewer)

    def test_composed_inputs_are_refused_if_the_composer_no_longer_reproduces_the_frozen_email(self):
        with mock.patch.object(runner, 'composed_email', return_value=b'changed'), self.assertRaises(runner.RunnerError):
            runner.case_inputs('C05-05', runner.manifest_pins())


class SubmitFailureTest(Base):
    """L2: an SMTP failure after connecting is uncertain and never resent; a refused connection sent nothing."""

    def setUp(self):
        super().setUp()
        self.config = self.cfg()
        self.prepare(self.config)
        (Path(self.config['desk']) / '.inbox-watch.json').write_text(json.dumps({'mailbox': runner.MAILBOX}))
        self.attempt = Path(self.config['attempt'])

    def smtp(self, connect_error=None, send_error=None):
        class FakeSMTP:
            def __init__(self, host, port, timeout, local_hostname=None):
                if connect_error:
                    raise connect_error

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def sendmail(self, *args):
                raise send_error
        return FakeSMTP

    def submits(self):
        return [s for s in runner.read_steps(self.attempt) if s['step'] == 'submit']

    def test_a_refused_connection_sends_nothing_and_may_be_retried(self):
        with mock.patch.object(runner.smtplib, 'SMTP', self.smtp(connect_error=ConnectionRefusedError())), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(runner.RunnerError):
            runner.submit(self.attempt, dry=False)
        self.assertEqual(self.submits(), [])

    def test_a_failure_after_connecting_is_uncertain_and_never_resent(self):
        with mock.patch.object(runner.smtplib, 'SMTP', self.smtp(send_error=runner.smtplib.SMTPServerDisconnected())), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runner.submit(self.attempt, dry=False), 1)
            with self.assertRaises(runner.RunnerError):
                runner.submit(self.attempt, dry=False)
        self.assertEqual([s['outcome'] for s in self.submits()], ['uncertain'])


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


class BundleBase(Base):
    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), StubMailpit)
        StubMailpit.messages = {'m1': (DOUBLE / 'mail' / '001.eml').read_bytes(),
                                'm2': (DOUBLE / 'mail' / '002.eml').read_bytes()}
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def fake_finished_desk(self, cfg, destination_proof=False):
        """The selftest pass double's desk as a finished run, a Hermes store and an owner ledger."""
        desk, home = Path(cfg['desk']), Path(cfg['hermes_home'])
        shutil.copytree(DOUBLE / 'desk', desk, dirs_exist_ok=True)
        if destination_proof:  # what ECH-6 reply.py check records on unique destination evidence
            copy = StubMailpit.messages['m2']
            (desk / 'output' / 'replies').mkdir(parents=True, exist_ok=True)
            (desk / 'output' / 'replies' / '000001-destination.eml').write_bytes(copy)
            path = desk / 'output' / 'receiving-ledger.json'
            ledger = json.loads(path.read_text())
            [shipment] = ledger['shipments'].values()
            shipment['submissions'][0]['reply']['destination'] = {
                'unique': True, 'copy': 'output/replies/000001-destination.eml', 'sha256': runner.sha256(copy)}
            path.write_text(json.dumps(ledger))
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

    def throwaway_key(self, reply_status) -> dict:
        key = json.loads((DOUBLE.parent / 'key.json').read_text())
        key['case_id'] = 'JUDGE-EMAIL'
        key['fixtures'][runner.JUDGE_MAIL] = runner.manifest_pins()[runner.JUDGE_MAIL]
        [csv_check] = [c for c in key['checks'] if c['id'] == 'csv']
        csv_check['value'] = reply_status
        key['checks'] += [
            {'id': 'turn trace', 'kind': 'text', 'path': 'turns.jsonl', 'value': 'SHIP-P3-JUDGE-SAMPLE-EMAIL'},
            {'id': 'owner stop', 'kind': 'json_where', 'path': 'owner-ledger.json', 'pointer': 'applied',
             'where': {'action': 'stop'}, 'count_op': 'eq', 'count': 1},
            {'id': 'one submit', 'kind': 'jsonl', 'path': 'steps.jsonl', 'where': {'step': 'submit'}, 'value': 1},
            {'id': 'archived email ends with the submitted bytes', 'kind': 'items', 'folder': 'originals',
             'message_id': '<p3-judge-sample@agentware.test>', 'file': 'message.eml',
             'endswith_file': 'fixture/' + runner.JUDGE_MAIL}]
        path = self.root / 'keys' / 'JUDGE-EMAIL.json'  # a throwaway key in a temp folder, never a private one
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(key))
        return json.loads(path.read_text())

    def finished(self, destination_proof=False, port=None):
        cfg = self.cfg(http_port=port or self.server.server_address[1])
        self.prepare(cfg)
        self.fake_finished_desk(cfg, destination_proof)
        attempt = Path(cfg['attempt'])
        runner.log_step(attempt, 'submit', input=1, method='smtp', outcome='accepted')
        (attempt / 'inbox.jsonl').write_text(json.dumps({'saved': ['000001']}) + '\n')
        return cfg, attempt

    def bundle(self, attempt):
        with contextlib.redirect_stdout(io.StringIO()):
            return runner.bundle(attempt)


class BundleTest(BundleBase):
    def test_bundle_collects_what_ech5_eval_reads_and_it_passes(self):
        cfg, attempt = self.finished()
        with mock.patch.dict(runner.os.environ, {'HERMES_HOME': str(runner.LIVE_HERMES_HOME)}):
            real_run = runner.subprocess.run
            envs = []

            def watch(cmd, **kwargs):
                envs.append(kwargs.get('env', {}).get('HERMES_HOME'))
                return real_run(cmd, **kwargs)
            with mock.patch.object(runner.subprocess, 'run', side_effect=watch):
                self.assertEqual(self.bundle(attempt), 0)
        self.assertEqual(set(envs), {cfg['hermes_home']})
        bundle = attempt / 'bundle'
        for name in ('attempt.json', 'steps.jsonl', 'turns.jsonl', 'owner-ledger.json', 'run-report.csv', 'inbox.jsonl',
                     'mail/001.eml', 'mail/002.eml', 'desk/output/receiving-ledger.json', 'fixture/' + runner.JUDGE_MAIL):
            self.assertTrue((bundle / name).is_file(), name)
        self.assertFalse((attempt / 'bundle.tmp').exists())
        self.assertEqual((bundle / 'mail' / '001.eml').read_bytes(), StubMailpit.messages['m1'])  # oldest first
        turns = [json.loads(line) for line in (bundle / 'turns.jsonl').read_text().splitlines()]
        self.assertEqual(sorted({(t['kind'], t['role']) for t in turns}),
                         [('admission', 'intake'), ('admission', 'worker'), ('message', 'intake'), ('message', 'worker')])
        self.assertEqual([s['outcome'] for s in runner.read_steps(attempt) if s['step'] == 'bundle'], ['clean'])
        with self.assertRaises(runner.RunnerError):
            self.bundle(attempt)  # a clean bundle is written once
        # The double's ledger is a pre-ECH-6 receipt with no destination proof: run-report.csv says "uncertain".
        key = self.throwaway_key('uncertain')
        result = ech5_eval.evaluate(bundle, key)
        self.assertEqual([c for c in result['checks'] if c['result'] != 'pass'], [])
        self.assertEqual(result['verdict'], 'pass')
        # the runner never fills the evidence class, so a native-only key caps it until the operator does
        self.assertEqual(ech5_eval.evaluate(bundle, dict(key, require_label=['native', 'live']))['verdict'], 'partial')

    def test_a_destination_proof_ledger_yields_a_sent_row(self):
        cfg, attempt = self.finished(destination_proof=True)
        self.assertEqual(self.bundle(attempt), 0)
        result = ech5_eval.evaluate(attempt / 'bundle', self.throwaway_key('sent'))
        self.assertEqual([c for c in result['checks'] if c['result'] != 'pass'], [])

    def test_a_mailpit_failure_writes_unavailable_and_a_retry_replaces_the_incomplete_bundle(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            dead = probe.getsockname()[1]
        cfg, attempt = self.finished(port=dead)
        self.assertEqual(self.bundle(attempt), 1)
        self.assertTrue((attempt / 'bundle' / 'mail' / 'UNAVAILABLE').is_file())
        self.assertEqual(list((attempt / 'bundle' / 'mail').glob('*.eml')), [])
        self.assertEqual(runner.read_steps(attempt)[-1]['outcome'], 'incomplete')
        state = json.loads((attempt / 'runner-manifest.json').read_text())
        state['created']['compose_project'] = cfg['compose_project']
        (attempt / 'runner-manifest.json').write_text(json.dumps(state))
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(runner.RunnerError):
            runner.teardown(attempt, dry=True)  # no clean bundle yet: the Mailpit volume is still evidence
        state['config']['http_port'] = self.server.server_address[1]
        (attempt / 'runner-manifest.json').write_text(json.dumps(state))
        (Path(cfg['desk']) / 'mail.json').write_text(json.dumps(runner.mail_json(state['config'])))
        (attempt / 'bundle.tmp').mkdir()  # a crashed earlier run's leftovers are discarded
        self.assertEqual(self.bundle(attempt), 0)
        self.assertTrue((attempt / 'bundle.incomplete-1' / 'mail' / 'UNAVAILABLE').is_file())  # shelved, not deleted
        self.assertEqual(len(list((attempt / 'bundle' / 'mail').glob('*.eml'))), 2)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            runner.teardown(attempt, dry=True)
        self.assertIn('down -v', out.getvalue())

    def test_bundle_refuses_a_manifest_pointing_at_live_values(self):
        cfg, attempt = self.finished()
        state = json.loads((attempt / 'runner-manifest.json').read_text())
        state['config']['desk'] = str(runner.LIVE_DESK)
        (attempt / 'runner-manifest.json').write_text(json.dumps(state))
        with self.assertRaises(runner.RunnerError):
            self.bundle(attempt)


class TeardownTest(BundleBase):
    def setUp(self):
        super().setUp()
        self.config, self.attempt = self.finished()

    def edit(self, **changes):
        state = json.loads((self.attempt / 'runner-manifest.json').read_text())
        for key, value in changes.items():
            section, field = key.split('__')
            state[section][field] = value
        (self.attempt / 'runner-manifest.json').write_text(json.dumps(state))

    def teardown(self, **kw):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = runner.teardown(self.attempt, **kw)
        return code, out.getvalue()

    def test_teardown_touches_only_what_prepare_created(self):
        code, out = self.teardown(dry=True)
        self.assertNotIn('docker compose', out)  # the dry prepare started no Mailpit
        self.edit(created__compose_project=self.config['compose_project'])
        self.assertEqual(self.bundle(self.attempt), 0)
        code, out = self.teardown(dry=True)
        self.assertIn('docker compose -p ech8-judge-email-d1 ', out)
        self.assertNotIn('agentware-v15-ethos', out)
        self.edit(config__compose_project='AGENTWARE-V15-ETHOS')
        with self.assertRaises(runner.RunnerError):
            self.teardown(dry=True)
        self.edit(config__compose_project='other-project', created__compose_project='other-project')
        with self.assertRaises(runner.RunnerError):
            self.teardown(dry=True)

    def test_down_needs_a_clean_bundle_or_force(self):
        self.edit(created__compose_project=self.config['compose_project'])
        with self.assertRaises(runner.RunnerError):
            self.teardown(dry=True)
        code, out = self.teardown(dry=True, force=True)
        self.assertIn('down -v', out)

    def test_a_clean_step_without_the_bundle_folder_is_refused(self):
        self.edit(created__compose_project=self.config['compose_project'])
        runner.log_step(self.attempt, 'bundle', outcome='clean')  # e.g. a hand-edited or older steps.jsonl
        with self.assertRaises(runner.RunnerError):
            self.teardown(dry=True)

    def test_a_failed_rename_logs_no_clean_bundle_and_teardown_keeps_the_mailbox(self):
        self.edit(created__compose_project=self.config['compose_project'])
        real_rename = Path.rename

        def locked(path, target):
            if Path(target).name == 'bundle':
                raise PermissionError('locked by a scanner')
            return real_rename(path, target)
        with mock.patch.object(runner.Path, 'rename', autospec=True, side_effect=locked), \
                self.assertRaises(runner.RunnerError):
            self.bundle(self.attempt)
        self.assertFalse((self.attempt / 'bundle').exists())
        self.assertNotIn('clean', [s.get('outcome') for s in runner.read_steps(self.attempt) if s['step'] == 'bundle'])
        with self.assertRaises(runner.RunnerError):
            self.teardown(dry=True)
        self.assertEqual(self.bundle(self.attempt), 0)  # a retry discards bundle.tmp and finishes
        self.assertEqual([s['outcome'] for s in runner.read_steps(self.attempt) if s['step'] == 'bundle'][-1], 'clean')
        code, out = self.teardown(dry=True)
        self.assertIn('down -v', out)

    def test_teardown_checks_identities_and_reports_a_failed_down(self):
        self.edit(created__compose_project=self.config['compose_project'])
        self.assertEqual(self.bundle(self.attempt), 0)
        envs = []

        def fake(cmd, **kwargs):
            envs.append(kwargs['env']['HERMES_HOME'])
            return mock.Mock(returncode=1 if 'down' in cmd else 0, stdout='', stderr='boom')
        with mock.patch.object(runner.subprocess, 'run', side_effect=fake), \
                mock.patch.dict(runner.os.environ, {'HERMES_HOME': str(runner.LIVE_HERMES_HOME)}):
            code, out = self.teardown(dry=False)
        self.assertEqual(code, 1)
        self.assertEqual(set(envs), {self.config['hermes_home']})
        self.edit(config__owner_home=str(runner.LIVE_OWNER_HOME))
        with self.assertRaises(runner.RunnerError):
            self.teardown(dry=True)


if __name__ == '__main__':
    unittest.main()
