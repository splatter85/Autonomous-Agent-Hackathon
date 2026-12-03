"""Enroll the four ETHOS roles of a prepared desk in Hermes (run after Setup.cmd and `hermes model`).

  python -B setup/enroll.py --desk DESK [--dry-run] [--qualified-notes] [--role-guard] [--provider openrouter]
                            [--model deepseek/deepseek-v4.1-flash] [--reasoning high]
  python -B setup/enroll.py --desk DESK --resume      finish an enrollment that stopped part way

What it does, in order, using the installed `hermes` command and its documented gateway (the same
`hermes gateway attach` route monitor.py uses):
  1. checks Hermes, Python packages and the desk Setup.cmd prepared, and refuses to touch an existing
     Intake profile or guard-plugin settings that belong to another desk (read-only checks, also
     under --dry-run; no flag takes over a different desk; the role-scope settings are checked only
     with --role-guard);
  2. creates roles/<role>/, records/ and owner/, writes owner/sender-policy.json if missing, and
     initialises the Current Objectives record (Run stays off) if missing;
  3. creates a private, desk-specific Intake profile (`hermes profile create NAME --no-alias`) and
     sets approvals.mode=smart and agent.max_turns=unlimited in it;
  4. makes sure a gateway serves each profile (`hermes [-p NAME] gateway ensure`);
  5. creates the four role sessions over the gateway (session.create: title, cwd, provider, model,
     reasoning, the Worker at --worker-reasoning; Intake gets only the `file` toolset), then reads each one back (session.info and the
     profile's state.db, read-only) and refuses any mismatch;
  6. writes DESK/role-routes.json (this desk's route plan, the authority for its route) and
     DESK/role-bindings.json from that readback;
  7. installs, configures and enables the Intake guard plugin, ethos-intake-scope, in the Intake profile.
     The Worker, Director and Continuity have unrestricted tool and file access by owner decision
     (2026-11-29), so ethos-role-scope is NOT installed by default; --role-guard opts in and installs,
     configures and enables it in the working profile as before;
  8. publishes the role notes with runtime/ethos/role_notes.py (held standby notes unless
     --qualified-notes) and adds the Operator task-boundary paragraph to the Worker's notes;
  9. asks Hermes to rebuild each role session's system prompt on its next turn.

It makes no model call, reads and stores no API key, runs no guard dispatch probe, and starts no
watcher or monitor. Run stays off. --dry-run prints every command and file it would write and changes
nothing. Every step after session creation is safe to repeat: --resume reads DESK/role-bindings.json
(or re-reads the sessions this desk created) and redoes the rest.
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
import tempfile
import uuid
from contextlib import closing
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
from shown_path import shown_path  # noqa: E402
ETHOS = REPO / 'runtime' / 'ethos'
sys.path.insert(0, str(ETHOS))
sys.path.insert(0, str(REPO / 'setup'))
import intake_identity
import role_plan

PLUGINS = ETHOS / 'plugins'
TESTED_HERMES = '0.23.4'
DEFAULT_PROVIDER = 'openrouter'
DEFAULT_MODEL = 'deepseek/deepseek-v4.1-flash'  # all four roles in the live Stage 1 to 3 runs
DEFAULT_REASONING = 'high'
# The Worker runs scripts that do the mechanical steps (order_step.py), so it needs less reasoning than the judging
# roles. Owner, 2026-11-30: medium "as long as it still works" (a trial run checks). Intake stays at --reasoning.
DEFAULT_WORKER_REASONING = 'medium'
REASONING_LEVELS = ('none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max', 'ultra')  # `hermes chat --help`
INTAKE_PROFILE = intake_identity.LEGACY  # compatibility name for old bound desks only
DESK_MAILBOX = 'receiving-desk@agentware.local'
SAMPLE_SENDER_DOMAIN = 'kestrel-fasteners.test'  # setup/sample.py sends from this known-external supplier
OBJECTIVE = 'Process authorized synthetic receiving work.'
TITLES = {'worker': 'ETHOS Worker (v15)', 'director': 'ETHOS Director (v15)',
          'continuity': 'ETHOS Continuity (v15)', 'intake': 'ETHOS Work Intake (v15)'}
ROLES = tuple(TITLES)
SESSION_ID = re.compile(r'local-[0-9a-f]{64}')
INTAKE_TOOLSETS = ['file']
INTAKE_GUARD_NAME = 'ethos-intake-scope'
ROLE_GUARD = ('default', 'ethos-role-scope')  # optional hardening: installed only with --role-guard
HELD_MARK = 'Remain in standby until the Builder qualifies'  # runtime/ethos/role_notes.py held notes
STEPS = 9
# Hermes settings for both role profiles (see Enroll.gateways), each value as `hermes config set` takes it and as
# JSON reads it back (start.py compares them). 2026-11-30 gauntlet: one session per role reached ~240k tokens re-sent
# per call and re-sent context was 93% of the model bill.
# - proactive prune (no model call) at 40k, for tool results over 1500 characters: the everyday limit.
# - in_place: compaction keeps the session id (Hermes' default today; pinned, since the bindings, guards and monitor
#   all name the session id).
# - threshold_tokens 200000: model-written compaction is the last resort. Hermes judges a compaction effective only
#   when the next real prompt is under the threshold; two misses block it, then it retries once per 300 s. The
#   100-item run measured 108-131k tokens right after a compaction, so a 120k threshold could compact again and
#   again; 200k leaves ~70k of room above the worst measured floor. Hermes bounds the lean summary (<= 10k tokens,
#   ~4k session log, 7k-character anchor index, 24k characters of user messages) and the lean tail (<= 25k).
# - background_review off: the post-turn self-review fork re-sends the whole history to save memory or patch
#   skills, which the desk roles must not do anyway.
CONTEXT_LIMITS = (('compression.proactive_prune_tokens', '40000'),
                  ('compression.proactive_prune_min_result_chars', '1500'),
                  ('compression.threshold_tokens', '200000'),
                  ('compression.in_place', 'true'),
                  ('auxiliary.background_review.enabled', 'false'))
RUNTIME_POINTER = Path('operator') / 'runtime.json'  # read by the desk's operator/receiving/order_step.py


def write_runtime_pointer(desk: Path, dry: bool = False) -> bool:
    """DESK/operator/runtime.json names this checkout's runtime/ethos, so the desk's order_step.py finds objectives.py
    with no path typed. A pointer, rewritten if the checkout moved; it grants nothing. True when (re)written."""
    path = desk / RUNTIME_POINTER
    body = json.dumps({'schema': 'ethos.desk-runtime.v1', 'ethos_runtime': ETHOS.as_posix()}, indent=2) + '\n'
    try:
        if path.read_text(encoding='utf-8') == body:
            return False
    except OSError:
        pass
    if not dry:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8', newline='\n')
    return True


class EnrollError(Exception):
    def __init__(self, step, problem, action):
        super().__init__(problem)
        self.step, self.problem, self.action = step, problem, action


def shown(argv) -> str:
    return subprocess.list2cmdline([str(a) for a in argv])


def same_path(a, b) -> bool:
    """Windows paths compare case- and slash-insensitively."""
    return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def readonly_uri(path: Path) -> str:
    """A read-only SQLite URI that survives %, # and ? in the path."""
    return path.absolute().as_uri() + '?mode=ro'


