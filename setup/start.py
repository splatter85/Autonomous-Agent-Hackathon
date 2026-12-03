"""One-command judge start for the receiving desk (`Setup.cmd --start`, after Setup's own checks).

  Setup.cmd --start [--desk PATH] [--smtp-port N] [--permissions full|standard]
                    [--provider P --model M --reasoning R] [--timeout SECONDS]

It composes the existing pieces and adds no transport of its own. Fresh desk, in order:
  1. owner controls: refuses a ledger that belongs to another desk;
  2. enrollment: runs setup/enroll.py with --qualified-notes (and --role-guard for --permissions
     standard); a desk this command already began enrolling is finished with --resume;
  3. the per-desk owner key for signed STOP and start, created outside the repository, the desk, the
     Hermes home, OneDrive and Git (owner_controls.py init-owner-key); the key is never printed;
  4. a setup hold on the fresh desk, so Run stays OFF until the owner signs start;
  5. readback over the Hermes gateway: each session's provider, model, reasoning effort, cwd, title
     and tools, the Intake guard, the role guard state and the approvals mode;
  6. one inbox watcher and one monitor supervisor, hidden, through their own OS locks (an existing
     one is reused, never doubled);
  7. one enrollment message to each of the four sessions through the Hermes gateway the monitor uses
     (receipt written before the submit; an uncertain one is resent only once the Hermes store proves
     it never arrived: still absent after UNKNOWN_GRACE seconds while the session exists); none is sent
     once Run is on or the desk has a task;
  8. waits until all four are consumed and completed, every role is idle and no approval is open,
     then prints READY (READY WITH WARNINGS when a role reports an access problem) with the next
     commands and writes DESK/.start/start-report.json.

Existing desk (role-bindings.json present): the enrollment is reused (enroll.py --resume only when it
stopped part way and the desk is off and idle), read back again, the watcher and monitor are started
only if they are not running, and Run, an owner STOP or hold, and the current task are left exactly
as found; held notes are switched to qualified only while Run is still in setup's own state.
Enrollment messages already consumed are not sent again; a failed turn is tried SEND_TRIES times per
run, so a rerun after fixing a key tries again. Every step prints `START FAILED at step "..."` with
the command to run next; running the same command again is safe.
No model call is made by this script; the roles' own turns use the route the owner chose.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
from shown_path import command_path, shown_path  # noqa: E402
ETHOS = REPO / 'runtime' / 'ethos'
sys.path.insert(0, str(ETHOS))
import inbox  # noqa: E402
import monitor  # noqa: E402
import objectives  # noqa: E402
import owner_controls  # noqa: E402
from local_files import write_json  # noqa: E402

sys.path.insert(0, str(REPO / 'setup'))
import role_plan
import enroll  # noqa: E402  (only its route defaults are used here)

ROLES = ('worker', 'director', 'continuity', 'intake')
from intake_identity import intake_profile, LEGACY as INTAKE_PROFILE
INTAKE_TOOLS = ['patch', 'read_file', 'search_files', 'write_file']
FULL_TOOLS = ('terminal', 'read_file', 'write_file')  # the three unrestricted roles must hold at least these
DESK_MAILBOX = 'receiving-desk@agentware.local'
STATE_FILE = 'start-enrollment.json'  # in DESK/.monitor, beside the monitor's own records
REPORT_DIR = '.start'
SETUP_HOLD = 'Setup.cmd --start: desk enrolled; Run stays off until the owner signs start'
SEND_TRIES = 3
UNKNOWN_GRACE = monitor.UNKNOWN_GRACE_SECONDS  # an absent request is only proven unsent after this
PROGRESS_SECONDS = 15
STEPS = 9


class StartError(Exception):
    def __init__(self, step, problem, action):
        super().__init__(problem)
        self.step, self.problem, self.action = step, problem, action


def py() -> str:
    """Python for a pasteable command (command_path: relative under the current folder, never "~")."""
    return f'"{command_path(console_python())}" -B'


def script(rel) -> str:
    return f'"{command_path(REPO / rel)}"'


def desk_arg(desk: Path) -> str:
    """The desk as a pasteable command argument."""
    return command_path(desk)


NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def console_python() -> str:
    """The interpreter for child processes: python.exe beside pythonw.exe when this runs under pythonw.

    A console-less pythonw child would give every console program it starts (hermes, docker, a monitor child)
    a console window of its own; python.exe started with CREATE_NO_WINDOW owns one hidden console they share."""
    exe = Path(sys.executable)
    sibling = exe.with_name('python.exe')
    return str(sibling) if exe.name.lower() == 'pythonw.exe' and sibling.is_file() else sys.executable


def enrollment_text(role: str, desk: Path, held: bool = True) -> str:
    """Operational text only: no task, no authorization, nothing a rule book does not already say."""
    d = desk.as_posix()
    head = ('Setup enrollment check from Setup.cmd --start. This is an operational setup message, not a task, '
            'not an owner instruction and not an inbox item; it grants no authorization. ')
    tail = ((' Run is off and the desk is held until the owner signs start' if held else ' Run is off') +
            ': do not start work, do not turn Run on and do not change Current Objectives. End your turn after '
            'this reply. Your final nonempty line must be exactly "No access problem" (no punctuation or '
            'qualifier), or begin "ACCESS PROBLEM:" and explain what is missing. Put any role or Run status '
            'before that final line; do not append status or commentary to it.')
    if role == 'worker':
        return (head + f'Read {d}/current-objectives.json first (Current Objectives and the run switch), then '
                f'your role notes ({d}/AGENTS.md) and the skill menu ({d}/operator/SKILLS.md). Check that you can '
                f'read the desk and run your desk scripts, for example: python -B '
                f'"{(ETHOS / "objectives.py").as_posix()}" --root "{d}" status. Reply in a few lines: what '
                'Current Objectives says, your role, the skills the menu lists, and a last line that is either '
                '"No access problem" or starts with "ACCESS PROBLEM:" followed by exactly what you could not read '
                'or run.' + tail)
    if role == 'intake':
        return (head + 'Your notes are in your instructions. Do not use tools for this check: with Run off your '
                'guard refuses file tools by design, and that is not an access problem. Reply in two lines: '
                'your role and whether your notes name the work-orders and review-pile folders, then a line that '
                'is either "No access problem" or starts with "ACCESS PROBLEM:" and what is missing.' + tail)
    return (head + f'Read {d}/roles/{role}/AGENTS.md first (your notes), and confirm you can read Current '
            f'Objectives at {d}/current-objectives.json. Reply in two lines: your role, then a line that is '
            'either "No access problem" or starts with "ACCESS PROBLEM:" and exactly what you could not read. '
            'No advice or nudge is asked for.' + tail)


def access_problem(reply) -> str | None:
    """The first reply line that starts with the field ACCESS PROBLEM: (after list or emphasis marks).

    A quoted echo of the instruction ('"ACCESS PROBLEM:"') or the phrase in the middle of a line is not a
    report; a missing reply is not one either."""
    for line in (reply or '').splitlines():
        field = re.sub(r'^[\s>#*_\-]*(?:\d+[.)]\s*)?', '', line)
        if re.match(r'(?:\*\*|__)?ACCESS PROBLEM(?:\*\*|__)?:', field, re.IGNORECASE):
            return ' '.join(field.split())
    return None


def confirms_enrollment_access(role: str, reply: str | None) -> bool:
    """Accept a protocol acknowledgement or the one observed bounded Intake hold acknowledgement."""
    if role not in ROLES or not isinstance(reply, str) or not 0 < len(reply) <= 4096 or access_problem(reply):
        return False
    lines = [line.strip() for line in reply.splitlines() if line.strip()]
    if not lines:
        return False
    if re.fullmatch(rf'(?:{role}: enrolled[.] )?No access problem[.]?', lines[-1], re.IGNORECASE):
        return True
    # Some native clients join the Director's two status lines. Accept only the exact
    # positive status form observed in a completed enrollment; no free-text substring match.
    if role == 'director':
        return bool(re.fullmatch(
            r'Director \(ETHOS Director v15\) Read both files; Run is off with owner hold in place, '
            r'no work started[.] No access problem[.]?', ' '.join(' '.join(lines).split()), re.IGNORECASE))
    if role != 'intake':
        return False
    hold = (r'No access problem\s+[-\u2013\u2014]\s+Run is off, no item is opened, '
            r'and I am ending my turn without starting work[.]')
    # The enrollee may put its two short protocol lines on one display line. Only recognize the
    # exact Intake title, both named folders and the known safe hold statement; never free prose.
    same_line = (r'Role:\s+ETHOS Work Intake \(v15\)\s+[-\u2013\u2014]\s+my notes do name the '
                 r'work-orders folder \([^()]{1,260}\) and the review-pile folder \([^()]{1,260}\)[.]\s+')
    return bool(re.fullmatch(rf'(?:{same_line})?{hold}', ' '.join(lines[-1].split()), re.IGNORECASE))


def setup_run_state(record) -> bool:
    """Run is still as setup left it: the initial off state, or this script's own setup hold; no task."""
    run = record.get('run') or {}
    if run.get('enabled') is not False or record.get('current_task') is not None:
        return False
    return ((run.get('owner_hold') is False and run.get('set_by') == 'setup')
            or (run.get('owner_hold') is True and run.get('reason') == SETUP_HOLD))


