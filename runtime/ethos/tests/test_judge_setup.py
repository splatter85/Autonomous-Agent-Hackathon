"""The judge setup path: Setup output, pinned packages, enroll.py's dry run, readback and resume, the sample.

No Hermes, Docker, network or model is used: Hermes calls, the gateway and SMTP are replaced by fakes.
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
REAL_RUN = subprocess.run


class Scratch(unittest.TestCase):
    def setUp(self):
        scratch = Path(os.environ.get('TMPDIR') or tempfile.gettempdir()).resolve()
        self.assertFalse(scratch.is_relative_to(REPO))
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.desk = Path(tmp.name) / 'desk'
        self.intake = enroll.intake_identity.new_profile(self.desk)

    def prepared_desk(self):
        bootstrap.prepare_desk(self.desk, dry_run=False)
        return self.desk

    def from_repo(self):
        """Run from the repository folder, as README step 4 does, and give the desk as a relative path."""
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(REPO)
        relative = os.path.relpath(self.desk, REPO)
        self.assertTrue(relative.startswith('..'), relative)
        return relative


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
            self.assertIn(needed.replace('agentware-v15-work-intake', self.intake), steps)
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

    def test_preflight_lists_only_prerequisites_for_the_selected_mailbox(self):
        for compose in (False, True):
            with self.subTest(compose=compose):
                args = ['--desk', str(self.desk), '--dry-run']
                if compose:
                    args += ['--compose-project', 'legacy-fixture']
                out = io.StringIO()
                with (mock.patch.dict(os.environ, {'AGENTWARE_COMPOSE_PROJECT': ''}),
                      mock.patch.object(bootstrap.shutil, 'which', return_value=None),
                      mock.patch.object(bootstrap, 'missing_packages', return_value=['tzdata']),
                      contextlib.redirect_stdout(out), contextlib.redirect_stderr(out)):
                    code = bootstrap.main(args)
                text = out.getvalue()
                self.assertNotEqual(code, 0)
                self.assertIn(f'Preflight: {3 if compose else 2} prerequisites are missing', text)
                self.assertIn('packages tzdata', text)
                self.assertIn('Hermes: install Hermes Agent', text)
                self.assertEqual('Docker: install Docker Desktop' in text, compose)
                self.assertLess(text.index('Preflight'), text.index('[1/6]'))
                self.assertIn('the hermes command was not found on PATH', text)

    def test_preflight_is_quiet_for_one_gap_or_none(self):
        with mock.patch.object(bootstrap, 'missing_packages', return_value=[]),                 mock.patch.object(bootstrap.shutil, 'which', side_effect=lambda n: None if n == 'docker' else n):
            self.assertEqual(len(bootstrap.preflight(False)), 1)
            self.assertEqual(bootstrap.preflight(True), [])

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
        self.assertIn(r'setup\find_python.cmd" --console', text)
        probe = (REPO / 'setup/guided_runtime.py').read_text(encoding='utf-8')
        self.assertIn('sys.version_info < (3, 12)', probe)
        self.assertIn('sys.maxsize <= 2**32', probe)


class FakeHermes:
    """Stands in for the `hermes` command: profiles, plugin settings and the configured provider."""

    def __init__(self, homes=None, profiles=(), settings=None, provider='openrouter', fail=None):
        self.homes, self.profiles, self.provider, self.fail = homes or {}, set(profiles), provider, fail
        self.settings = {key: dict(value) for key, value in (settings or {}).items()}
        self.calls = []

    def __call__(self, argv, **kwargs):
        argv = [str(a) for a in argv]
        if argv[0] == sys.executable:  # objectives.py, role_notes.py and the worker-python probe really run
            return REAL_RUN(argv, **kwargs)
        self.calls.append(argv)
        rest, profile = argv[1:], 'default'
        if rest[:1] == ['-p']:
            profile, rest = rest[1], rest[2:]

        def done(code=0, out=''):
            return subprocess.CompletedProcess(argv, code, out, '' if code == 0 else 'simulated failure')
        if self.fail and self.fail in ' '.join(argv):
            self.fail = None
            return done(1)
        if rest == ['--version']:
            return done(0, 'Hermes Agent v0.23.4 (2026.9.24) · stable')
        if rest[:2] == ['profile', 'show']:
            return done(0 if rest[2] in self.profiles else 1)
        if rest[:2] == ['profile', 'create']:
            self.profiles.add(rest[2])
        elif rest[:2] == ['config', 'get']:
            if rest[2] == 'model.provider':
                return done(0, json.dumps(self.provider)) if self.provider else done(1)
            value = self.settings.get((profile, rest[2]))
            return done(0, json.dumps(value)) if value is not None else done(1, 'Config key not set')
        elif rest[:2] == ['config', 'path']:
            return done(0, str(self.homes[profile] / 'config.yaml'))
        elif rest[:2] == ['config', 'set'] and rest[2].startswith('plugins.entries.'):
            group, _, field = rest[2].rpartition('.')
            self.settings.setdefault((profile, group), {})[field] = rest[3]
        return done()


def which(name):
    return 'hermes' if name == 'hermes' else sys.executable


class EnrollDryRunTest(Scratch):
    def dry_run(self, *extra, fake=None, desk=None):
        out, err = io.StringIO(), io.StringIO()
        fake = fake or FakeHermes()
        with mock.patch.object(enroll.shutil, 'which', side_effect=which), \
                mock.patch.object(enroll.subprocess, 'run', side_effect=fake), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = enroll.main(['--desk', str(desk or self.desk), '--dry-run', *extra])
        return code, out.getvalue() + err.getvalue(), fake

    def test_dry_run_prints_every_step_and_changes_nothing(self):
        self.prepared_desk()
        before = sorted(p.relative_to(self.desk) for p in self.desk.rglob('*'))
        code, out, fake = self.dry_run()
        self.assertEqual(code, 0, out)
        self.assertEqual(before, sorted(p.relative_to(self.desk) for p in self.desk.rglob('*')))
        for argv in fake.calls:  # only read-only Hermes queries ran
            self.assertTrue(argv[1:] == ['--version'] or (argv[1:3] == ['-p', 'default'] and
                            argv[3:5] in (['profile', 'show'], ['config', 'get'])), argv)
        self.assertIn(['hermes', '-p', 'default', 'profile', 'show', self.intake], fake.calls)
        self.assertNotIn('hermes -p default config set compression.', out)
        for needed in ('hermes -p default profile create agentware-v15-work-intake --no-alias',
                       'config set approvals.mode smart', 'config set agent.max_turns unlimited',
                       '-p agentware-v15-work-intake config set compression.proactive_prune_tokens 40000',
                       'config set compression.proactive_prune_min_result_chars 1500',
                       'config set compression.threshold_tokens 200000',
                       '-p agentware-v15-work-intake config set compression.in_place true',
                       'config set auxiliary.background_review.enabled false',
                       '"title": "ETHOS Worker (v15)", "source": "cli"', '"reasoning": "medium"}',
                       'would write: operator/runtime.json',
                       'hermes -p default gateway ensure --json', 'hermes -p agentware-v15-work-intake gateway ensure --json',
                       'session.create {"title": "ETHOS Worker (v15)", "source": "cli"',
                       '"provider": "openrouter", "model": "deepseek/deepseek-v4.1-flash", "reasoning": "high"',
                       '"toolsets": ["file"]', 'role_notes.py', 'held (standby)', 'TASK_BOUNDARY.md',
                       'plugins.entries.ethos-intake-scope.settings.order_notice false',
                       'role guard: not installed',
                       '-p agentware-v15-work-intake plugins enable ethos-intake-scope',
                       'sessions refresh-prompts --session', 'owner/sender-policy.json', 'objectives.py',
                       'role-routes.json is the route authority', 'DRY RUN complete'):
            self.assertIn(needed.replace('agentware-v15-work-intake', self.intake)
                          .replace('ETHOS Worker (v15)"', 'ETHOS Worker (v15) [' + self.intake.removeprefix('desk-intake-') + ']"'), out)
        (notes_line,) = [line for line in out.splitlines() if 'role_notes.py' in line]
        self.assertNotIn('--qualified', notes_line)
        self.assertNotIn('WARNING', out)
        self.assertLess(out.index('plugins enable ethos-intake-scope'), out.index('role_notes.py'))
        self.assertEqual(out.count('session.create'), 4)
        self.assertEqual(out.count('refresh-prompts'), 4)
        self.assertNotIn('api_key', out.lower())
        # By default the optional role guard is neither queried, configured nor enabled (owner decision 2026-11-29).
        self.assertNotIn('ethos-role-scope', out)
        self.assertFalse([argv for argv in fake.calls if any('ethos-role-scope' in a for a in argv)])

    def test_role_guard_is_an_explicit_opt_in(self):
        self.prepared_desk()
        code, out, fake = self.dry_run('--role-guard')
        self.assertEqual(code, 0, out)
        self.assertIn(['hermes', '-p', 'default', 'config', 'get', 'plugins.entries.ethos-role-scope.settings', '--json'], fake.calls)
        for needed in ('plugins.entries.ethos-role-scope.settings.ethos_runtime',
                       'plugins.entries.ethos-role-scope.settings.continuity_session_id',
                       'plugins enable ethos-role-scope --no-allow-tool-override',
                       '-p agentware-v15-work-intake plugins enable ethos-intake-scope'):
            self.assertIn(needed.replace('agentware-v15-work-intake', self.intake)
                          .replace('ETHOS Worker (v15)"', 'ETHOS Worker (v15) [' + self.intake.removeprefix('desk-intake-') + ']"'), out)
        self.assertNotIn('role guard: not installed', out)
        self.assertLess(out.index('plugins enable ethos-role-scope'), out.index('role_notes.py'))

    def test_qualified_notes_are_an_explicit_opt_in(self):
        self.prepared_desk()
        code, out, _ = self.dry_run('--qualified-notes')
        self.assertEqual(code, 0, out)
        (notes_line,) = [line for line in out.splitlines() if 'role_notes.py' in line]
        self.assertTrue(notes_line.endswith('--qualified'), notes_line)
        self.assertIn('no guard dispatch probe', out)

    def test_worker_python_missing_packages_are_named_in_one_warning(self):
        self.prepared_desk()
        fake = FakeHermes()

        def probing(reported):
            def run(argv, **kwargs):
                if any('find_spec' in str(a) for a in argv):
                    self.assertEqual([str(a) for a in argv[-2:]], ['websockets', 'tzdata'])  # the requirements.txt pins
                    return subprocess.CompletedProcess(argv, 0, reported + '\n', '')
                return fake(argv, **kwargs)
            return run
        for reported, named in (('tzdata', 'lacks tzdata;'), ('websockets,tzdata', 'lacks websockets, tzdata;')):
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(enroll.shutil, 'which', side_effect=which),                     mock.patch.object(enroll.subprocess, 'run', side_effect=probing(reported)),                     contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = enroll.main(['--desk', str(self.desk), '--dry-run'])
            text = out.getvalue() + err.getvalue()
            self.assertEqual(code, 0, text)  # a warning, never a failure
            self.assertEqual(text.count('WARNING: `python` on PATH'), 1, text)
            self.assertIn(named, text)
            self.assertIn('Install requirements.txt into that Python too.', text)

    def test_route_is_a_parameter_and_an_unseen_provider_is_warned(self):
        self.prepared_desk()
        code, out, _ = self.dry_run('--provider', 'openai-api', '--model', 'gpt-x', '--reasoning', 'xhigh')
        self.assertEqual(code, 0)
        self.assertIn('"provider": "openai-api", "model": "gpt-x", "reasoning": "xhigh"', out)
        self.assertIn("Hermes default provider: 'openrouter'; desk routes: openai-api.", out)
        code, out, _ = self.dry_run(fake=FakeHermes(provider=None))
        self.assertEqual(code, 0)
        self.assertIn('Hermes default provider: None', out)

    def test_intake_profile_is_not_a_choice(self):
        self.prepared_desk()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            enroll.main(['--desk', str(self.desk), '--dry-run', '--intake-profile', 'other'])

    def test_relative_desk_beside_the_repository(self):
        self.prepared_desk()
        code, out, _ = self.dry_run(desk=self.from_repo())
        self.assertEqual(code, 0, out)
        self.assertIn(self.desk.resolve().as_posix(), out)

    def test_refuses_an_unprepared_or_already_enrolled_desk(self):
        self.desk.mkdir(parents=True)
        self.assertEqual(self.dry_run()[0], 1)
        self.prepared_desk()
        (self.desk / 'role-bindings.json').write_text('{}')
        code, out, _ = self.dry_run()
        self.assertEqual(code, 1)
        self.assertIn('already enrolled', out)
        self.assertIn('--resume', out)

    def test_refuses_an_existing_intake_profile_even_if_told_to_reuse_it_unless_verified(self):
        self.prepared_desk()
        code, out, _ = self.dry_run(fake=FakeHermes(profiles={self.intake}))
        self.assertEqual(code, 1)
        self.assertIn(f'the Hermes profile {self.intake} already exists', out)
        self.assertNotIn('profile create', out)
        code, out, _ = self.dry_run('--reuse-existing', fake=FakeHermes(profiles={self.intake}))
        self.assertEqual(code, 1, out)
        self.assertIn('only be resumed for its verified desk', out)
        self.assertNotIn('profile create', out)

    def test_refuses_guard_settings_of_another_desk_even_if_told_to_overwrite(self):
        self.prepared_desk()
        live = {'desk_root': 'C:/Users/someone/live-desk', 'worker_session_id': SIDS['worker']}
        key = ('default', 'plugins.entries.ethos-role-scope.settings')
        # Without --role-guard another desk's role-guard settings are not read or touched at all.
        code, out, fake = self.dry_run(fake=FakeHermes(settings={key: live}))
        self.assertEqual(code, 0, out)
        self.assertNotIn('ethos-role-scope', out)
        self.assertFalse([argv for argv in fake.calls if any('ethos-role-scope' in a for a in argv)])
        code, out, _ = self.dry_run('--role-guard', fake=FakeHermes(settings={key: live}))
        self.assertEqual(code, 1)
        self.assertIn('ethos-role-scope in the default profile already has settings for another desk', out)
        self.assertIn('C:/Users/someone/live-desk', out)
        code, out, _ = self.dry_run('--role-guard', '--reuse-existing', fake=FakeHermes(settings={key: live}))
        self.assertEqual(code, 1, out)
        self.assertIn('no settings were overwritten', out)
        same = {'desk_root': self.desk.resolve().as_posix().upper().replace('/', '\\')}
        code, out, _ = self.dry_run('--role-guard', fake=FakeHermes(settings={key: same}))
        self.assertEqual(code, 0, out)
        self.assertIn('already set for this desk', out)
        intake_key = (self.intake, 'plugins.entries.ethos-intake-scope.settings')
        code, out, _ = self.dry_run('--reuse-existing', fake=FakeHermes(profiles={self.intake},
                                                                       settings={intake_key: live}))
        self.assertEqual(code, 1, out)
        self.assertIn('no settings were overwritten', out)


class EnrollHomes(Scratch):
    """A prepared desk and one fake state.db per profile holding the four sessions' routes."""

    def setUp(self):
        super().setUp()
        self.prepared_desk()
        self.homes = {}
        for profile in ('default', self.intake):
            home = self.desk.parent / 'hermes %23#' / profile  # characters a hand-built sqlite URI mishandles (? is not legal on Windows)
            home.mkdir(parents=True)
            with contextlib.closing(sqlite3.connect(home / 'state.db')) as db, db:
                db.execute('create table sessions (id text, session_key text)')
                for role, sid in SIDS.items():
                    if (role == 'intake') == (profile != 'default'):
                        name = 'main' if profile == 'default' else profile
                        db.execute('insert into sessions values (?, ?)', (sid, f'agent:{name}:local:dm:{sid}'))
            self.homes[profile] = home

    def info(self, enrollment, role, **change):
        tools = {'file': ['patch', 'read_file', 'search_files', 'write_file']}
        if role != 'intake':
            tools['terminal'] = ['terminal']
        info = {'model': 'deepseek/deepseek-v4.1-flash', 'provider': 'openrouter',
                'reasoning_effort': enroll.DEFAULT_WORKER_REASONING if role == 'worker' else 'high',
                'source': 'cli', 'title': enrollment.titles[role], 'cwd': enrollment.cwd(role).as_posix(), 'tools': tools}
        info.update(change)
        return info