class Enrollment:
    def __init__(self, args):
        self.args = args
        self.dry = args.dry_run
        self.desk = Path(args.desk).resolve()
        self.hermes = shutil.which('hermes') or 'hermes'
        self.intake = intake_identity.intake_profile(self.desk)
        self.shared = intake_identity.shared_key(self.desk)
        self.guard = intake_identity.guard_name(self.desk)
        self.titles = dict(TITLES)
        if self.intake != INTAKE_PROFILE:
            # Hermes resolves titled creates in a profile by title BEFORE cwd. Three roles
            # share default, so their titles must be unique even when a sibling desk is off.
            for role in (ROLES if self.shared else ('director', 'continuity', 'worker')):
                self.titles[role] += ' [' + (self.shared or self.intake.removeprefix('desk-intake-')) + ']'
        if args.resume:
            saved = self.saved_rows()
            if saved:
                for role, row in saved.items():
                    expected_profile = self.intake if role == 'intake' else 'default'
                    if (not isinstance(row, dict) or row.get('profile') != expected_profile
                            or not same_path(row.get('cwd', ''), self.cwd(role))
                            or row.get('title') not in (TITLES[role], self.titles[role])
                            or not SESSION_ID.fullmatch(str(row.get('session_id')))):
                        raise EnrollError('Resume', f'Invalid saved {role} identity for this desk', 'keep the existing sessions; restore the matching local bindings')
                    self.titles[role] = row['title']
        self.profiles = {role: ('default' if role != 'intake' else self.intake) for role in ROLES}
        self.step_no = 0
        self.current = 'Start'
        self.intake_exists = False
        self.guards = ((ROLE_GUARD,) if args.role_guard else ()) + ((self.intake, self.guard),)

    # --- small helpers ----------------------------------------------------------------------------

    def step(self, text):
        self.step_no += 1
        self.current = text
        print(f'[{self.step_no}/{STEPS}] {text}', flush=True)

    def note(self, text):
        print(f'      {text}', flush=True)

    def hermes_cmd(self, profile, *rest):
        return [self.hermes, '-p', profile or 'default', *rest]

    def resume_hint(self) -> str:
        command = f'"{Path(sys.executable).as_posix()}" -B "{Path(__file__).resolve().as_posix()}" --desk "{self.desk.as_posix()}" --resume'
        plan = getattr(self.args, 'role_plan', None)
        return command + (f' --role-plan "{Path(plan).resolve()}"' if plan else '')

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
                              f'fix the problem named above, then run: {self.resume_hint()}')
        return done

    def probe(self, argv, timeout=600):
        """A read-only Hermes query; runs under --dry-run too."""
        return subprocess.run([str(a) for a in argv], capture_output=True, encoding='utf-8', errors='replace',
                              timeout=timeout)

    def write_new(self, path: Path, data: bytes, *, step):
        print(f'      {"would write" if self.dry else "write"}: {shown_path(path, self.desk)}', flush=True)
        if self.dry:
            return
        try:
            with open(path, 'xb') as handle:
                handle.write(data)
        except FileExistsError:
            if path.read_bytes() != data:
                raise EnrollError(step, f'{path} already exists with other content',
                                  'keep it and reconcile by hand, or use a fresh desk') from None

    def cwd(self, role) -> Path:
        return self.desk if role == 'worker' else self.desk / 'roles' / role

    # --- steps --------------------------------------------------------------------------------------

    def preflight(self):
        self.step('Check Hermes, Python, the prepared desk and what Hermes already holds')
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
        out = self.probe([self.hermes, '--version']).stdout
        version = (re.search(r'v(\d+\.\d+\.\d+)', out) or [None, 'unknown'])[1]
        self.note(f'Hermes {version}' + ('' if version == TESTED_HERMES else f' (tested on v{TESTED_HERMES}; UNVERIFIED)'))
        self.note(f'Hermes home: {os.environ.get("HERMES_HOME") or "the default for this Windows user"}')
        if self.desk == REPO or REPO in self.desk.parents:
            raise EnrollError('Desk', f'{self.desk.as_posix()} is inside the repository checkout', 'use the desk Setup.cmd made')
        if not (self.desk / 'operator' / 'receiving' / 'reply.py').is_file():
            raise EnrollError('Desk', f'{self.desk.as_posix()} is not a desk Setup.cmd prepared (no operator/receiving/)',
                              f'run Setup.cmd --desk "{self.desk.as_posix()}" first')
        if not self.args.resume:
            if (self.desk / 'role-bindings.json').exists():
                raise EnrollError('Desk', f'{self.desk.as_posix()}/role-bindings.json exists: this desk is already enrolled',
                                  f'to finish an enrollment that stopped part way, run: {self.resume_hint()}')
            for role in ROLES:
                note = self.cwd(role) / 'AGENTS.md'
                if note.exists():
                    raise EnrollError('Desk', f'{note.as_posix()} exists from an earlier enrollment',
                                      f'run: {self.resume_hint()}   or prepare a fresh desk with Setup.cmd --desk NEWPATH')
        self.check_existing_hermes_state()
        self.check_provider()
        self.check_worker_python()

    def check_existing_hermes_state(self):
        """Never silently reuse an Intake profile or overwrite guard settings that belong to another desk."""
        reuse = self.args.reuse_existing
        self.intake_exists = self.probe(self.hermes_cmd('default','config','path') if self.shared else self.hermes_cmd(None, 'profile', 'show', self.intake)).returncode == 0
        if not self.intake_exists and (self.desk / 'role-bindings.json').is_file():
            raise EnrollError('Existing Hermes state', f'the bound Hermes profile {self.intake} was not found',
                              'restore access to the original Hermes home; its existing sessions will not be replaced')
        if self.shared:
            if not self.intake_exists:
                raise EnrollError('Existing Hermes state', 'your normal Hermes profile is not available', 'open your signed-in Hermes and retry')
            if self.args.role_guard:
                raise EnrollError('Permissions', 'the legacy role guard is profile-wide', 'use the guided default: only Intake is restricted')
            self.note('Using your current Hermes account. No new profile or account settings.')
            return
        ok_to_resume = False
        for profile, name in self.guards:
            if profile != 'default' and not self.intake_exists:
                continue
            got = self.probe(self.hermes_cmd(profile, 'config', 'get', f'plugins.entries.{name}.settings', '--json'))
            if got.returncode:
                continue  # not set
            try:
                settings = json.loads(got.stdout)
            except ValueError:
                settings = {'unreadable': got.stdout.strip()[:80]}
            owner = settings.get('desk_root') if isinstance(settings, dict) else None
            if owner and same_path(owner, self.desk):
                if profile == self.intake:
                    saved = self.saved_rows() if self.args.resume else None
                    bound = settings.get('session_id')
                    if saved and bound and bound != saved['intake']['session_id']:
                        raise EnrollError('Existing Hermes state', 'existing Intake guard names a different session',
                                          'restore matching desk bindings; no profile settings were changed')
                    ok_to_resume = True
                self.note(f'{name} in {profile} is already set for this desk; it will be updated')
                continue
            raise EnrollError('Existing Hermes state',
                              f'{name} in the {profile} profile already has settings for another desk ({owner!r}); '
                              'no settings were overwritten', 'keep the existing desk intact; use a separate working '
                              'profile for --role-guard, or the default setup without that optional guard')
        if self.intake_exists:
            owned = ok_to_resume or intake_identity.owns_created_profile(self.desk)
            # Old enrolled desks without the new receipt can be midway through installing
            # the guard. Verify the exact stored session route and saved cwd before writing to that profile.
            if not owned and self.args.resume:
                rows = self.saved_rows()
                if rows:
                    row = rows['intake']
                    out = self.probe(self.hermes_cmd(self.intake, 'config', 'path'))
                    if out.returncode == 0 and out.stdout.strip():
                        db_path = Path(out.stdout.strip().splitlines()[-1]).parent / 'state.db'
                        if db_path.is_file():
                            with closing(sqlite3.connect(readonly_uri(db_path), uri=True, timeout=5)) as db:
                                route = db.execute('select session_key from sessions where id=?',
                                                   (row['session_id'],)).fetchone()
                                owned = route == (f'agent:{self.intake}:local:dm:{row["session_id"]}',)
            if not owned or not (reuse or self.args.resume):
                raise EnrollError('Existing Hermes state', f'the Hermes profile {self.intake} already exists; '
                                  'it can only be resumed for its verified desk',
                                  'rerun this same desk with --resume if owned; otherwise leave it intact and choose a new desk folder')
        self.note('no conflicting Intake profile or guard settings' if not self.intake_exists
                  else f'Intake profile {self.intake} exists and will be reused')
        if not self.args.role_guard:
            self.note('role guard: not installed (optional hardening; --role-guard installs it). The Worker, '
                      'Director and Continuity keep full tool and file access.')

    def check_provider(self):
        got = self.probe(self.hermes_cmd(None, 'config', 'get', 'model.provider', '--json'))
        try:
            configured = json.loads(got.stdout) if got.returncode == 0 else None
        except ValueError:
            configured = None
        requested = sorted({self.settings_for(role)['provider'] for role in ROLES})
        self.note(f'Hermes default provider: {configured!r}; desk routes: {", ".join(requested)}. '
                  'Native enrollment turns, not provider labels, verify access. No credentials are read.')

    def check_worker_python(self):
        worker_python = shutil.which('python')
        if not worker_python:
            self.note('WARNING: no `python` on PATH; the Worker runs the desk scripts as `python ...`.')
            return
        names = []  # the packages requirements.txt pins (websockets and tzdata)
        try:
            for line in (Path(__file__).resolve().parent.parent / 'requirements.txt').read_text(encoding='utf-8').splitlines():
                name = line.split('#', 1)[0].partition('==')[0].strip()
                if name:
                    names.append(name)
        except OSError:
            pass
        names = names or ['websockets', 'tzdata']
        got = self.probe([worker_python, '-c', 'import importlib.util, sys; '
                          'print(",".join(n for n in sys.argv[1:] if importlib.util.find_spec(n) is None) or "OK")',
                          *names], timeout=60)
        words = got.stdout.split()
        if got.returncode or not words:
            missing = names
        else:
            missing = [] if words[-1] == 'OK' else words[-1].split(',')
        if missing:
            self.note(f'WARNING: `python` on PATH ({worker_python}) lacks {", ".join(missing)}; the Worker runs '
                      '`python peer_send.py` (needs websockets) and the calendar skill (needs tzdata). '
                      'Install requirements.txt into that Python too.')

    def desk_files(self):
        self.step('Desk folders, owner sender policy and the Current Objectives record')
        for rel in ('roles/director', 'roles/continuity', 'roles/intake', 'records', 'owner'):
            if not (self.desk / rel).is_dir():
                print(f'      {"would create" if self.dry else "create"}: {shown_path(self.desk / rel, self.desk)}/')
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
        if write_runtime_pointer(self.desk, self.dry):
            print(f'      {"would write" if self.dry else "write"}: {shown_path(self.desk / RUNTIME_POINTER, self.desk)}')
        if not self.dry:
            record = json.loads((self.desk / 'current-objectives.json').read_bytes())
            if record.get('run', {}).get('enabled') is not False or record.get('current_task') is not None:
                raise EnrollError('Objective', 'the desk must be off and idle to publish role notes',
                                  'turn Run off with objectives.py stop, or use a fresh desk')

    def intake_profile(self):
        self.step(f'Intake profile {self.intake}')
        if self.shared:
            self.note('same signed-in profile; leaving your approvals and model defaults untouched')
            return
        if self.intake_exists:
            self.note('profile exists; reusing it')
        else:
            if self.intake == INTAKE_PROFILE:
                raise EnrollError('Intake profile', 'the retained legacy Intake profile is missing',
                                  'restore the correct Hermes home; do not recreate a live profile')
            self.run(self.hermes_cmd(None, 'profile', 'create', self.intake, '--no-alias'), step='Intake profile')
            receipt = self.desk / intake_identity.RECEIPT
            if not self.dry:
                receipt.parent.mkdir(exist_ok=True)
            self.write_new(receipt, (json.dumps(intake_identity.receipt_body(self.desk)) + '\n').encode(), step='Intake profile')
        for key, value in (('approvals.mode', 'smart'), ('agent.max_turns', 'unlimited')):
            self.run(self.hermes_cmd(self.intake, 'config', 'set', key, value), step='Intake profile', quiet=True)

    def gateways(self):
        self.step('Context limits, then make sure a gateway serves each profile')
        # Each role keeps one session for the whole run, and every model call re-sends all of it; old tool output
        # (file reads, terminal results) is most of that. Hermes' deterministic prune (no model call) replaces old
        # tool results with short summaries once a session passes the trigger, keeping the newest messages whole.
        # threshold_tokens caps the session before Hermes' model-written compression, the last resort. The session
        # id never changes, so bindings and guards are untouched. Set before the gateways start, so they load it.
        # Intake has a desk-owned profile. The user's default config may serve unrelated chats;
        # never tune it globally from Setup. The default gateway only hosts fresh role sessions.
        for profile in (() if self.shared else (self.intake,)):
            for key, value in CONTEXT_LIMITS:
                self.run(self.hermes_cmd(profile, 'config', 'set', key, value), step='Context limits', quiet=True)
        for profile in dict.fromkeys(('default', self.intake)):
            self.run(self.hermes_cmd(profile, 'gateway', 'ensure', '--json'), step='Gateway', quiet=True, timeout=240)

    def reasoning_for(self, role) -> str:
        return getattr(self.args, 'worker_reasoning', DEFAULT_WORKER_REASONING) if role == 'worker' else self.args.reasoning

    def settings_for(self, role) -> dict:
        plan = getattr(self.args, 'role_settings', None)
        return plan[role] if plan else dict(provider=self.args.provider, model=self.args.model,
                                            reasoning=self.reasoning_for(role))

    def profile_home(self, profile) -> Path | None:
        if self.dry:
            return None
        out = self.run(self.hermes_cmd(profile, 'config', 'path'), step='Profile home', quiet=True)
        return Path(out.stdout.strip().splitlines()[-1]).parent

    def saved_rows(self) -> dict | None:
        path = self.desk / 'role-bindings.json'
        if not path.exists():
            return None
        try:
            rows = json.loads(path.read_bytes())['roles']
            if set(rows) != set(ROLES):
                raise KeyError('roles')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise EnrollError('Resume', f'{path.as_posix()} cannot be used: {exc}', 'use a fresh desk') from None
        return rows

    async def sessions(self) -> dict:
        """Create (or, on --resume, re-read) the four sessions. A titled create returns the existing session
        of that title, so a resume finds the sessions an interrupted run made; the readback still refuses
        any whose cwd, route or model is not this desk's."""
        self.step('Create the four role sessions over the gateway and read them back')
        sys.path.insert(0, str(ETHOS))
        saved = self.saved_rows() if self.args.resume else None
        if self.shared and not self.dry:
            import monitor, start
            gw=await monitor.Gateway.open('default')
            try:
                listing,error=await gw.rpc('plugins.list')
            finally:
                await gw.close()
            if not start.live_shared_guard(listing,error,self.guard):
                raise EnrollError('Desk file access','Hermes did not confirm loading this desk-specific file tool',
                                  'close and reopen Hermes, then click Check again; no unrestricted fallback or role messages')
        rows = {}
        for role in ROLES:
            profile, cwd = self.profiles[role], self.cwd(role)
            params = {'title': self.titles[role], 'source': 'cli', 'cwd': cwd.as_posix(),
                      **self.settings_for(role),
                      'request_id': uuid.uuid4().hex}
            if role == 'intake':
                params['toolsets'] = ['desk_files_' + self.shared] if self.shared else INTAKE_TOOLSETS
            attach = shown(self.hermes_cmd(profile, 'gateway', 'attach', '--json'))
            sid = saved[role].get('session_id') if saved else None
            if sid:
                print(f'      {"would call" if self.dry else "call"}: {attach} -> session.info {sid} (resume)')
            else:
                shown_params = {k: v for k, v in params.items() if k != 'request_id'}
                print(f'      {"would call" if self.dry else "call"}: {attach} -> session.create {json.dumps(shown_params)}')
            if self.dry:
                rows[role] = {'session_id': sid or f'<{role} session id from Hermes>', 'profile': profile,
                              'route': f'<route of that session in the {profile} state.db>', 'cwd': cwd.as_posix(),
                              'title': self.titles[role], **self.settings_for(role), 'source': 'cli', 'tools': ['<as Hermes reports>']}
                continue
            import monitor
            gw = await monitor.Gateway.open(profile)
            try:
                count = None
                if not sid:
                    created, error = await gw.rpc('session.create', timeout=60, **params)
                    if error or not isinstance(created, dict):
                        raise EnrollError('Sessions', f'session.create for {role} failed: {error}',
                                          f'check `hermes gateway status`, then run: {self.resume_hint()}')
                    sid, count = created.get('session_id'), created.get('message_count')
                info, error = await gw.rpc('session.info', session_id=sid)
            finally:
                await gw.close()
            if error or not isinstance(info, dict):
                raise EnrollError('Sessions', f'session.info for {role} failed: {error}', f'run: {self.resume_hint()}')
            rows[role] = self.readback(role, profile, cwd, sid, info, count)
        return rows

    def readback(self, role, profile, cwd, sid, info, message_count) -> dict:
        problems = []
        if not (isinstance(sid, str) and SESSION_ID.fullmatch(sid)):
            problems.append(f'session id {sid!r} is not local-<64 hex>')
        spec = self.settings_for(role)
        wanted = {'model': spec['model'], 'provider': spec['provider'], 'reasoning_effort': spec['reasoning'],
                  'source': 'cli', 'title': self.titles[role]}
        problems += [f'{key} is {info.get(key)!r}, wanted {value!r}' for key, value in wanted.items() if info.get(key) != value]
        if not same_path(info.get('cwd') or '', cwd):
            problems.append(f'cwd is {info.get("cwd")!r}, wanted {cwd.as_posix()!r}')
        tools = sorted({name for group in (info.get('tools') or {}).values() for name in group})
        expected_intake = ['desk_files_' + self.shared] if self.shared else ['patch', 'read_file', 'search_files', 'write_file']
        if role == 'intake' and tools != expected_intake:
            problems.append(f'Intake tools are {tools}, expected {expected_intake}')
        if message_count not in (0, None):
            problems.append(f'the session already has {message_count} message(s): a session with this title existed')
        home = self.profile_home(profile)
        route = None
        try:
            with closing(sqlite3.connect(readonly_uri(home / 'state.db'), uri=True, timeout=10)) as db:
                found = db.execute('select session_key from sessions where id=?', (sid,)).fetchone()
                route = found[0] if found else None
        except sqlite3.Error as exc:
            problems.append(f'could not read the route from {home / "state.db"}: {exc}')
        names = ('main', 'default') if profile == 'default' else (profile,)
        if route not in {f'agent:{name}:local:dm:{sid}' for name in names}:
            problems.append(f'stored route is {route!r}')
        if problems:
            raise EnrollError('Sessions', f'{role} session {sid} readback does not match: ' + '; '.join(problems),
                              'a chat with this title belongs to another desk: rename or archive it in Hermes '
                              '(titles must be unique), then use a fresh desk')
        self.note(f'{role}: {sid} in {profile}, {info["provider"]} / {info["model"]} / {info["reasoning_effort"]}, '
                  f'{len(tools)} tools')
        return {'session_id': sid, 'profile': profile, 'route': route, 'cwd': cwd.as_posix(), 'title': self.titles[role],
                'provider': info['provider'], 'model': info['model'], 'reasoning': info['reasoning_effort'],
                'source': 'cli', 'tools': tools}

    def write_bindings(self, rows):
        self.step('Write this desk\'s route plan and role-bindings.json from the readback')
        routes = {'schema': 'ethos.role-routes.v1', 'provider': self.args.provider, 'source': 'cli',
                  'note': 'Written by setup/enroll.py. This file, not runtime/ethos/role-routes.json, is the route '
                          'authority for this desk. The owner chooses the route.',
                  'roles': {role: {'profile': self.profiles[role], 'title': self.titles[role], 'model': self.args.model,
                                   'reasoning': self.reasoning_for(role)} for role in ROLES}}
        if getattr(self.args, 'role_settings', None):
            routes['schema'] = 'ethos.role-routes.v2'
            routes.pop('provider')
            for role in ROLES:
                routes['roles'][role].update(self.settings_for(role))
        bindings = {'schema': 'ethos.role-bindings.v1',
                    'note': 'Written by setup/enroll.py from Hermes readback. Local only; never commit it.',
                    'roles': rows}
        self.write_new(self.desk / 'role-routes.json', (json.dumps(routes, indent=2) + '\n').encode(), step='Bindings')
        self.write_new(self.desk / 'role-bindings.json', (json.dumps(bindings, indent=2) + '\n').encode(), step='Bindings')
        self.note('DESK/role-routes.json is the route authority for this desk')

    def shared_plugin(self, verify_only=False):
        if not self.shared: return
        name=self.guard
        home=self.profile_home('default')
        target=(home/'plugins'/name) if home else Path('<Hermes profile home>/plugins')/name
        with tempfile.TemporaryDirectory(prefix='desk-broker-') as temp:
            package=Path(temp)/name
            shutil.copytree(PLUGINS/INTAKE_GUARD_NAME,package,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
            manifest=package/'plugin.yaml'
            manifest.write_text(manifest.read_text('utf-8').replace('name: '+INTAKE_GUARD_NAME,'name: '+name),'utf-8')
            broker=(ETHOS/'shared_intake_plugin.py').read_text('utf-8').replace('PIN = None','PIN = '+repr((self.desk.as_posix(),self.shared)))
            (package/'desk_files.py').write_text(broker,'utf-8')
            with (package/'__init__.py').open('a',encoding='utf-8') as mod:
                mod.write("\nfrom .desk_files import register_desk\ndef register(ctx):\n    register_desk(ctx, IntakeScope, _regular, _block)\n")
            if verify_only and not target.is_dir():
                raise EnrollError('Desk file access','this desk-specific plugin is missing','reopen the same setup to repair it')
            self.install_plugin(package,target)
        if not verify_only:
            self.run(self.hermes_cmd('default','plugins','enable',name,'--no-allow-tool-override'),step='Desk file access')

    def plugins(self, rows):
        self.step('Install, configure and enable the Intake guard plugin'
                  + (' and the optional role guard' if self.args.role_guard else ''))
        sid = {role: rows[role]['session_id'] for role in ROLES}
        settings = {
            'ethos-role-scope': {'desk_root': self.desk.as_posix(), 'ethos_runtime': ETHOS.as_posix(),
                                 'worker_session_id': sid['worker'], 'director_session_id': sid['director'],
                                 'continuity_session_id': sid['continuity']},
            'ethos-intake-scope': {'desk_root': self.desk.as_posix(), 'session_id': sid['intake'],
                                   'order_notice': 'false'},
        }
        for profile, name in self.guards:
            home = self.profile_home(profile)
            target = (home / 'plugins' / name) if home else Path(f'<{profile} profile home>/plugins/{name}')
            if self.shared and name == self.guard:
                continue  # verified and installed before creating Intake's one-tool session
            self.install_plugin(PLUGINS / name, target)
            for key, value in settings[name].items():
                self.run(self.hermes_cmd(profile, 'config', 'set', f'plugins.entries.{name}.settings.{key}', value),
                         step='Plugins', quiet=True)
            self.run(self.hermes_cmd(profile, 'plugins', 'enable', name, '--no-allow-tool-override'), step='Plugins')

    def install_plugin(self, source: Path, target: Path):
        files = sorted(p.relative_to(source) for p in source.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
        print(f'      {"would copy" if self.dry else "copy"}: {source.name} -> {shown_path(target, self.desk)}')
        if self.dry:
            return
        from local_files import is_redirected,local_directory
        local_directory(target.parent,create=True)
        if is_redirected(target):
            raise EnrollError('Plugins','refusing a redirected plugin directory','restore this desk-owned directory before retrying')
        if target.exists():
            actual={p.relative_to(target) for p in target.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
            if actual != set(files) or any(is_redirected(p) for p in target.rglob('*')):
                raise EnrollError('Plugins','existing plugin has unexpected files','restore the desk-owned plugin from this release before retrying')
            same = all((target / rel).is_file() and (target / rel).read_bytes() == (source / rel).read_bytes() for rel in files)
            if not same:
                raise EnrollError('Plugins', f'{target} exists with other content',
                                  'remove that plugin folder (hermes plugins remove) or reconcile it, then run again')
            self.note('same plugin files already installed; kept')
            return
        # Publish the complete plugin in one rename; an interrupted copy never leaves a half-installed guard.
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.agent-desk-plugin-', dir=target.parent) as scratch:
            staged = Path(scratch) / target.name
            staged.mkdir()
            for rel in files:
                (staged / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / rel, staged / rel)
            if target.exists():
                raise EnrollError('Plugins', f'{target} appeared during installation',
                                  'leave it untouched and rerun enrollment after verifying it belongs to this desk')
            staged.rename(target)

    def role_notes(self):
        kind = 'qualified, run-governed' if self.args.qualified_notes else 'held (standby)'
        self.step(f'Publish the {kind} role notes and the Worker task-boundary paragraph')
        argv = [sys.executable, '-B', ETHOS / 'role_notes.py', '--root', self.desk,
                '--bindings', self.desk / 'role-bindings.json', '--routes', self.desk / 'role-routes.json',
                '--worker-task-boundary']
        if self.args.qualified_notes:
            argv.append('--qualified')
        self.note('Worker boundary source: runtime/operator/TASK_BOUNDARY.md')
        publication = self.run(argv, step='Role notes', quiet=True)
        if self.dry:
            return
        # If setup stopped after the final note rename but before this receipt, re-running publishes
        # the same exact bytes and reconstructs the same receipt rather than appending twice.
        sys.path.insert(0, str(ETHOS))
        from local_files import write_json
        from role_notes import worker_boundary
        rendered = json.loads(publication.stdout)['worker']
        receipt = {'schema': 'ethos.task-boundary-receipt.v1', 'source': 'runtime/operator/TASK_BOUNDARY.md',
                   'original_sha256': rendered['base_sha256'], 'combined_sha256': rendered['sha256'],
                   'added': worker_boundary(REPO).decode('utf-8')}
        receipt_path = self.desk / 'operator' / 'TASK_BOUNDARY_RECEIPT.json'
        write_json(receipt_path, receipt, replace=True)

    def refresh(self, rows):
        self.step('Ask Hermes to rebuild each role prompt on its next turn')
        for role in ROLES:
            self.run(self.hermes_cmd(self.profiles[role], 'sessions', 'refresh-prompts', '--session',
                                     rows[role]['session_id'], '--json'), step='Refresh', quiet=True)

    def finish(self):
        py = f'"{Path(sys.executable).as_posix()}" -B'
        d = self.desk.as_posix()
        notes = ('Role notes: qualified (no guard dispatch probe was run).' if self.args.qualified_notes else
                 'Role notes: held, so the roles stay on standby. To let them act on the sample, run this again '
                 'with --resume --qualified-notes (see README).')
        print(f"""
{'DRY RUN complete: nothing was created or changed.' if self.dry else 'ENROLL OK: four role sessions, the Intake guard' + (' and the role guard' if self.args.role_guard else '') + ' and notes are in place. Run is still off.'}
{notes}
DESK/role-routes.json is the route authority for the four native model/reasoning choices.
Find Intake in Hermes: select profile {self.intake}, then chat "{self.titles["intake"]}".
The exact session ID is in {d}/role-bindings.json under roles.intake.
Next:
  1. Verify the Intake route {self.settings_for('intake')['provider']} on the indicated profile.
     Reuse a signed-in supported route where available. Do not give setup a password or key:
       hermes -p {self.intake} model
  2. Turn the desk on:
       {py} "{(ETHOS / 'objectives.py').as_posix()}" --root "{d}" run --owner-input "judge setup" --reason "Process the sandbox sample."
  3. Start the inbox watcher and the monitor in two terminals, then run setup/sample.py (see README).""")

    def run_all(self):
        self.preflight()
        self.desk_files()
        self.intake_profile()
        self.gateways()
        self.shared_plugin()
        rows = asyncio.run(self.sessions())
        self.write_bindings(rows)
        self.plugins(rows)
        self.role_notes()
        self.refresh(rows)
        self.finish()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--desk', required=True, help='the desk folder Setup.cmd prepared')
    ap.add_argument('--provider', default=DEFAULT_PROVIDER, help=f'Hermes provider for all four roles (default {DEFAULT_PROVIDER})')
    ap.add_argument('--model', default=DEFAULT_MODEL, help=f'model for all four roles (default {DEFAULT_MODEL})')
    ap.add_argument('--reasoning', default=DEFAULT_REASONING, choices=REASONING_LEVELS,
                    help=f'reasoning effort for the Director, Continuity and Intake (default {DEFAULT_REASONING})')
    ap.add_argument('--worker-reasoning', default=DEFAULT_WORKER_REASONING, choices=REASONING_LEVELS,
                    help=f'reasoning effort for the Worker (default {DEFAULT_WORKER_REASONING}: it runs the order '
                         'scripts)')
    ap.add_argument('--mailbox', default=DESK_MAILBOX, help=f'the desk mailbox; its domain is internal (default {DESK_MAILBOX})')
    ap.add_argument('--known-sender-domain', action='append', default=[SAMPLE_SENDER_DOMAIN],
                    help=f'a known outside sender domain for owner/sender-policy.json (default {SAMPLE_SENDER_DOMAIN}; repeatable)')
    ap.add_argument('--qualified-notes', action='store_true',
                    help='publish qualified, run-governed role notes so the roles act when Run is on. enroll.py checks '
                         'the session readback but runs NO guard dispatch probe; without this the notes keep the roles '
                         'on standby')
    ap.add_argument('--role-guard', action='store_true',
                    help='also install and enable the optional ethos-role-scope plugin in the working profile, '
                         'which confines the Worker, Director and Continuity to an allow-list. Off by default: by '
                         'owner decision (2026-11-29) those roles have unrestricted tool and file access')
    ap.add_argument('--reuse-existing', action='store_true',
                    help='reuse only an Intake profile verified to belong to this desk; never overwrite another desk')
    ap.add_argument('--resume', action='store_true',
                    help='finish an enrollment of this desk that stopped part way; every step is repeated safely')
    ap.add_argument('--dry-run', action='store_true', help='print every command and file; change nothing')
    ap.add_argument('--role-plan', type=Path, help='JSON file containing exact native routes for four roles')
    args = ap.parse_args(argv)
    try:
        args.role_settings = role_plan.select(Path(args.desk).resolve(), args.role_plan, REASONING_LEVELS)
    except (ValueError, OSError) as exc:
        ap.error(f'invalid --role-plan: {exc}')
    for stream in (sys.stdout, sys.stderr):  # Hermes prints symbols a cp1252 console cannot show
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', args.provider):
        ap.error('--provider must be a Hermes provider name such as openrouter or openai-api')
    if not args.resume and (Path(args.desk) / 'role-bindings.json').exists():
        print('ENROLL FAILED: this desk is already enrolled; use --resume for its existing sessions', file=sys.stderr)
        return 1
    try:
        enrollment = Enrollment(args)
    except (ValueError, OSError, EnrollError) as exc:
        print(f'ENROLL FAILED: {exc}; confirm this is the original desk folder and keep its bindings intact.', file=sys.stderr)
        return 1
    try:
        enrollment.run_all()
        return 0
    except EnrollError as err:
        print(f'\nENROLL FAILED at step "{err.step}": {err.problem}\nNext: {err.action}', file=sys.stderr)
        return 1
    except Exception as exc:  # gateway, websocket, JSON, subprocess and file errors: no traceback for a judge
        kind = type(exc).__name__
        known = (OSError, subprocess.SubprocessError, ValueError, KeyError, sqlite3.Error, TimeoutError)
        try:
            from websockets.exceptions import WebSocketException
            known += (WebSocketException,)
        except ImportError:
            pass
        if not isinstance(exc, known):
            raise
        print(f'\nENROLL FAILED at step "{enrollment.current}": {kind}: {exc}\n'
              f'Next: check `hermes gateway status` and the message above, then run: {enrollment.resume_hint()}',
              file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