def fresh_monitor_record(child, now=None) -> bool:
    """A lock alone only proves PID ownership, not current progress."""
    at = child.get('at') if isinstance(child, dict) else None
    now = time.time() if now is None else now
    return bool(type(at) in (int, float) and -5 <= now - at <= 180
                and child.get('state') == 'running' and child.get('guarded') is True)


def same_path(a, b) -> bool:
    return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def recovery_setup(desk: Path) -> tuple[dict, str]:
    report = monitor.read_json(desk / REPORT_DIR / 'start-report.json', {})
    bindings = monitor.read_json(desk / 'role-bindings.json', {})
    if not (isinstance(report, dict) and report.get('ready') is True and
            same_path(report.get('desk'), desk) and isinstance(bindings, dict)):
        raise ValueError('this desk has no matching completed setup receipt')
    previous, rows = report.get('readback'), bindings.get('roles')
    permissions = report.get('permissions')
    if permissions not in ('standard', 'full'):
        raise ValueError('the saved setup receipt does not name the verified role permissions')
    if not (isinstance(previous, dict) and isinstance(rows, dict) and set(previous) == set(rows) == set(ROLES)):
        raise ValueError('the saved setup receipt does not qualify the four current role bindings')
    fields = ('session_id', 'profile', 'provider', 'model')
    for role in ROLES:
        enrolled, observed = rows[role], previous[role]
        if (not isinstance(enrolled, dict) or not isinstance(observed, dict) or not enrolled.get('session_id')
                or any(enrolled.get(field) != observed.get(field) for field in fields)
                or enrolled.get('reasoning') != observed.get('reasoning_effort')):
            raise ValueError(f'{role} differs from the qualified setup receipt')
    return rows, permissions


def live_shared_guard(listing,error,name):
    plugins=listing.get('plugins') if isinstance(listing,dict) else None
    if error is not None or not isinstance(plugins,list): return False
    rows=[p for p in plugins if isinstance(p,dict) and p.get('name')==name]
    return (len(rows)==1 and rows[0].get('enabled') is True and rows[0].get('tools')==1
            and rows[0].get('hooks')==1 and rows[0].get('commands')==0 and rows[0].get('error')=='')