class EnrollReadbackTest(EnrollHomes):
    """Readback rows become role-bindings.json that role_notes accepts against the written route plan."""

    def setUp(self):
        super().setUp()
        args = argparse.Namespace(
            desk=str(self.desk), dry_run=False, provider='openrouter', model='deepseek/deepseek-v4.1-flash',
            reasoning='high', mailbox=enroll.DESK_MAILBOX, known_sender_domain=[enroll.SAMPLE_SENDER_DOMAIN],
            qualified_notes=False, reuse_existing=False, resume=False, role_guard=False)
        self.enrollment = enroll.Enrollment(args)

    def readback(self, role, **change):
        with mock.patch.object(self.enrollment, 'profile_home', side_effect=lambda p: self.homes[p]), \
                contextlib.redirect_stdout(io.StringIO()):
            return self.enrollment.readback(role, self.enrollment.profiles[role], self.enrollment.cwd(role),
                                            SIDS[role], self.info(self.enrollment, role, **change), 0)

    def role_notes(self, *extra):
        return subprocess.run([sys.executable, '-B', str(ETHOS / 'role_notes.py'), '--root', str(self.desk),
                               '--bindings', str(self.desk / 'role-bindings.json'), *extra],
                              capture_output=True, text=True, timeout=60)

    def test_readback_rows_satisfy_role_notes(self):
        rows = {role: self.readback(role) for role in enroll.ROLES}
        self.assertEqual(rows['worker']['route'], f'agent:main:local:dm:{SIDS["worker"]}')
        self.assertEqual(rows['intake']['tools'], ['patch', 'read_file', 'search_files', 'write_file'])
        with contextlib.redirect_stdout(io.StringIO()):
            self.enrollment.write_bindings(rows)
        routes = json.loads((self.desk / 'role-routes.json').read_bytes())
        bindings = json.loads((self.desk / 'role-bindings.json').read_bytes())
        self.assertEqual(set(validate_bindings(self.desk, routes, bindings)), set(enroll.ROLES))
        self.assertIn('route authority for this desk', routes['note'])
        done = subprocess.run([sys.executable, '-B', str(ETHOS / 'objectives.py'), '--root', str(self.desk), 'init',
                               '--mode', 'rolling', '--objective', 'x'], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        # Without --routes, role_notes reads the desk's own route plan: a broken one is refused.
        good = (self.desk / 'role-routes.json').read_bytes()
        (self.desk / 'role-routes.json').write_text('{}', encoding='utf-8')
        done = self.role_notes('--qualified')
        self.assertEqual(done.returncode, 1)
        self.assertIn('native role routes v1', done.stderr)
        (self.desk / 'role-routes.json').write_bytes(good)
        done = self.role_notes('--qualified')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('openrouter', (self.desk / 'roles/intake/AGENTS.md').read_text(encoding='utf-8'))

    def test_any_mismatch_is_refused(self):
        for role, change in (('worker', {'model': 'other'}), ('director', {'provider': 'openai-api'}),
                             ('continuity', {'reasoning_effort': 'low'}), ('worker', {'cwd': 'C:/elsewhere'}),
                             ('intake', {'tools': {'file': ['read_file'], 'terminal': ['terminal']}}),
                             ('director', {'title': 'Another chat'})):
            with self.subTest(role=role, change=change), self.assertRaises(enroll.EnrollError):
                self.readback(role, **change)

    def test_cwd_compares_without_case_or_slash_differences(self):
        cwd = self.enrollment.cwd('director')
        row = self.readback('director', cwd=str(cwd).upper().replace('/', '\\'))
        self.assertEqual(row['cwd'], cwd.as_posix())


class EnrollRunTest(EnrollHomes):
    """A whole enrollment against a fake `hermes` and a fake gateway: a failed step, then --resume."""

    def enroll(self, fake, *extra, sessions_error=None):
        test = self

        async def sessions(enrollment):
            enrollment.step('Create the four role sessions over the gateway and read them back')
            if sessions_error:
                raise sessions_error
            return {role: enrollment.readback(role, enrollment.profiles[role], enrollment.cwd(role), SIDS[role],
                                              test.info(enrollment, role), 0) for role in enroll.ROLES}
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(enroll.shutil, 'which', side_effect=which), \
                mock.patch.object(enroll.subprocess, 'run', side_effect=fake), \
                mock.patch.object(enroll.Enrollment, 'sessions', new=sessions), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = enroll.main(['--desk', str(self.desk), *extra])
        return code, out.getvalue() + err.getvalue()

    def test_a_failed_step_then_resume_finishes_and_resume_repeats_safely(self):
        fake = FakeHermes(homes=self.homes, fail='plugins enable ethos-intake-scope')
        code, out = self.enroll(fake)
        self.assertEqual(code, 1, out)
        self.assertIn('ENROLL FAILED at step "Plugins"', out)
        self.assertIn('--resume', out)
        self.assertTrue((self.desk / 'role-bindings.json').is_file())
        self.assertFalse((self.desk / 'AGENTS.md').exists())  # notes come after the guards
        code, out = self.enroll(fake)
        self.assertEqual(code, 1)
        self.assertIn('already enrolled', out)
        code, out = self.enroll(fake, '--resume')
        self.assertEqual(code, 0, out)
        self.assertIn('ENROLL OK', out)
        self.assertEqual(sum(argv[1:5] == ['-p', 'default', 'profile', 'create'] for argv in fake.calls), 1)
        for role in enroll.ROLES:
            note = (self.desk if role == 'worker' else self.desk / 'roles' / role) / 'AGENTS.md'
            self.assertIn('Remain in standby', note.read_text(encoding='utf-8'))
        worker = (self.desk / 'AGENTS.md').read_bytes()
        self.assertIn(b'## Operator task boundary', worker)
        # The default enrollment leaves the optional role guard alone: no settings, no plugin files, no enable.
        self.assertNotIn(('default', 'plugins.entries.ethos-role-scope.settings'), fake.settings)
        self.assertFalse((self.homes['default'] / 'plugins' / 'ethos-role-scope').exists())
        self.assertFalse([argv for argv in fake.calls if any('ethos-role-scope' in a for a in argv)])
        intake = fake.settings[(self.intake, 'plugins.entries.ethos-intake-scope.settings')]
        self.assertEqual(intake['session_id'], SIDS['intake'])
        self.assertTrue((self.homes[self.intake] / 'plugins' / 'ethos-intake-scope').is_dir())
        code, out = self.enroll(fake, '--resume')
        self.assertEqual(code, 0, out)
        self.assertEqual((self.desk / 'AGENTS.md').read_bytes(), worker)
        # --resume --qualified-notes replaces the held notes this script wrote, and then keeps them.
        code, out = self.enroll(fake, '--resume', '--qualified-notes')
        self.assertEqual(code, 0, out)
        self.assertNotEqual((self.desk / 'AGENTS.md').read_bytes(), worker)
        for role in enroll.ROLES:
            note = (self.desk if role == 'worker' else self.desk / 'roles' / role) / 'AGENTS.md'
            self.assertNotIn('Remain in standby', note.read_text(encoding='utf-8'))
        self.assertIn(b'## Operator task boundary', (self.desk / 'AGENTS.md').read_bytes())
        qualified = {p: p.read_bytes() for p in self.desk.rglob('AGENTS.md')}
        code, out = self.enroll(fake, '--resume', '--qualified-notes')
        self.assertEqual(code, 0, out)
        self.assertEqual({p: p.read_bytes() for p in qualified}, qualified)

    def test_role_guard_flag_installs_and_enables_the_role_guard(self):
        fake = FakeHermes(homes=self.homes)
        code, out = self.enroll(fake, '--role-guard')
        self.assertEqual(code, 0, out)
        self.assertIn('ENROLL OK: four role sessions, the Intake guard and the role guard', out)
        role_scope = fake.settings[('default', 'plugins.entries.ethos-role-scope.settings')]
        self.assertEqual(role_scope['desk_root'], self.desk.resolve().as_posix())
        self.assertEqual(role_scope['worker_session_id'], SIDS['worker'])
        self.assertEqual(role_scope['continuity_session_id'], SIDS['continuity'])
        self.assertTrue((self.homes['default'] / 'plugins' / 'ethos-role-scope').is_dir())
        self.assertIn(['hermes', '-p', 'default', 'plugins', 'enable', 'ethos-role-scope', '--no-allow-tool-override'], fake.calls)
        self.assertTrue((self.homes[self.intake] / 'plugins' / 'ethos-intake-scope').is_dir())

    def test_gateway_and_json_errors_end_with_the_step_and_resume_not_a_traceback(self):
        from websockets.exceptions import ConnectionClosedError
        for error in (ConnectionRefusedError('gateway refused'), json.JSONDecodeError('bad ticket', '', 0),
                      KeyError('session_id'), TimeoutError('no reply'), ConnectionClosedError(None, None)):
            with self.subTest(error=type(error).__name__):
                code, out = self.enroll(FakeHermes(homes=self.homes), '--reuse-existing', sessions_error=error)
                self.assertEqual(code, 1)
                self.assertIn('ENROLL FAILED at step "Create the four role sessions', out)
                self.assertIn(type(error).__name__, out)
                self.assertIn('--resume', out)
                self.assertNotIn('Traceback', out)


class SampleTest(Scratch):
    def enrolled(self, mailbox='receiving-desk@agentware.local', smtp_host='127.0.0.1'):
        self.prepared_desk()
        (self.desk / 'role-bindings.json').write_text('{}', encoding='utf-8')
        (self.desk / 'mail.json').write_text(json.dumps({'smtp_host': smtp_host, 'smtp_port': 57394,
                                                         'mailpit_http': 'http://127.0.0.1:57395'}))
        if mailbox:
            (self.desk / '.inbox-watch.json').write_text(json.dumps({'mailbox': mailbox}))

    def send(self, *extra, desk=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sample.smtplib, 'SMTP') as smtp, contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = sample.main(['--desk', str(desk or self.desk), *extra])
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
        # Once the watcher captured it, a second run sends nothing unless --again is given.
        capture = self.desk / 'inbox' / '000001'
        capture.mkdir(parents=True)
        (capture / 'message.eml').write_bytes(message.as_bytes())
        code, smtp, out = self.send()
        self.assertEqual(code, 1)
        self.assertIn('already captured the sample (inbox/000001)', out)
        smtp.assert_not_called()
        code, smtp, out = self.send('--again')
        self.assertEqual(code, 0, out)  # records are kept when the bytes match
        smtp.return_value.__enter__.return_value.send_message.assert_called_once()

    def test_enrolled_means_role_bindings_and_a_relative_desk_works(self):
        self.prepared_desk()
        (self.desk / 'current-objectives.json').write_text('{}', encoding='utf-8')
        code, smtp, out = self.send()
        self.assertEqual(code, 1)
        self.assertIn('no role-bindings.json', out)
        smtp.assert_not_called()
        (self.desk / 'role-bindings.json').write_text('{}', encoding='utf-8')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(sample.main(['--desk', self.from_repo(), '--check']), 3)
        self.assertIn('Not finished yet', out.getvalue())

    def test_held_notes_are_warned(self):
        self.enrolled()
        (self.desk / 'AGENTS.md').write_text('Remain in standby until the Builder qualifies', encoding='utf-8')
        code, smtp, out = self.send('--dry-run')
        self.assertEqual(code, 0, out)
        self.assertIn('--qualified-notes', out)
        smtp.assert_not_called()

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
