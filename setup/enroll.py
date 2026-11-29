"""Enroll the four ETHOS roles of a prepared desk in Hermes (run after Setup.cmd and `hermes model`).

  python -B setup/enroll.py --desk DESK [--dry-run] [--provider openrouter] [--model deepseek/deepseek-v4.1-flash]
                            [--reasoning high] [--intake-profile agentware-v15-work-intake]

What it does, in order, using the installed `hermes` command and its documented gateway (the same
`hermes gateway attach` route monitor.py uses):
  1. checks Hermes, Python packages and the desk Setup.cmd prepared;
  2. creates roles/<role>/, records/ and owner/, writes owner/sender-policy.json if missing, and
     initialises the Current Objectives record (Run stays off) if missing;
  3. creates the Intake profile if missing (`hermes profile create NAME --no-alias`) and sets
     approvals.mode=smart and agent.max_turns=unlimited in it;
  4. makes sure a gateway serves each profile (`hermes [-p NAME] gateway ensure`);
  5. creates the four role sessions over the gateway (session.create: title, cwd, provider, model,
     reasoning; Intake gets only the `file` toolset), then reads each one back (session.info and the
     profile's state.db, read-only) and refuses any mismatch;
  6. writes DESK/role-routes.json (the route plan) and DESK/role-bindings.json from that readback;
  7. publishes the role notes with runtime/ethos/role_notes.py and adds the Operator task-boundary
     paragraph to the Worker's notes;
  8. installs, configures and enables the two guard plugins: ethos-role-scope in the working profile,
     ethos-intake-scope in the Intake profile;
  9. asks Hermes to rebuild each role session's system prompt on its next turn.

It makes no model call, reads and stores no API key, and starts no watcher or monitor. Run stays off;
the README's next step turns it on. --dry-run prints every command and file it would write and
changes nothing. An existing role-bindings.json is never overwritten: enrollment runs once per desk.
The model route is the owner's choice; the default is the route the live runs used.
"""
import argparse
import asyncio
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import uuid
from contextlib import closing
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ETHOS = REPO / 'runtime' / 'ethos'
PLUGINS = ETHOS / 'plugins'
TESTED_HERMES = '0.23.4'
DEFAULT_PROVIDER = 'openrouter'
DEFAULT_MODEL = 'deepseek/deepseek-v4.1-flash'  # all four roles in the live Stage 1 to 3 runs
DEFAULT_REASONING = 'high'
REASONING_LEVELS = ('none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max', 'ultra')  # `hermes chat --help`
INTAKE_PROFILE = 'agentware-v15-work-intake'
DESK_MAILBOX = 'receiving-desk@agentware.local'
SAMPLE_SENDER_DOMAIN = 'kestrel-fasteners.test'  # setup/sample.py sends from this known-external supplier
OBJECTIVE = 'Process authorized synthetic receiving work.'
TITLES = {'worker': 'ETHOS Worker (v15)', 'director': 'ETHOS Director (v15)',
          'continuity': 'ETHOS Continuity (v15)', 'intake': 'ETHOS Work Intake (v15)'}
ROLES = tuple(TITLES)
SESSION_ID = re.compile(r'local-[0-9a-f]{64}')
INTAKE_TOOLSETS = ['file']
STEPS = 9


class EnrollError(Exception):
    def __init__(self, step, problem, action):
        super().__init__(problem)
        self.step, self.problem, self.action = step, problem, action


def shown(argv) -> str:
    return subprocess.list2cmdline([str(a) for a in argv])