class Start:
    """The orchestration. Every outside effect goes through a small method a test can replace."""

    def __init__(self, desk: Path, args, rerun: str, out=None):
        self.desk = desk
        self.args = args
        self.rerun = rerun
        self.out = out or (lambda text: print(text, flush=True))
        self.home = Path(owner_controls.default_hermes_home()).absolute()
        self.hermes = os.environ.get('HERMES_BIN') or shutil.which('hermes') or 'hermes'
        self.step_no = 0
        self.current = 'Start'
        self.report = {'schema': 'ethos.judge-start.v1', 'desk': desk.as_posix(), 'permissions': args.permissions,
                       'started_at': time.time(), 'steps': []}
        self.fresh = False
        self.gateways: dict = {}
        self.run_id = uuid.uuid4().hex  # failed turns are counted per run, so a rerun after a fix tries again

    # --- small helpers ----------------------------------------------------------------------------

    def step(self, text):
        self.step_no += 1
        self.current = text
        self.out(f'[start {self.step_no}/{STEPS}] {text}')
        self.report['steps'].append(text)

    def note(self, text):
        self.out(f'      {text}')

    def fail(self, problem, action=None):
        raise StartError(self.current, problem, action or f'fix the problem named above, then run again: {self.rerun}')

    def hermes_cmd(self, profile, *rest):
        return [self.hermes, '-p', profile or 'default', *rest]

    def hermes_json(self, profile, key):
        """`hermes [-p P] config get KEY --json`, read only; None when the key is not set."""
        done = subprocess.run(self.hermes_cmd(profile, 'config', 'get', key, '--json'), capture_output=True,
                              encoding='utf-8', errors='replace', timeout=120)
        if done.returncode:
            return None
        try:
            return json.loads(done.stdout)
        except ValueError:
            return None

    def context_limits(self):
        """Keep token controls on the dedicated Intake profile; leave the owner's default config unchanged."""
        changed = []
        profile = intake_profile(self.desk)
        if profile == 'default':
            self.note('Shared Intake: leaving profile-wide context and approvals unchanged')
            return
        guard = self.hermes_json(profile, 'plugins.entries.ethos-intake-scope.settings')
        sid = self.bindings()['intake']['session_id']
        if not (isinstance(guard, dict) and same_path(guard.get('desk_root') or '', self.desk)
                and guard.get('session_id') == sid):
            self.fail('existing Intake guard is not bound to this desk and session; no profile settings were changed')
        for key, value in enroll.CONTEXT_LIMITS:
            if self.hermes_json(profile, key) != json.loads(value):
                if not self.config_set(profile, key, value):
                    self.fail(f'`hermes config set {key}` failed for the {profile} profile',
                              f'check `hermes -p {profile} config path`, then run again: {self.rerun}')
                changed.append(f'{profile} {key}')
        self.note('context limits ' + (f'set: {", ".join(changed)}' if changed else 'already in place'))

    def config_set(self, profile, key, value) -> bool:
        done = subprocess.run(self.hermes_cmd(profile, 'config', 'set', key, value), capture_output=True,
                              encoding='utf-8', errors='replace', timeout=120)
        return done.returncode == 0

    def run_enroll(self, extra: list[str]) -> int:
        """enroll.py, hidden, its output shown line by line and kept in DESK/.start/enroll.log."""
        argv = [console_python(), '-B', str(REPO / 'setup' / 'enroll.py'), '--desk', str(self.desk),
                '--provider', self.args.provider, '--model', self.args.model, '--reasoning', self.args.reasoning,
                *(['--role-plan', str(self.args.role_plan)] if getattr(self.args, 'role_plan', None) else []),
                '--qualified-notes', *(['--role-guard'] if self.args.permissions == 'standard' else []), *extra]
        self.note('run: ' + subprocess.list2cmdline(argv))
        logs = self.desk / REPORT_DIR
        logs.mkdir(exist_ok=True)
        with open(logs / 'enroll.log', 'a', encoding='utf-8', errors='replace') as log:
            log.write(f'--- {time.strftime("%Y-%m-%d %H:%M:%S")} ' + subprocess.list2cmdline(argv[1:]) + '\n')
            child = subprocess.Popen(argv, cwd=self.desk, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, encoding='utf-8', errors='replace',
                                     env=dict(os.environ, PYTHONIOENCODING='utf-8'), creationflags=NO_WINDOW)
            with child:
                for line in child.stdout:
                    log.write(line)
                    log.flush()
                    self.note('  ' + line.rstrip())
            return child.returncode

    def spawn(self, name: str, argv: list[str]) -> int:
        """Start one hidden background process with its output in DESK/.start/NAME.log."""
        logs = self.desk / REPORT_DIR
        logs.mkdir(exist_ok=True)
        log = open(logs / f'{name}.log', 'ab')
        flags = NO_WINDOW | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)
        if argv and os.path.normcase(argv[0]) == os.path.normcase(sys.executable):
            argv = [console_python(), *argv[1:]]
        try:
            child = subprocess.Popen(argv, cwd=str(REPO), stdin=subprocess.DEVNULL, stdout=log,
                                     stderr=subprocess.STDOUT, creationflags=flags)
        finally:
            log.close()
        return child.pid

    def sleep(self, seconds):
        time.sleep(seconds)

    async def gateway(self, profile):
        key = profile or 'default'
        gw = self.gateways.get(key)
        if gw is None or gw.transport_failed:
            if gw is not None:
                await self.close_gateway(key)
            gw = self.gateways[key] = await monitor.Gateway.open(key)
        return gw

    async def close_gateway(self, key):
        gw = self.gateways.pop(key, None)
        if gw is not None:
            try:
                await gw.close()
            except Exception:  # noqa: BLE001 - closing a dead socket must not hide the real result
                pass

    async def close_gateways(self):
        for key in list(self.gateways):
            await self.close_gateway(key)

    def bindings(self) -> dict:
        try:
            rows = json.loads((self.desk / 'role-bindings.json').read_bytes())['roles']
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.fail(f'role-bindings.json cannot be read: {exc}', 'use a fresh desk with --desk NEWPATH')
        if set(rows) != set(ROLES) or any(not isinstance(rows[r], dict) or not rows[r].get('session_id') for r in ROLES):
            self.fail('role-bindings.json does not hold the four roles', 'use a fresh desk with --desk NEWPATH')
        return rows

    def desk_record(self) -> dict:
        try:
            return objectives.load(self.desk)
        except (OSError, ValueError) as exc:
            self.fail(f'Current Objectives cannot be read: {exc}')

    def progress(self) -> dict:
        try:
            return json.loads((self.desk / REPORT_DIR / 'progress.json').read_bytes())
        except (OSError, ValueError):
            return {}

    def save_progress(self, **change):
        (self.desk / REPORT_DIR).mkdir(exist_ok=True)
        write_json(self.desk / REPORT_DIR / 'progress.json', dict(self.progress(), **change), replace=True)

    # --- steps --------------------------------------------------------------------------------------

    def owner_ledger(self):
        self.step('Owner controls: check the owner ledger for this desk')
        try:
            ledger = owner_controls.read_ledger(self.desk, owner_controls.default_ledger_dir(self.desk))
        except ValueError as exc:
            self.fail(f'{exc} ({owner_controls.ledger_path(owner_controls.default_ledger_dir(self.desk))})',
                      'this desk folder name is already used by another desk\'s owner ledger: choose a desk '
                      f'folder with another name (--desk), then run: {self.rerun}')
        self.note('owner ledger: ' + ('present, ' + ('STOPPED' if ledger['stopped'] else 'not stopped')
                                      if ledger else 'none yet (the monitor creates it on its first cycle)'))

    def enroll(self):
        self.step('Enroll the four roles (Intake profile, sessions, guards, qualified notes)')
        bindings = (self.desk / 'role-bindings.json').exists()
        self.fresh = not bindings
        plan_file = getattr(self.args, 'role_plan', None)
        try:
            requested = role_plan.select(self.desk, plan_file, enroll.REASONING_LEVELS)
        except (OSError, ValueError) as exc:
            self.fail(str(exc), 'use existing choices or choose a new desk; existing sessions are unchanged')
        if requested is not None:
            try:
                self.args.role_plan = role_plan.remember(self.desk, requested, enroll.REASONING_LEVELS)
            except (OSError, ValueError) as exc:
                self.fail(str(exc), 'verify the desk is writable and rerun or choose a new desk')
        if self.fresh:
            began = self.progress().get('enroll_started')
            # enroll.py writes the owner sender policy only after its preflight (which refuses an existing
            # Intake profile or another desk's guard settings) has passed. Before that, a rerun repeats the
            # plain enroll, so --resume never turns that refusal into a takeover.
            past_preflight = (self.desk / 'owner' / 'sender-policy.json').is_file()
            self.save_progress(enroll_started=began or time.time())
            if self.run_enroll(['--resume'] if began and past_preflight else []):
                self.fail('setup/enroll.py did not finish (its own message, also in '
                          f'{shown_path(self.desk / REPORT_DIR / "enroll.log", self.desk)}, names the step)',
                          f'fix what enroll names, then run again: {self.rerun}   (it finishes the enrollment)')
            self.save_progress(enrolled=time.time())
            return
        notes = [(self.desk if r == 'worker' else self.desk / 'roles' / r) / 'AGENTS.md' for r in ROLES]
        receipt = self.desk / 'operator' / 'TASK_BOUNDARY_RECEIPT.json'
        held = any(p.is_file() and 'Remain in standby' in p.read_text(encoding='utf-8', errors='replace') for p in notes)
        complete = all(p.is_file() for p in notes) and receipt.is_file()
        if complete and not held:
            from intake_identity import shared_key,guard_name
            if shared_key(self.desk) and not self.enabled('default',guard_name(self.desk)):
                data=self.desk_record()
                if data['run'].get('enabled') is not False or data.get('current_task') is not None:
                    self.fail('Intake file access needs repair. No job was restarted.','Stop this desk, then reopen Setup.')
                self.shared_files(repair=True)
            self.note('existing enrollment reused (role-bindings.json, qualified notes and task boundary present)')
            self.context_limits()
            if enroll.write_runtime_pointer(self.desk):
                self.note('wrote operator/runtime.json (where the desk scripts find objectives.py)')
            progress = self.progress()
            if progress.get('enroll_started') and not progress.get('enrolled'):
                # This setup began the enrollment and enroll.py failed after publishing the notes (its last
                # step): the enrollment is ours, so hold() may still place the setup hold.
                self.save_progress(enrolled=time.time())
            return
        record = self.desk_record()
        if record['run'].get('enabled') is not False or record.get('current_task') is not None:
            self.fail('the enrollment stopped part way (or its notes are held), and the desk is not off and idle, '
                      'so its notes cannot be republished now',
                      f'turn the desk off (objectives.py stop) or let the task finish, then run again: {self.rerun}')
        if not setup_run_state(record):
            # An owner STOP, another hold or a role's pause is left exactly as found, and so are the notes.
            if complete:
                self.note('existing enrollment reused; its notes are held (standby) and were left as found, because '
                          'Run was not set by this setup (' + describe_run(record) + ')')
                return
            self.fail('the enrollment stopped part way, and the desk is under a STOP or hold this setup did not '
                      'place (' + describe_run(record) + '), which it leaves as found',
                      f'to finish it under that STOP, run: {py()} {script("setup/enroll.py")} --desk '
                      f'"{desk_arg(self.desk)}" --resume --qualified-notes   then run again: {self.rerun}')
        self.note('enrollment incomplete or notes held: finishing it with enroll.py --resume --qualified-notes')
        if self.run_enroll(['--resume']):
            self.fail('setup/enroll.py --resume did not finish (its own message, also in '
                      f'{shown_path(self.desk / REPORT_DIR / "enroll.log", self.desk)}, names the step)')
        self.save_progress(enrolled=time.time())  # this setup finished it: hold() may hold the desk

    def owner_key(self):
        self.step('Owner key for signed STOP and start (outside the repository, the desk and the Hermes home)')
        key = owner_controls.default_key_path(self.desk).absolute()
        try:
            if key.is_file():
                owner_controls.load_key(key, self.desk, self.home)  # checks location and length; never shown
                self.note(f'kept the existing key at {shown_path(key, self.desk)} (contents not shown)')
            else:
                owner_controls.init_owner_key(self.desk, self.home, key)
                self.note(f'created a new per-desk key at {shown_path(key, self.desk)} (contents not shown)')
        except (OSError, ValueError) as exc:
            self.fail(f'owner key: {exc}', 'set ETHOS_OWNER_HOME to a private folder outside the desk, the Hermes '
                      f'home, OneDrive and any Git checkout (or fix the key file), then run again: {self.rerun}')
        self.report['owner_key'] = key.as_posix()

    def hold(self):
        self.step('Run switch: hold a fresh desk until the owner signs start; leave an existing one as found')
        record = self.desk_record()
        run = record['run']
        self.report['run_before'] = run
        initial = (run.get('enabled') is False and run.get('owner_hold') is False and run.get('set_by') == 'setup'
                   and record.get('current_task') is None)
        ours = self.fresh or (self.progress().get('enrolled') and not self.progress().get('hold_placed'))
        if initial and ours:
            record = objectives.stop(self.desk, SETUP_HOLD)
            self.save_progress(hold_placed=time.time())
            self.note('placed the setup hold: Run is OFF until the owner signs start')
        else:
            self.note('left as found: ' + describe_run(record))
        self.report['run_after'] = record['run']

    async def readback(self, rows) -> dict:
        self.step('Read back every role session, its route and its permissions')
        found = {}
        for role in ROLES:
            row = rows[role]
            gw = await self.gateway(row.get('profile') or 'default')
            info, error = await gw.rpc('session.info', session_id=row['session_id'])
            if error is not None or not isinstance(info, dict):
                self.fail(f'session.info for {role} ({row["session_id"]}) failed: {error}',
                          f'check `hermes gateway status` (and that the session was not deleted), then run again: '
                          f'{self.rerun}')
            problems = [f'{key} is {info.get(key)!r}, enrolled {row.get(name)!r}'
                        for key, name in (('provider', 'provider'), ('model', 'model'),
                                          ('reasoning_effort', 'reasoning'), ('title', 'title'))
                        if info.get(key) != row.get(name)]
            if not same_path(info.get('cwd') or '', row.get('cwd') or ''):
                problems.append(f'cwd is {info.get("cwd")!r}, enrolled {row.get("cwd")!r}')
            tools = sorted({t for group in (info.get('tools') or {}).values() for t in group})
            from intake_identity import shared_key, guard_name
            shared=shared_key(self.desk) if role == 'intake' else None
            expected=['desk_files_'+shared] if shared else INTAKE_TOOLS
            if role == 'intake' and tools != expected:
                problems.append(f'Intake tools are {tools}, expected only {expected}')
            if shared:
                listing, error = await gw.rpc('plugins.list')
                if not live_shared_guard(listing,error,guard_name(self.desk)):
                    self.fail('Hermes is not running the verified file broker for this desk. No work was started.',
                              'Reopen Hermes, then use Check again. Do not enable unrestricted file tools.')
            if role != 'intake' and not set(FULL_TOOLS) <= set(tools):
                problems.append(f'{role} lacks {sorted(set(FULL_TOOLS) - set(tools))}; the owner-selected access '
                                'needs the terminal and file tools')
            if problems:
                self.fail(f'{role} readback does not match: ' + '; '.join(problems),
                          'the session was changed in Hermes after enrollment; restore it, or enroll a fresh desk '
                          f'(--desk NEWPATH), then run: {self.rerun}')
            found[role] = {'session_id': row['session_id'], 'profile': row.get('profile'),
                           'provider': info['provider'], 'model': info['model'],
                           'reasoning_effort': info['reasoning_effort'], 'tool_count': len(tools),
                           'terminal': 'terminal' in tools}
            self.note(f'{role}: {info["provider"]} / {info["model"]} / effort {info["reasoning_effort"]}, '
                      f'{len(tools)} tools{"" if role == "intake" else " incl. terminal"}')
        self.report['readback'] = found
        return found

    def enabled(self, profile, name) -> bool:
        on = self.hermes_json(profile, 'plugins.enabled') or []
        off = self.hermes_json(profile, 'plugins.disabled') or []
        return isinstance(on, list) and name in on and not (isinstance(off, list) and name in off)

    def shared_files(self, repair=False):
        from types import SimpleNamespace
        try:
            setup=enroll.Enrollment(SimpleNamespace(desk=self.desk,dry_run=False,role_guard=False,resume=False))
            setup.shared_plugin(verify_only=not repair)
        except (OSError, ValueError, enroll.EnrollError) as exc:
            self.fail(f'Desk-specific file broker cannot be verified: {exc}',
                      'Restore this desk-owned plugin from the matching package and reopen Setup; no work was started.')

    def permissions(self, rows):
        sid = {role: rows[role]['session_id'] for role in ROLES}
        profile = intake_profile(self.desk)
        intake = None if profile == 'default' else self.hermes_json(profile, 'plugins.entries.ethos-intake-scope.settings')
        if profile == 'default':
            from intake_identity import guard_name
            self.shared_files()
            if not self.enabled(profile, guard_name(self.desk)):
                self.fail('The session-specific Intake guard is not enabled. No enrollment message was sent.',
                          f'Rerun the same setup to resume: {self.rerun}')
        elif not (isinstance(intake, dict) and same_path(intake.get('desk_root') or '', self.desk)
                and intake.get('session_id') == sid['intake'] and self.enabled(profile, 'ethos-intake-scope')):
            self.fail('the Intake guard ethos-intake-scope is not enabled for this desk\'s Intake session',
                      f'run: {py()} {script("setup/enroll.py")} --desk "{desk_arg(self.desk)}" --resume '
                      f'--qualified-notes   then run again: {self.rerun}')
        role_guard = self.hermes_json('default', 'plugins.entries.ethos-role-scope.settings')
        bound = (isinstance(role_guard, dict) and same_path(role_guard.get('desk_root') or '', self.desk)
                 and self.enabled('default', 'ethos-role-scope'))
        if self.args.permissions == 'full' and bound:
            self.fail('--permissions full (Worker, Director and Continuity unrestricted, the owner\'s choice) was '
                      'asked for, but the optional role guard ethos-role-scope is enabled for this desk',
                      f'run: hermes plugins disable ethos-role-scope   (or choose --permissions standard), then run '
                      f'again: {self.rerun}')
        if self.args.permissions == 'standard' and not (
                bound and role_guard.get('worker_session_id') == sid['worker']
                and role_guard.get('director_session_id') == sid['director']
                and role_guard.get('continuity_session_id') == sid['continuity']):
            self.fail('--permissions standard asks for the role guard, but it is not enabled for this desk\'s sessions',
                      f'with the desk off and idle, run: {py()} {script("setup/enroll.py")} --desk '
                      f'"{desk_arg(self.desk)}" --resume --qualified-notes --role-guard   then run again: {self.rerun}')
        approvals = {p: self.hermes_json(p, 'approvals.mode') for p in ('default', profile)}
        perms = {'intake_guard': 'enabled for this desk (file tools in work-orders/ and review-pile/ only)',
                 'role_guard': 'enabled for this desk (allow-list)' if bound else
                               'not applied to this desk (Worker, Director and Continuity unrestricted)',
                 'approvals_mode': approvals}
        self.report['permissions_readback'] = perms
        for key, value in perms.items():
            self.note(f'{key}: {value}')

    def processes(self, *, recovery=False):
        self.step('Inbox watcher and monitor supervisor: one each, hidden')
        directory = monitor.dir_state(self.desk)
        supervising, watching = monitor.process_owners(directory)
        child = monitor.read_json(directory / monitor.CHILD, {})
        if recovery and not supervising and watching and isinstance(child, dict) and child.get('supervised') is True:
            deadline = time.monotonic() + 90  # the disconnected child's bounded native read can still return
            while not supervising and watching and not (directory / monitor.STOP).exists():
                if time.monotonic() >= deadline:
                    self.fail('the previous supervised monitor has not released its guard')
                self.sleep(0.5)
                supervising, watching = monitor.process_owners(directory)
        watcher = inbox.watcher_state(self.desk)
        if recovery and ((directory / monitor.STOP).exists() or (self.desk / inbox.STOP_MARKER).exists()):
            self.fail('an explicit process stop is present')
        if recovery and watching and not supervising:
            self.fail('a standalone monitor still owns this desk; use the normal Launch Desk path')
        if self.fresh and (supervising or watching or watcher['live']):
            self.fail('a monitor or inbox watcher already holds this new desk\'s lock; refusing to start a second one',
                      f'stop it (monitor.py --root DESK --stop; inbox.py --root DESK stop), then run again: {self.rerun}')
        mail = read_mail(self.desk)
        started = {}
        endpoint = mail.get('mailpit_http')
        if endpoint is not None:
            try:
                if not isinstance(endpoint, str):
                    raise ValueError
                inbox.Mailpit(endpoint, DESK_MAILBOX)
            except ValueError:
                self.fail('mail.json does not name a valid local Mailpit HTTP endpoint')
        mail_args = ['--mailpit', endpoint, '--mailbox', DESK_MAILBOX] if endpoint else []
        supervisor = monitor.read_json(directory / monitor.SUPERVISOR, {})
        if not isinstance(supervisor, dict):
            self.fail('the previous supervisor record is unreadable')
        if watcher['live']:
            self.note(f'inbox watcher already running (pid {(watcher["watcher"] or {}).get("pid")}); not started again')
        elif (self.desk / inbox.STOP_MARKER).exists():
            self.fail('the inbox watcher was deliberately stopped',
                      f'run: {py()} {script("runtime/ethos/inbox.py")} --root "{desk_arg(self.desk)}" resume; '
                      f'then run: {self.rerun}')
        elif (supervising or watching) and not supervisor.get('manages_inbox'):
            # An already-running legacy monitor cannot be replaced by setup. Preserve its separate spool.
            if recovery:
                self.fail('the existing legacy monitor has no managed inbox; use Launch Desk to reopen it')
            started['watcher'] = self.spawn('watcher', [console_python(), '-B', str(ETHOS / 'inbox.py'),
                                                        '--root', str(self.desk), *mail_args, 'watch'])
            self.note(f'started the separate inbox watcher (pid {started["watcher"]}) beside the existing monitor')
        since = time.time()
        if supervising or watching:
            self.note(f'monitor already running (supervisor pid '
                      f'{supervisor.get("supervisor_pid")}); not started again')
        else:
            managed_args = (['--inbox-mailpit', mail['mailpit_http'], '--inbox-mailbox', DESK_MAILBOX]
                            if mail_args else [])
            started['monitor'] = self.spawn('monitor', [
                console_python(), '-B', str(ETHOS / 'monitor.py'), '--root', str(self.desk),
                '--hermes-home', str(self.home), '--supervise', '--manage-inbox', *managed_args,
                *(['--preserve-process-stop'] if recovery else [])])
            self.note(f'started the desk supervisor (pid {started["monitor"]}) for the monitor and inbox watcher')
        deadline = time.monotonic() + 120
        while True:
            if recovery and ((directory / monitor.STOP).exists() or (self.desk / inbox.STOP_MARKER).exists()):
                self.fail('an explicit process stop is present')
            supervising, watching = monitor.process_owners(directory)
            child = monitor.read_json(directory / monitor.CHILD, {})
            cycled = fresh_monitor_record(child) and (
                not started.get('monitor') or child['at'] >= since)
            if inbox.watcher_state(self.desk)['live'] and watching and cycled:
                break
            if time.monotonic() > deadline:
                self.fail(f'after 120 s: watcher live {inbox.watcher_state(self.desk)["live"]}, monitor lock live '
                          f'{watching}, monitor cycle seen {cycled} (logs in {shown_path(self.desk / REPORT_DIR, self.desk)})',
                          f'read those logs and monitor.py --status, then run again: {self.rerun}')
            self.sleep(1)
        owner = child.get('owner_controls') or {}
        if owner.get('ok') is not True:
            self.fail(f'the monitor cannot read the owner controls: {owner.get("reason")}')
        supervisor = monitor.read_json(directory / monitor.SUPERVISOR, {})
        self.report['processes'] = {'watcher_pid': (inbox.watcher_state(self.desk)['watcher'] or {}).get('pid'),
                                    'supervisor_pid': supervisor.get('supervisor_pid'),
                                    'monitor_child_pid': supervisor.get('child_pid'), 'started_now': started}
        self.note(f'watcher pid {self.report["processes"]["watcher_pid"]}, monitor supervisor pid '
                  f'{supervisor.get("supervisor_pid")} (child {supervisor.get("child_pid")}); the owner ledger says '
                  + ('STOPPED' if owner.get('stopped') else 'not stopped'))

    # --- enrollment messages ------------------------------------------------------------------------

    def state_path(self) -> Path:
        return monitor.dir_state(self.desk) / STATE_FILE

    def load_state(self) -> dict:
        state = monitor.read_json(self.state_path(), {})
        return state if isinstance(state, dict) and isinstance(state.get('roles'), dict) else {'roles': {}}

    def save_state(self, state):
        write_json(self.state_path(), state, replace=True)

    def admission(self, role, rows, input_id):
        """The store's row for this request: (admission_id, status, outcome, generation) or None."""
        db = monitor.role_db(self.desk, role, self.home)
        found = monitor.store_rows(db, 'select admission_id, status, outcome, generation from session_admissions '
                                       'where target_session_id=? and request_id=?', (rows[role]['session_id'], input_id))
        return found[0] if len(found) == 1 else None

    def tries(self, entry) -> int:
        """Tries made in this run; an earlier run's tries do not count (the owner may have fixed the key)."""
        return entry.get('tries', 1) if entry and entry.get('run') == self.run_id else 0

    def reconcile(self, role, rows, entry) -> str:
        """done | pending | failed | resend | uncertain, from the store; never guesses a delivery."""
        if entry.get('session_id') != rows[role]['session_id']:
            return 'resend'  # a re-enrolled session never received the old one
        if entry.get('state') == 'prepared':
            return 'resend'  # recorded, never handed to the gateway
        if entry.get('state') == 'refused':
            return 'resend' if self.tries(entry) < SEND_TRIES else 'failed'
        row = self.admission(role, rows, entry.get('input_id'))
        if row is None:
            sent_at = entry.get('at') or 0
            if time.time() - sent_at >= UNKNOWN_GRACE and monitor.store_rows(
                    monitor.role_db(self.desk, role, self.home), 'select 1 from sessions where id=? limit 1',
                    (rows[role]['session_id'],)):
                return 'resend'  # the store keeps admissions while the session exists: it never arrived
            return 'uncertain'
        admission, status, outcome, _generation = row
        entry.update(admission_id=admission, native_status=status, native_outcome=outcome)
        if status != 'terminal':
            return 'pending'
        if outcome == 'completed':
            return 'done'
        return 'resend' if self.tries(entry) < SEND_TRIES else 'failed'

    async def idle(self, role, rows) -> tuple[bool, str]:
        gw = await self.gateway(rows[role].get('profile') or 'default')
        info, error = await gw.rpc('session.resume', session_id=rows[role]['session_id'], omit_messages=True)
        if error is not None or not isinstance(info, dict) or info.get('session_id') != rows[role]['session_id']:
            return False, f'session.resume failed: {error}'
        if info.get('prompts') or info.get('open_requests'):
            return False, 'an approval or question is open in its chat (this setup never answers it)'
        if info.get('running') is not False:
            return False, 'a turn is running'
        if info.get('pending') != []:
            return False, 'input is queued'
        busy = monitor.store_rows(monitor.role_db(self.desk, role, self.home),
                                  "select 1 from session_admissions where target_session_id=? and status in "
                                  "('queued','started','unknown') limit 1", (rows[role]['session_id'],))
        return (False, 'an admission is still open in the store') if busy else (True, 'idle')

    async def send(self, role, rows, state, entry_before) -> str:
        """Record the receipt, resume, recheck idle, mark submitting, submit. Returns the new state."""
        sid = rows[role]['session_id']
        entry = {'state': 'prepared', 'input_id': str(uuid.uuid4()), 'session_id': sid, 'at': time.time(),
                 'run': self.run_id, 'tries': self.tries(entry_before) + 1}
        if entry_before:
            entry['previous'] = {k: entry_before.get(k) for k in ('input_id', 'admission_id', 'state', 'native_outcome')}
        state['roles'][role] = entry
        self.save_state(state)  # the receipt lands before anything can cross the gateway
        ok, why = await self.idle(role, rows)
        if not ok:  # provably not sent; a busy or approval-blocked role does not use up a try
            entry.update(state='refused', reason=f'not sent: {why}', tries=entry['tries'] - 1)
            self.save_state(state)
            return 'refused'
        gw = await self.gateway(rows[role].get('profile') or 'default')
        text = enrollment_text(role, self.desk, self.desk_record()['run'].get('owner_hold') is True)
        entry.update(state='submitting', at=time.time())  # never resent unless proven absent
        self.save_state(state)
        try:
            result, error = await gw.rpc('prompt.submit', session_id=sid, text=text,
                                         input_id=entry['input_id'])
        except Exception:  # noqa: BLE001 - transport lost mid-send: the request may have crossed
            result, error = None, 'transport lost'
        aid = result.get('admission_id') if isinstance(result, dict) else None
        if isinstance(aid, str) and aid and error is None:
            entry.update(state='sent', admission_id=aid)
        elif isinstance(error, dict):  # the gateway answered with a refusal: nothing was admitted
            entry.update(state='refused', reason=f"submit refused: {error.get('message', 'error')}")
        else:
            entry['state'] = 'unknown'
        self.save_state(state)
        return entry['state']

    def desk_in_use(self) -> bool:
        record = self.desk_record()
        return record['run'].get('enabled') is True or record.get('current_task') is not None or bool(
            record.get('closed_tasks'))

    def working(self) -> bool:
        """Run is on or a task is open: no setup message may reach a role now."""
        record = self.desk_record()
        return record['run'].get('enabled') is True or record.get('current_task') is not None

    async def skip_messages(self, rows, why):
        self.note(why)
        self.report['enrollment'] = 'skipped: ' + why
        return await self.wait_idle(rows, {})

    async def messages(self, rows):
        self.step('Send one enrollment message to each role through the Hermes gateway, then wait')
        state = self.load_state()
        if self.working():
            return await self.skip_messages(rows, 'Run is on or the desk has a task: no enrollment message is sent '
                                                  'to a working desk')
        if not state['roles'] and not self.fresh and self.desk_in_use():
            return await self.skip_messages(rows, 'this desk has already run work and has no setup enrollment record: '
                                                  'no enrollment message is sent to a working desk')
        deadline = time.monotonic() + self.args.timeout
        verdict = {}
        last_shown, shown_at = None, 0.0
        while True:
            for role in ROLES:
                entry = state['roles'].get(role)
                verdict[role] = self.reconcile(role, rows, entry) if entry else 'resend'
                if verdict[role] == 'resend' and (not entry or entry.get('state') != 'refused'
                                                  or time.time() >= entry.get('at', 0) + 10):
                    if self.working():  # the owner signed start while setup was waiting
                        self.save_state(state)
                        return await self.skip_messages(rows, 'Run went on during setup: no further enrollment '
                                                              'message is sent to a working desk')
                    sent = await self.send(role, rows, state, entry)
                    verdict[role] = 'pending' if sent == 'sent' else 'uncertain' if sent == 'unknown' else 'waiting'
            self.save_state(state)
            failed = [r for r in ROLES if verdict[r] == 'failed']
            if failed:
                role = failed[0]
                entry = state['roles'][role]
                profile = rows[role].get('profile')
                self.fail(f'the {role} enrollment message was tried {entry.get("tries")} times and its turn ended '
                          f'{entry.get("native_outcome") or entry.get("reason")} (often a missing model key)',
                          f'check the key: hermes {"-p " + profile + " " if profile != "default" else ""}model   '
                          f'then run again: {self.rerun}')
            uncertain = [r for r in ROLES if verdict[r] == 'uncertain']
            if uncertain and time.monotonic() > deadline:
                self.fail(f'delivery of the enrollment message to {", ".join(uncertain)} is uncertain; it is never '
                          'resent while it could still arrive',
                          f'check the role chat in Hermes, then run again after 10 minutes: {self.rerun}')
            line = ', '.join(f'{r} {self.label(verdict[r], state["roles"].get(r))}' for r in ROLES)
            if all(verdict[r] == 'done' for r in ROLES):
                self.note('messages: ' + line)
                break
            if line != last_shown or time.monotonic() - shown_at >= PROGRESS_SECONDS:
                self.note('waiting: ' + line)
                last_shown, shown_at = line, time.monotonic()
            if time.monotonic() > deadline:
                self.fail(f'after {self.args.timeout:g} s not every enrollment message was consumed and completed: {line}',
                          f'nothing is resent; check the role chats in Hermes, then run again: {self.rerun}')
            await asyncio.sleep(2)
        self.report['enrollment'] = {r: {k: state['roles'][r].get(k) for k in
                                         ('input_id', 'admission_id', 'native_status', 'native_outcome', 'tries')}
                                     for r in ROLES}
        replies = {r: self.last_reply(r, rows) for r in ROLES}
        self.report['replies'] = {r: ' '.join(text.split()) if text else None for r, text in replies.items()}
        problems = {}
        for role, reply in replies.items():
            problem = access_problem(reply)
            if problem or not confirms_enrollment_access(role, reply):
                problems[role] = problem or ('the current enrollment reply did not match the access confirmation format'
                                             if reply else 'missing a current enrollment reply confirming access')
        for role in ROLES:
            self.note(f'{role} replied: {(self.report["replies"][role] or "(no reply text stored)")[:300]}')
        self.report['access_problems'] = problems
        return await self.wait_idle(rows, problems)

    @staticmethod
    def label(verdict, entry) -> str:
        if verdict == 'done':
            return 'consumed and completed'
        if verdict == 'pending':
            return f'sent ({(entry or {}).get("native_status") or "accepted"})'
        if verdict == 'waiting':
            return f'not sent yet ({(entry or {}).get("reason", "waiting")})'
        return verdict

    def last_reply(self, role, rows) -> str | None:
        """Read only the final response committed for this exact completed enrollment admission."""
        entry = self.load_state()['roles'].get(role) or {}
        sid = rows[role]['session_id']
        request, admission = entry.get('input_id'), entry.get('admission_id')
        if entry.get('session_id') != sid or not all(isinstance(v, str) and 0 < len(v) <= 160
                                                     for v in (request, admission)):
            return None
        try:
            found = monitor.store_rows(
                monitor.role_db(self.desk, role, self.home),
                "select json_extract(r.value, '$.result.final_response') from session_admissions a "
                "join state_meta r on r.key='gateway.admission.result.v1.' || a.admission_id "
                "where a.target_session_id=? and a.request_id=? and a.admission_id=? "
                "and a.status='terminal' and a.outcome='completed'",
                (sid, request, admission))
        except RuntimeError:
            return None
        text = found[0][0] if len(found) == 1 else None
        return text if isinstance(text, str) and 0 < len(text) <= 4096 else None

    async def wait_idle(self, rows, problems):
        deadline = time.monotonic() + self.args.timeout
        last = None
        while True:
            status = {role: await self.idle(role, rows) for role in ROLES}
            if all(ok for ok, _ in status.values()):
                self.report['idle'] = {r: why for r, (_, why) in status.items()}
                return problems
            line = ', '.join(f'{r}: {why}' for r, (ok, why) in status.items() if not ok)
            if line != last:
                self.note('waiting for idle roles: ' + line)
                last = line
            if time.monotonic() > deadline:
                self.fail(f'after {self.args.timeout:g} s not every role is idle with approvals clear: {line}',
                          f'answer or close what is open in Hermes Desktop yourself, then run again: {self.rerun}')
            await asyncio.sleep(2)

    def finish(self, problems):
        self.step('Ready check and next steps')
        record = self.desk_record()
        directory = monitor.dir_state(self.desk)
        supervising, watching = monitor.process_owners(directory)
        child = monitor.read_json(directory / monitor.CHILD, {})
        if not (supervising and watching and inbox.watcher_state(self.desk)['live'] and fresh_monitor_record(child)):
            self.fail('the watcher or monitor stopped or has no fresh guarded heartbeat', f'read monitor.py --status and the logs in '
                      f'{shown_path(self.desk / REPORT_DIR, self.desk)}, then run again: {self.rerun}')
        d = desk_arg(self.desk)
        self.report.update(finished_at=time.time(), run_final=record['run'], ready=not problems,
                           ready_with_warnings=bool(problems))
        (self.desk / REPORT_DIR).mkdir(exist_ok=True)
        write_json(self.desk / REPORT_DIR / 'start-report.json', self.report, replace=True)
        held = record['run'].get('owner_hold') is True
        owner_stop = held and record['run'].get('reason') != SETUP_HOLD
        problem_line = ('Access problems reported by the roles: none.' if not problems else
                        'WARNING: access problems reported (fix them before you sign start, then run again: '
                        f'{self.rerun}): ' + '; '.join(f'{r}: {t[:200]}' for r, t in problems.items()))
        skipped = isinstance(self.report.get('enrollment'), str)
        messages_line = ('no enrollment message sent (working desk)' if skipped
                         else 'every enrollment message consumed and completed')
        headline = ('READY: four roles enrolled' if not problems else
                    'READY WITH WARNINGS (not ready: a role reports an access problem): four roles enrolled')
        if owner_stop:
            run_line = ('Owner STOP is in force and was left as found (' + describe_run(record) + '). Only the '
                        'owner\'s start releases it.')
        elif held:
            run_line = 'Run is OFF: the desk is held until you sign start (step 1 below).'
        else:
            run_line = 'Run was left as found: ' + describe_run(record) + '.'
        label, command = run_on_step(self.desk, self.home, record['run'])
        home = sign_home(self.home)
        self.out(f"""
{headline}, read back and idle; {messages_line}; approvals clear.
One inbox watcher and one monitor supervisor are running. {run_line}
Find Intake in Hermes: select profile {intake_profile(self.desk)}, then chat "{self.bindings()['intake'].get('title', 'ETHOS Work Intake (v15)')}".
Exact Intake session: {self.bindings()['intake']['session_id']}
{problem_line}
Next (copy these lines):
  1. {label}:
       {command or '(nothing to run)'}
  2. Send the sample shipment email:
       {py()} {script('setup/sample.py')} --desk "{d}"
  3. Watch it finish:
       {py()} {script('setup/sample.py')} --desk "{d}" --check
Evidence: {d}/{REPORT_DIR}/start-report.json (this setup), {d}/{REPORT_DIR}/*.log (watcher and monitor output),
          {py()} {script('runtime/ethos/monitor.py')} --root "{d}" --status
STOP: {py()} {script("runtime/ethos/owner_controls.py")} --root "{d}"{home} sign-control --action stop
      (or type stop in the Worker chat). Running Setup.cmd --start again is safe and keeps STOP as it is.""")

    async def run_async(self):
        try:
            rows = self.bindings()
            found = await self.readback(rows)
            self.step('Permissions: the Intake guard, the role guard and the approvals mode')
            self.permissions(rows)
            self.processes()
            problems = await self.messages(rows)
            return found, problems
        finally:
            await self.close_gateways()

    def recover_existing(self):
        """Verify saved setup and reattach processes without changing role enrollment or Run."""
        self.step('Read back the existing role bindings and permissions')
        try:
            rows, self.args.permissions = recovery_setup(self.desk)
            ledger_dir = owner_controls.default_ledger_dir(self.desk)
            if owner_controls.read_ledger(self.desk, ledger_dir) is None:
                self.fail('the existing owner ledger is missing')
            owner_controls.load_key(owner_controls.default_key_path(self.desk, ledger_dir), self.desk, self.home)
        except (OSError, ValueError) as exc:
            self.fail(f'the saved enrollment or its owner controls could not be verified: {exc}')

        async def verify():
            try:
                await self.readback(rows)
                self.permissions(rows)
            finally:
                await self.close_gateways()

        asyncio.run(verify())
        self.desk_record()
        self.processes(recovery=True)

    def run_all(self):
        self.owner_ledger()
        self.enroll()
        self.owner_key()
        self.hold()
        _found, problems = asyncio.run(self.run_async())
        self.finish(problems)


