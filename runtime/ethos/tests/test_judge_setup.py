"""The judge setup path: Setup output, pinned packages, enroll.py's dry run and readback, the sample.

No Hermes, Docker, network or model is used: Hermes calls and SMTP are replaced by fakes.
"""
import argparse
import contextlib
import email
import hashlib
import importlib.util
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from email import policy
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
ETHOS = REPO / 'runtime' / 'ethos'
sys.path.insert(0, str(ETHOS))
from role_notes import validate_bindings  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(f'{name}_under_test', REPO / 'setup' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bootstrap, enroll, sample = load('bootstrap'), load('enroll'), load('sample')
SIDS = {role: 'local-' + f'{i:064x}' for i, role in enumerate(enroll.ROLES, 1)}


class Scratch(unittest.TestCase):
    def setUp(self):
        scratch = Path(os.environ.get('TMPDIR') or tempfile.gettempdir()).resolve()
        self.assertFalse(scratch.is_relative_to(REPO))
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.desk = Path(tmp.name) / 'desk'

    def prepared_desk(self):
        bootstrap.prepare_desk(self.desk, dry_run=False)
        return self.desk


class SetupOutputTest(Scratch):
    def test_no_carriage_returns_in_setup_sources_readme_or_printed_steps(self):
        for path in [REPO / 'README.md', REPO / 'Setup.cmd', *sorted((REPO / 'setup').rglob('*.py'))]:
            body = path.read_bytes().replace(b'\r\n', b'\n')
            self.assertNotIn(b'\r', body, path)
        steps = bootstrap.next_steps(self.desk, {'http': '127.0.0.1:57395', 'smtp': '127.0.0.1:57394'})
        self.assertNotIn('\r', steps)
        self.assertIn(f'{self.desk.as_posix()}', steps)
        self.assertIn(Path(sys.executable).as_posix(), steps)
        for needed in ('setup/enroll.py', 'setup/sample.py', 'inbox.py', ' watch', '--mailbox receiving-desk@agentware.local',
                       'monitor.py', '--supervise', 'hermes model', 'hermes -p agentware-v15-work-intake model',
                       'http://127.0.0.1:57395'):
            self.assertIn(needed, steps)
        self.assertNotIn(' scan', steps)

    def test_desk_gets_records_role_folders_and_every_listed_skill(self):
        made = bootstrap.prepare_desk(self.desk, dry_run=True)
        self.assertFalse(self.desk.exists())
        self.prepared_desk()
        for rel in ('records', 'roles/director', 'roles/continuity', 'roles/intake', 'operator/receiving/reply.py',
                    'operator/resilience/WORK_ORDER.md', 'operator/calendar/invite.py'):
            self.assertTrue((self.desk / rel).exists(), rel)
        self.assertEqual(len(made), len([p for p in self.desk.rglob('*') if p.is_file()]) + len(bootstrap.DESK_DIRS))
        self.assertEqual(bootstrap.prepare_desk(self.desk, dry_run=False), [])

    def test_repository_pieces_and_fixture_hashes(self):
        self.assertGreater(bootstrap.check_repo_pieces(), 20)


class RequirementsTest(Scratch):
    def test_pins_are_exact_and_installed_here(self):
        pins = bootstrap.requirements()
        self.assertEqual(pins, {'websockets': '16.0', 'tzdata': '2026.2'})
        self.assertIn('websockets', bootstrap.check_packages(install=False))

    def test_a_missing_package_names_the_step_and_the_pip_command(self):
        self.desk.mkdir(parents=True)
        fake = self.desk / 'requirements.txt'
        fake.write_text('# test\nnot_a_real_package_for_ethos==1.0\n', encoding='utf-8')
        with mock.patch.object(bootstrap, 'REQUIREMENTS', fake):
            self.assertEqual(bootstrap.check_packages(install=False, dry_run=True),
                             'would install not_a_real_package_for_ethos==1.0')
            with self.assertRaises(bootstrap.SetupError) as caught:
                bootstrap.check_packages(install=False)
        self.assertEqual(caught.exception.step, 'Python packages')
        self.assertIn('-m pip install -r', caught.exception.action)
        self.assertIn(Path(sys.executable).as_posix(), caught.exception.action)

    def test_setup_cmd_requires_64_bit_python_312_and_prefers_python(self):
        text = (REPO / 'Setup.cmd').read_text(encoding='utf-8')
        self.assertIn('sys.version_info >= (3, 12) and sys.maxsize > 2**32', text)
        self.assertLess(text.index('python -c "%CHECK%"'), text.index('py -3 -c "%CHECK%"'))


def fake_hermes(argv, **_):
    out = 'Hermes Agent v0.23.4 (2026.9.24) · stable' if '--version' in argv else ''
    return subprocess.CompletedProcess(argv, 0, out, '')


class EnrollDryRunTest(Scratch):
    def dry_run(self, *extra):
        out = io.StringIO()
        with mock.patch.object(enroll.shutil, 'which', return_value='hermes'), \
                mock.patch.object(enroll.subprocess, 'run', side_effect=fake_hermes) as run, \
                contextlib.redirect_stdout(out):
            code = enroll.main(['--desk', str(self.desk), '--dry-run', *extra])
        return code, out.getvalue(), run

    def test_dry_run_prints_every_step_and_changes_nothing(self):
        self.prepared_desk()
        before = sorted(p.relative_to(self.desk) for p in self.desk.rglob('*'))
        code, out, run = self.dry_run()
        self.assertEqual(code, 0, out)
        self.assertEqual(before, sorted(p.relative_to(self.desk) for p in self.desk.rglob('*')))
        for call in run.call_args_list:  # only `hermes --version` and the read-only `python` probe ran
            argv = ' '.join(map(str, call.args[0]))
            self.assertTrue(argv == 'hermes --version' or 'import sys' in argv, argv)
        for needed in ('hermes profile create agentware-v15-work-intake --no-alias',
                       'config set approvals.mode smart', 'config set agent.max_turns unlimited',
                       'hermes gateway ensure --json', 'hermes -p agentware-v15-work-intake gateway ensure --json',
                       'session.create {"title": "ETHOS Worker (v15)", "source": "cli"',
                       '"provider": "openrouter", "model": "deepseek/deepseek-v4.1-flash", "reasoning": "high"',
                       '"toolsets": ["file"]', 'role_notes.py', '--qualified', 'TASK_BOUNDARY.md',
                       'plugins.entries.ethos-role-scope.settings.ethos_runtime',
                       'plugins.entries.ethos-role-scope.settings.continuity_session_id',
                       'plugins.entries.ethos-intake-scope.settings.order_notice false',
                       'plugins enable ethos-role-scope --no-allow-tool-override',
                       '-p agentware-v15-work-intake plugins enable ethos-intake-scope',
                       'sessions refresh-prompts --session', 'owner/sender-policy.json', 'objectives.py',
                       'DRY RUN complete'):
            self.assertIn(needed, out)
        self.assertEqual(out.count('session.create'), 4)
        self.assertEqual(out.count('refresh-prompts'), 4)
        self.assertNotIn('api_key', out.lower())

    def test_route_is_a_parameter(self):
        self.prepared_desk()
        code, out, _ = self.dry_run('--provider', 'openai-api', '--model', 'gpt-x', '--reasoning', 'xhigh')
        self.assertEqual(code, 0)
        self.assertIn('"provider": "openai-api", "model": "gpt-x", "reasoning": "xhigh"', out)

    def test_refuses_an_unprepared_or_already_enrolled_desk(self):
        self.desk.mkdir(parents=True)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(self.dry_run()[0], 1)
        self.prepared_desk()
        (self.desk / 'role-bindings.json').write_text('{}')
        with contextlib.redirect_stderr(err):
            self.assertEqual(self.dry_run()[0], 1)
        self.assertIn('already enrolled', err.getvalue())


class EnrollReadbackTest(Scratch):
    """Readback rows become role-bindings.json that role_notes accepts against the written route plan."""

    def setUp(self):
        super().setUp()
        self.prepared_desk()
        args = argparse.Namespace(
            desk=str(self.desk), dry_run=False, provider='openrouter', model='deepseek/deepseek-v4.1-flash',
            reasoning='high', intake_profile=enroll.INTAKE_PROFILE, mailbox=enroll.DESK_MAILBOX,
            known_sender_domain=[enroll.SAMPLE_SENDER_DOMAIN], held_notes=False)
        self.enrollment = enroll.Enrollment(args)
        self.homes = {}
        for profile in ('default', enroll.INTAKE_PROFILE):
            home = self.desk.parent / 'hermes' / profile
            home.mkdir(parents=True)
            with contextlib.closing(sqlite3.connect(home / 'state.db')) as db, db:
                db.execute('create table sessions (id text, session_key text)')
                for role, sid in SIDS.items():
                    if (role == 'intake') == (profile != 'default'):
                        name = 'main' if profile == 'default' else profile
                        db.execute('insert into sessions values (?, ?)', (sid, f'agent:{name}:local:dm:{sid}'))
            self.homes[profile] = home

    def info(self, role, **change):
        tools = {'file': ['patch', 'read_file', 'search_files', 'write_file']}
        if role != 'intake':
            tools['terminal'] = ['terminal']
        info = {'model': 'deepseek/deepseek-v4.1-flash', 'provider': 'openrouter', 'reasoning_effort': 'high',
                'source': 'cli', 'title': enroll.TITLES[role], 'cwd': self.enrollment.cwd(role).as_posix(), 'tools': tools}
        info.update(change)
        return info

    def readback(self, role, **change):
        with mock.patch.object(self.enrollment, 'profile_home', side_effect=lambda p: self.homes[p]),                 contextlib.redirect_stdout(io.StringIO()):
            return self.enrollment.readback(role, self.enrollment.profiles[role], self.enrollment.cwd(role),
                                            SIDS[role], self.info(role, **change), 0)

    def test_readback_rows_satisfy_role_notes(self):
        rows = {role: self.readback(role) for role in enroll.ROLES}
        self.assertEqual(rows['worker']['route'], f'agent:main:local:dm:{SIDS["worker"]}')
        self.assertEqual(rows['intake']['tools'], ['patch', 'read_file', 'search_files', 'write_file'])
        with contextlib.redirect_stdout(io.StringIO()):
            self.enrollment.write_bindings(rows)
        routes = json.loads((self.desk / 'role-routes.json').read_bytes())
        bindings = json.loads((self.desk / 'role-bindings.json').read_bytes())
        self.assertEqual(set(validate_bindings(self.desk, routes, bindings)), set(enroll.ROLES))
        done = subprocess.run([sys.executable, '-B', str(ETHOS / 'objectives.py'), '--root', str(self.desk), 'init',
                               '--mode', 'rolling', '--objective', 'x'], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        done = subprocess.run([sys.executable, '-B', str(ETHOS / 'role_notes.py'), '--root', str(self.desk),
                               '--bindings', str(self.desk / 'role-bindings.json'),
                               '--routes', str(self.desk / 'role-routes.json'), '--qualified'],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('openrouter', (self.desk / 'roles/intake/AGENTS.md').read_text(encoding='utf-8'))

    def test_any_mismatch_is_refused(self):
        for role, change in (('worker', {'model': 'other'}), ('director', {'provider': 'openai-api'}),
                             ('continuity', {'reasoning_effort': 'low'}), ('worker', {'cwd': 'C:/elsewhere'}),
                             ('intake', {'tools': {'file': ['read_file'], 'terminal': ['terminal']}}),
                             ('director', {'title': 'Another chat'})):
            with self.subTest(role=role, change=change), self.assertRaises(enroll.EnrollError):
                self.readback(role, **change)


class SampleTest(Scratch):
    def enrolled(self, mailbox='receiving-desk@agentware.local', smtp_host='127.0.0.1'):
        self.prepared_desk()
        (self.desk / 'current-objectives.json').write_text('{}', encoding='utf-8')
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_host': smtp_host, 'smtp_port': 57394,
                                                         'mailpit_http': 'http://127.0.0.1:57395'}))
        if mailbox:
            (self.desk / '.inbox-watch.json').write_text(json.dumps({'mailbox': mailbox}))

    def send(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sample.smtplib, 'SMTP') as smtp, contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = sample.main(['--desk', str(self.desk)])
        return code, smtp, out.getvalue() + err.getvalue()

    def test_fixture_bytes_go_to_records_and_the_attachment(self):
        self.enrolled()
        code, smtp, out = self.send()
        self.assertEqual(code, 0, out)
        self.assertEqual(smtp.call_args.args, ('127.0.0.1', 57394))
        message = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
        message = email.message_from_bytes(message.as_bytes(), policy=policy.default)
        self.assertEqual(message['To'], 'receiving-desk@agentware.local')
        self.assertIn('kestrel-fasteners.test', message['From'])
        (part,) = list(message.iter_attachments())
        slip = (sample.CASE / sample.SLIP).read_bytes()
        self.assertEqual(part.get_payload(decode=True), slip)
        for name in sample.OWNER_RECORDS:
            copied = (self.desk / 'records' / sample.PO / Path(name).name).read_bytes()
            self.assertEqual(copied, (sample.CASE / name).read_bytes())
        sums = (sample.CASE / 'SHA256SUMS').read_text(encoding='utf-8')
        self.assertIn(hashlib.sha256(slip).hexdigest(), sums)
        self.assertNotIn('web', out.lower().replace('web ui', ''))
        self.assertEqual(self.send()[0], 0)  # records are kept when the bytes match

    def test_needs_the_watcher_and_a_loopback_mailpit(self):
        self.enrolled(mailbox=None)
        code, smtp, out = self.send()
        self.assertEqual(code, 1)
        self.assertIn('watch', out)
        smtp.assert_not_called()
        (self.desk / '.inbox-watch.json').write_text(json.dumps({'mailbox': 'receiving-desk@agentware.local'}))
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_host': 'smtp.example.com', 'smtp_port': 25}))
        code, smtp, out = self.send()
        self.assertEqual(code, 1)
        self.assertIn('loopback', out)
        smtp.assert_not_called()

    def test_check_is_read_only_and_reports_progress(self):
        self.enrolled()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(sample.main(['--desk', str(self.desk), '--check']), 3)
        self.assertIn('Not finished yet', out.getvalue())
        self.assertFalse((self.desk / 'records' / sample.PO).exists())


if __name__ == '__main__':
    unittest.main()