class Enrollment:
    def __init__(self, args):
        self.args = args
        self.dry = args.dry_run
        self.desk = Path(args.desk).absolute()
        self.hermes = shutil.which('hermes') or 'hermes'
        self.intake = args.intake_profile
        self.profiles = {role: ('default' if role != 'intake' else self.intake) for role in ROLES}
        self.step_no = 0

    # --- small helpers ----------------------------------------------------------------------------

    def step(self, text):
        self.step_no += 1
        print(f'[{self.step_no}/{STEPS}] {text}', flush=True)

    def note(self, text):
        print(f'      {text}', flush=True)

    def hermes_cmd(self, profile, *rest):
        return [self.hermes, *(('-p', profile) if profile and profile != 'default' else ()), *rest]

    def run(self, argv, *, step, check=True, quiet=False, timeout=180):
        """Run one command (or only print it under --dry-run). Returns CompletedProcess or None."""
        print(f'      {"would run" if self.dry else "run"}: {shown(argv)}', flush=True)
        if self.dry:
            return None
        done = subprocess.run([str(a) for a in argv], capture_output=True, encoding='utf-8', errors='replace',
                              timeout=timeout, cwd=self.desk)
        if not quiet and done.stdout.strip():
            for line in done.stdout.strip().splitlines()[-6:]:
                print(f'        {line}')
        if check and done.returncode:
            raise EnrollError(step, f'`{shown(argv)}` exited {done.returncode}: {(done.stderr or done.stdout).strip()[-400:]}',
                              'fix the problem named above and run enroll.py again')
        return done

    def write_new(self, path: Path, data: bytes, *, step):
        print(f'      {"would write" if self.dry else "write"}: {path.as_posix()}', flush=True)
        if self.dry:
            return
        try:
            with open(path, 'xb') as handle:
                handle.write(data)
        except FileExistsError:
            if path.read_bytes() != data:
                raise EnrollError(step, f'{path} already exists with other content',
                                  'keep it and reconcile by hand, or use a fresh desk') from None

    # --- steps --------------------------------------------------------------------------------------

    def preflight(self):
        self.step('Check Hermes, Python and the prepared desk')
        if sys.version_info < (3, 12):
            raise EnrollError('Python', f'Python {sys.version.split()[0]} found, 3.12 or newer required',
                              'run enroll.py with the Python Setup.cmd printed')
        if not self.dry:
            import importlib.util
            if importlib.util.find_spec('websockets') is None:
                raise EnrollError('Python', 'websockets is not installed in this Python',
                                  f'run Setup.cmd, or: "{sys.executable}" -m pip install -r "{(REPO / "requirements.txt").as_posix()}"')
        if not shutil.which('hermes'):
            raise EnrollError('Hermes', 'the hermes command was not found on PATH',
                              f'install Hermes Agent (tested v{TESTED_HERMES}) and run enroll.py again')
        out = subprocess.run([self.hermes, '--version'], capture_output=True, encoding='utf-8', timeout=600).stdout
        version = (re.search(r'v(\d+\.\d+\.\d+)', out) or [None, 'unknown'])[1]
        self.note(f'Hermes {version}' + ('' if version == TESTED_HERMES else f' (tested on v{TESTED_HERMES}; UNVERIFIED)'))
        home = os.environ.get('HERMES_HOME')
        self.note(f'Hermes home: {home or "the default for this Windows user"}')
        if not (self.desk / 'operator' / 'receiving' / 'reply.py').is_file():
            raise EnrollError('Desk', f'{self.desk} is not a desk Setup.cmd prepared (no operator/receiving/)',
                              f'run Setup.cmd --desk "{self.desk.as_posix()}" first')
        if self.desk == REPO or REPO in self.desk.parents:
            raise EnrollError('Desk', 'the desk is inside the repository checkout', 'use the desk Setup.cmd made')
        if (self.desk / 'role-bindings.json').exists():
            raise EnrollError('Desk', f'{self.desk.as_posix()}/role-bindings.json exists: this desk is already enrolled',
                              'use it as it is, or prepare a fresh desk with Setup.cmd --desk NEWPATH')
        for role in ROLES:
            note = self.cwd(role) / 'AGENTS.md'
            if note.exists():
                raise EnrollError('Desk', f'{note.as_posix()} exists from an earlier enrollment',
                                  'prepare a fresh desk with Setup.cmd --desk NEWPATH')
        worker_python = shutil.which('python')
        if worker_python:
            probe = subprocess.run([worker_python, '-c', 'import sys, importlib.util; print(sys.executable); '
                                    'print(importlib.util.find_spec("websockets") is not None)'],
                                   capture_output=True, encoding='utf-8', timeout=60)
            lines = probe.stdout.split()
            if probe.returncode or lines[-1:] != ['True']:
                self.note(f'WARNING: `python` on PATH ({worker_python}) lacks websockets; the Worker runs '
                          '`python peer_send.py` and needs it. Install requirements.txt into that Python too.')
        else:
            self.note('WARNING: no `python` on PATH; the Worker runs the desk scripts as `python ...`.')

    def cwd(self, role) -> Path:
        return self.desk if role == 'worker' else self.desk / 'roles' / role

    def desk_files(self):
        self.step('Desk folders, owner sender policy and the Current Objectives record')
        for rel in ('roles/director', 'roles/continuity', 'roles/intake', 'records', 'owner'):
            if not (self.desk / rel).is_dir():
                print(f'      {"would create" if self.dry else "create"}: {(self.desk / rel).as_posix()}/')
                if not self.dry:
                    (self.desk / rel).mkdir(parents=True, exist_ok=True)
        policy = {'internal_domains': [self.args.mailbox.rpartition('@')[2]],
                  'known_external_domains': sorted(set(self.args.known_sender_domain))}
        path = self.desk / 'owner' / 'sender-policy.json'
        if path.exists():
            self.note(f'kept existing {path.as_posix()}')
        else:
            self.write_new(path, (json.dumps(policy, indent=2) + '\n').encode(), step='Sender policy')
        if (self.desk / 'current-objectives.json').exists():
            self.note('kept the existing Current Objectives record')
        else:
            self.run([sys.executable, '-B', ETHOS / 'objectives.py', '--root', self.desk, 'init', '--mode', 'rolling',
                      '--objective', OBJECTIVE], step='Objective', quiet=True)
        if not self.dry:
            record = json.loads((self.desk / 'current-objectives.json').read_bytes())
            if record.get('run', {}).get('enabled') is not False or record.get('current_task') is not None:
                raise EnrollError('Objective', 'the desk must be off and idle to publish role notes',
                                  'turn Run off with objectives.py stop, or use a fresh desk')

    def intake_profile(self):
        self.step(f'Intake profile {self.intake}')
        exists = (not self.dry and subprocess.run(self.hermes_cmd(None, 'profile', 'show', self.intake),
                                                  capture_output=True, timeout=600).returncode == 0)
        if exists:
            self.note('profile exists; reusing it')
        else:
            self.run(self.hermes_cmd(None, 'profile', 'create', self.intake, '--no-alias'), step='Intake profile')
        for key, value in (('approvals.mode', 'smart'), ('agent.max_turns', 'unlimited')):
            self.run(self.hermes_cmd(self.intake, 'config', 'set', key, value), step='Intake profile')

    def gateways(self):
        self.step('Make sure a gateway serves each profile')
        for profile in ('default', self.intake):
            self.run(self.hermes_cmd(profile, 'gateway', 'ensure', '--json'), step='Gateway', quiet=True, timeout=240)

    def profile_home(self, profile) -> Path | None:
        if self.dry:
            return None
        out = self.run(self.hermes_cmd(profile, 'config', 'path'), step='Profile home', quiet=True)
        return Path(out.stdout.strip().splitlines()[-1]).parent

    async def create_sessions(self) -> dict:
        self.step('Create the four role sessions over the gateway and read them back')
        sys.path.insert(0, str(ETHOS))
        rows = {}
        for role in ROLES:
            profile, cwd = self.profiles[role], self.cwd(role)
            params = {'title': TITLES[role], 'source': 'cli', 'cwd': cwd.as_posix(),
                      'provider': self.args.provider, 'model': self.args.model, 'reasoning': self.args.reasoning,
                      'request_id': uuid.uuid4().hex}
            if role == 'intake':
                params['toolsets'] = INTAKE_TOOLSETS
            shown_params = {k: v for k, v in params.items() if k != 'request_id'}
            attach = shown(self.hermes_cmd(profile, 'gateway', 'attach', '--json'))
            print(f'      {"would call" if self.dry else "call"}: {attach} -> session.create {json.dumps(shown_params)}')
            if self.dry:
                rows[role] = {'session_id': f'<{role} session id from Hermes>', 'profile': profile,
                              'route': f'<route of that session in the {profile} state.db>', 'cwd': cwd.as_posix(),
                              'title': TITLES[role], 'provider': self.args.provider, 'model': self.args.model,
                              'reasoning': self.args.reasoning, 'source': 'cli', 'tools': ['<as Hermes reports>']}
                continue
            import monitor
            gw = await monitor.Gateway.open(None if profile == 'default' else profile)
            try:
                created, error = await gw.rpc('session.create', timeout=60, **params)
                if error or not isinstance(created, dict):
                    raise EnrollError('Sessions', f'session.create for {role} failed: {error}',
                                      'check `hermes gateway status`, then run enroll.py again')
                sid = created.get('session_id')
                info, error = await gw.rpc('session.info', session_id=sid)
            finally:
                await gw.close()
            if error or not isinstance(info, dict):
                raise EnrollError('Sessions', f'session.info for {role} failed: {error}', 'run enroll.py again')
            rows[role] = self.readback(role, profile, cwd, sid, info, created.get('message_count'))
        return rows

    def readback(self, role, profile, cwd, sid, info, message_count) -> dict:
        problems = []
        if not (isinstance(sid, str) and SESSION_ID.fullmatch(sid)):
            problems.append(f'session id {sid!r} is not local-<64 hex>')
        wanted = {'model': self.args.model, 'provider': self.args.provider, 'reasoning_effort': self.args.reasoning,
                  'source': 'cli', 'title': TITLES[role]}
        problems += [f'{key} is {info.get(key)!r}, wanted {value!r}' for key, value in wanted.items() if info.get(key) != value]
        if Path(str(info.get('cwd'))).absolute() != cwd.absolute():
            problems.append(f'cwd is {info.get("cwd")!r}, wanted {cwd.as_posix()!r}')
        tools = sorted({name for group in (info.get('tools') or {}).values() for name in group})
        if role == 'intake' and tools != ['patch', 'read_file', 'search_files', 'write_file']:
            problems.append(f'Intake tools are {tools}, wanted only the file toolset')
        if message_count not in (0, None):
            problems.append(f'the session already has {message_count} message(s): a session with this title existed')
        home = self.profile_home(profile)
        route = None
        try:
            with closing(sqlite3.connect(f'file:{(home / "state.db").as_posix()}?mode=ro', uri=True, timeout=10)) as db:
                found = db.execute('select session_key from sessions where id=?', (sid,)).fetchone()
                route = found[0] if found else None
        except sqlite3.Error as exc:
            problems.append(f'could not read the route from {home / "state.db"}: {exc}')
        names = ('main', 'default') if profile == 'default' else (profile,)
        if route not in {f'agent:{name}:local:dm:{sid}' for name in names}:
            problems.append(f'stored route is {route!r}')
        if problems:
            raise EnrollError('Sessions', f'{role} session {sid} readback does not match: ' + '; '.join(problems),
                              'rename or archive the old session in Hermes (titles must be unique), then use a fresh desk')
        self.note(f'{role}: {sid} in {profile}, {info["provider"]} / {info["model"]} / {info["reasoning_effort"]}, '
                  f'{len(tools)} tools')
        return {'session_id': sid, 'profile': profile, 'route': route, 'cwd': cwd.as_posix(), 'title': TITLES[role],
                'provider': info['provider'], 'model': info['model'], 'reasoning': info['reasoning_effort'],
                'source': 'cli', 'tools': tools}

    def write_bindings(self, rows):
        self.step('Write the route plan and role-bindings.json from the readback')
        routes = {'schema': 'ethos.role-routes.v1', 'provider': self.args.provider, 'source': 'cli',
                  'note': 'Written by setup/enroll.py for this desk. The owner chooses the route.',
                  'roles': {role: {'profile': self.profiles[role], 'title': TITLES[role], 'model': self.args.model,
                                   'reasoning': self.args.reasoning} for role in ROLES}}
        bindings = {'schema': 'ethos.role-bindings.v1',
                    'note': 'Written by setup/enroll.py from Hermes readback. Local only; never commit it.',
                    'roles': rows}
        if (self.desk / 'role-routes.json').exists() and not self.dry:
            raise EnrollError('Bindings', 'role-routes.json already exists in the desk', 'use a fresh desk')
        self.write_new(self.desk / 'role-routes.json', (json.dumps(routes, indent=2) + '\n').encode(), step='Bindings')
        self.write_new(self.desk / 'role-bindings.json', (json.dumps(bindings, indent=2) + '\n').encode(), step='Bindings')

    def role_notes(self):
        self.step('Publish the role notes and the Worker task-boundary paragraph')
        argv = [sys.executable, '-B', ETHOS / 'role_notes.py', '--root', self.desk,
                '--bindings', self.desk / 'role-bindings.json', '--routes', self.desk / 'role-routes.json']
        if not self.args.held_notes:
            argv.append('--qualified')
        self.run(argv, step='Role notes', quiet=True)
        boundary = (REPO / 'runtime' / 'operator' / 'TASK_BOUNDARY.md').read_text(encoding='utf-8')
        quoted = [line[2:] for line in boundary.splitlines() if line.startswith('> ')]
        if len(quoted) != 1:
            raise EnrollError('Role notes', 'the task-boundary paragraph was not found', 'restore runtime/operator/TASK_BOUNDARY.md')
        added = ('\n## Operator task boundary\n\n' + quoted[0] + '\n').encode('utf-8')
        note = self.desk / 'AGENTS.md'
        print(f'      {"would append" if self.dry else "append"}: the TASK_BOUNDARY.md paragraph to {note.as_posix()}')
        if self.dry:
            return
        original = note.read_bytes()
        with open(note, 'ab') as handle:
            handle.write(added)
        receipt = {'schema': 'ethos.task-boundary-receipt.v1', 'source': 'runtime/operator/TASK_BOUNDARY.md',
                   'original_sha256': hashlib.sha256(original).hexdigest(),
                   'combined_sha256': hashlib.sha256(original + added).hexdigest(), 'added': added.decode('utf-8')}
        self.write_new(self.desk / 'operator' / 'TASK_BOUNDARY_RECEIPT.json',
                       (json.dumps(receipt, indent=2) + '\n').encode(), step='Role notes')

    def plugins(self, rows):
        self.step('Install, configure and enable the two guard plugins')
        sid = {role: rows[role]['session_id'] for role in ROLES}
        plan = (
            ('default', 'ethos-role-scope', {
                'desk_root': self.desk.as_posix(), 'ethos_runtime': ETHOS.as_posix(),
                'worker_session_id': sid['worker'], 'director_session_id': sid['director'],
                'continuity_session_id': sid['continuity']}),
            (self.intake, 'ethos-intake-scope', {
                'desk_root': self.desk.as_posix(), 'session_id': sid['intake'], 'order_notice': 'false'}),
        )
        for profile, name, settings in plan:
            home = self.profile_home(profile)
            target = (home / 'plugins' / name) if home else Path(f'<{profile} profile home>/plugins/{name}')
            self.install_plugin(PLUGINS / name, target)
            for key, value in settings.items():
                self.run(self.hermes_cmd(profile, 'config', 'set', f'plugins.entries.{name}.settings.{key}', value),
                         step='Plugins', quiet=True)
            self.run(self.hermes_cmd(profile, 'plugins', 'enable', name, '--no-allow-tool-override'), step='Plugins')

    def install_plugin(self, source: Path, target: Path):
        files = sorted(p.relative_to(source) for p in source.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
        print(f'      {"would copy" if self.dry else "copy"}: {source.relative_to(REPO).as_posix()} -> {target.as_posix()}')
        if self.dry:
            return
        if target.exists():
            same = all((target / rel).is_file() and (target / rel).read_bytes() == (source / rel).read_bytes() for rel in files)
            if not same:
                raise EnrollError('Plugins', f'{target} exists with other content',
                                  'remove that plugin folder (hermes plugins remove) or reconcile it, then run again')
            self.note('same plugin files already installed; kept')
            return
        for rel in files:
            (target / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / rel, target / rel)

    def refresh(self, rows):
        self.step('Ask Hermes to rebuild each role prompt on its next turn')
        for role in ROLES:
            self.run(self.hermes_cmd(self.profiles[role], 'sessions', 'refresh-prompts', '--session',
                                     rows[role]['session_id'], '--json'), step='Refresh', quiet=True)

    def finish(self):
        py = f'"{Path(sys.executable).as_posix()}" -B'
        d = self.desk.as_posix()
        print(f"""
{'DRY RUN complete: nothing was created or changed.' if self.dry else 'ENROLL OK: four role sessions, notes and guards are in place. Run is still off.'}
Next:
  1. Key for the Intake profile (choose the same provider, enter your own key):
       hermes -p {self.intake} model
  2. Turn the desk on:
       {py} "{(ETHOS / 'objectives.py').as_posix()}" --root "{d}" run --owner-input "judge setup" --reason "Process the sandbox sample."
  3. Start the inbox watcher and the monitor in two terminals, then run setup/sample.py (see README).""")

    def run_all(self):
        self.preflight()
        self.desk_files()
        self.intake_profile()
        self.gateways()
        rows = asyncio.run(self.create_sessions())
        self.write_bindings(rows)
        self.role_notes()
        self.plugins(rows)
        self.refresh(rows)
        self.finish()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--desk', required=True, help='the desk folder Setup.cmd prepared')
    ap.add_argument('--provider', default=DEFAULT_PROVIDER, help=f'Hermes provider for all four roles (default {DEFAULT_PROVIDER})')
    ap.add_argument('--model', default=DEFAULT_MODEL, help=f'model for all four roles (default {DEFAULT_MODEL})')
    ap.add_argument('--reasoning', default=DEFAULT_REASONING, choices=REASONING_LEVELS,
                    help=f'reasoning effort for all four roles (default {DEFAULT_REASONING})')
    ap.add_argument('--intake-profile', default=INTAKE_PROFILE, help=f'Intake profile name (default {INTAKE_PROFILE})')
    ap.add_argument('--mailbox', default=DESK_MAILBOX, help=f'the desk mailbox; its domain is internal (default {DESK_MAILBOX})')
    ap.add_argument('--known-sender-domain', action='append', default=[SAMPLE_SENDER_DOMAIN],
                    help=f'a known outside sender domain for owner/sender-policy.json (default {SAMPLE_SENDER_DOMAIN}; repeatable)')
    ap.add_argument('--held-notes', action='store_true',
                    help='publish held setup notes (roles stay on standby) instead of qualified, run-governed notes')
    ap.add_argument('--dry-run', action='store_true', help='print every command and file; change nothing')
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # Hermes prints symbols a cp1252 console cannot show
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', args.intake_profile) or args.intake_profile == 'default':
        ap.error('--intake-profile must be a lowercase profile name other than default')
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', args.provider):
        ap.error('--provider must be a Hermes provider name such as openrouter or openai-api')
    enrollment = Enrollment(args)
    try:
        enrollment.run_all()
        return 0
    except EnrollError as err:
        print(f'\nENROLL FAILED at step "{err.step}": {err.problem}\nNext: {err.action}', file=sys.stderr)
        return 1
    except (OSError, subprocess.TimeoutExpired, sqlite3.Error) as exc:
        print(f'\nENROLL FAILED: {exc}\nNext: fix the problem named above; use a fresh desk if role-bindings.json was written',
              file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