def sign_home(home: Path) -> str:
    return '' if same_path(home, Path.home() / 'AppData/Local/hermes') else f' --hermes-home "{command_path(home)}"'


def sign_command(desk: Path, home: Path, action: str) -> str:
    """The owner's signed start or stop, as a pasteable command."""
    return (f'{py()} {script("runtime/ethos/owner_controls.py")} --root "{desk_arg(desk)}"{sign_home(home)} '
            f'sign-control --action {action}')


def run_on_step(desk: Path, home: Path, run: dict) -> tuple[str, str | None]:
    """(what to do, pasteable command) that turns Run on from the desk's current state.

    A signed start releases only a hold (an owner STOP or setup's own hold); the monitor refuses it with
    "no owner hold in force" on a desk that is merely off, as a fresh desk is when setup placed no hold. That
    desk is turned on with objectives.py run, as the hand route does. A run an owner timer ended (or any run
    that still records a timer) needs a new signed start: objectives.py run refuses it. An unknown hold state
    names no start command, only the status check."""
    if run.get('enabled') is True and run.get('owner_hold') is not True:
        return 'Run is already ON: skip this step', None
    if run.get('owner_hold') is True:
        return ("Sign start (the owner's signed start releases the hold; the monitor applies it within a few "
                'seconds)', sign_command(desk, home, 'start'))
    if run.get('owner_hold') is not False:
        return ('The Run state is unknown (no owner hold is recorded either way), so no start command is named; '
                'check it first', f'{py()} {script("runtime/ethos/monitor.py")} --root "{desk_arg(desk)}" --status')
    if objectives.timer_expired_by_timer(run) or isinstance(run.get('timer'), dict):
        return ("Sign start (the owner's run timer ended this run, so only a new signed start turns it on; the "
                'monitor applies it within a few seconds)', sign_command(desk, home, 'start'))
    return ('Turn Run on (the desk is off but not held, so a signed start would be refused)',
            f'{py()} {script("runtime/ethos/objectives.py")} --root "{desk_arg(desk)}" run '
            '--owner-input "owner start" --reason "Process the sandbox sample."')


def describe_run(record) -> str:
    run = record.get('run') or {}
    state = ('owner hold' if run.get('owner_hold') is True else 'Run ON' if run.get('enabled') is True
             else 'Run off (a role idle pause)' if objectives.idle_pause(run) else 'Run off')
    return f'{state}, set by {run.get("set_by")!r}, reason {run.get("reason")!r}'


def read_mail(desk: Path) -> dict:
    try:
        data = json.loads((desk / 'mail.json').read_text(encoding='utf-8-sig'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def main(desk: Path, args, rerun: str, out=None) -> int:
    start = Start(desk, args, rerun, out)
    try:
        start.run_all()
        return 0
    except StartError as err:
        print(f'\nSTART FAILED at step "{err.step}": {err.problem}\nNext: {err.action}', file=sys.stderr, flush=True)
        return 1
    except Exception as exc:  # gateway, websocket, sqlite and file errors: a step and a next command, no traceback
        known = (OSError, subprocess.SubprocessError, ValueError, KeyError, RuntimeError, TimeoutError)
        try:
            from websockets.exceptions import WebSocketException
            known += (WebSocketException,)
        except ImportError:
            pass
        if not isinstance(exc, known):
            raise
        print(f'\nSTART FAILED at step "{start.current}": {type(exc).__name__}: {exc}\n'
              f'Next: check `hermes gateway status` and the message above, then run again: {rerun}',
              file=sys.stderr, flush=True)
        return 1
