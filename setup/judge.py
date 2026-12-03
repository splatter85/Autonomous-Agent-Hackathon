"""Judge setup for Windows, Hermes route. `Start Agent Desk (Hermes).cmd` at the repository root runs it.

  python -B setup/judge.py [--desk PATH] [--provider P --model M --reasoning R] [--port N]
                           [--allow-other-hermes] [--no-prompt] [--no-window]

One console page, in order. Live qualification requires supported, signed-in native Hermes routes.
Setup neither reads nor provisions credentials. The model-free Viewer can inspect saved results only.
  1. Hermes: the judge is told to start Hermes and choose and sign in to the model provider in Hermes
     (`hermes model`, then `hermes gateway ensure`); a first setup waits for Enter.
  2. Prerequisites, all checked before anything is created, each with its own next step: 64-bit Python
     3.12+, the pinned packages (installed when missing), Docker answering, the pinned Mailpit image (pulled
     during setup when missing), Hermes on PATH at the tested version, the provider Hermes names
     (`hermes config get model.provider`, a name, never a key), and a gateway that answers
     (`hermes gateway ensure`, then a websocket attach).
  3. Deterministic setup with the existing pieces: Setup's desk preparation (setup/bootstrap.py), Mailpit on
     loopback only in its own Compose project, the Launch Desk and Stop Desk shortcuts, then setup/start.py's
     steps (enrollment, owner key, setup hold, readback over the gateway, one watcher and one monitor, one
     enrollment message per role). Before the messages it asks once for the Intake profile's key, which the
     enrollment has just created and only the judge can enter.
  4. The Viewer (setup/launch.py), then a readiness check of what really runs now.
  5. READY only when every check passes, with the next commands and one bounded agent prompt. Otherwise
     NOT READY with the single next step; nothing further is started.

Running it again is safe: what exists is reused (setup/start.py), no enrollment message is sent twice, and no
second session, watcher, monitor or Viewer is made. A second copy while one runs only says so.
The desk defaults to ~/AgentDesk/judge-desk, outside the repository. Step times go to DESK/.launch/launch.log
and DESK/.launch/judge-timing.json.
"""
from __future__ import annotations

import argparse
import role_plan
import asyncio
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
sys.path.insert(0, str(REPO / 'runtime' / 'ethos'))
sys.path.insert(0, str(REPO / 'setup'))
import bootstrap  # noqa: E402  (standard library only: safe before the packages are checked)
import launch  # noqa: E402
import guided_mailpit  # noqa: E402
from shown_path import command_path, shown_path  # noqa: E402

CMD_NAME = 'Start Agent Desk (Hermes).cmd'
DEFAULT_DESK = Path.home() / 'AgentDesk' / 'judge-desk'
COMPOSE_PROJECT = 'agentware-judge'  # its own Mailpit: never the default project another desk may own
LOOPBACK = ('127.0.0.1', 'localhost', '::1')
TIMING_FILE = 'judge-timing.json'
GATEWAY_WAIT = 20
BUSY = 3  # exit code: another setup or launcher holds this desk's launch lock


class NotReady(Exception):
    def __init__(self, step, problem, action):
        super().__init__(problem)
        self.step, self.problem, self.action = step, problem, action


def run_cmd(argv, timeout=60):
    return subprocess.run(argv, capture_output=True, encoding='utf-8', errors='replace', timeout=timeout,
                          stdin=subprocess.DEVNULL, cwd=REPO)


# --- the page ------------------------------------------------------------------------------------------

class Page:
    """Console lines for the judge, each also in DESK/.launch/launch.log once the desk exists."""

    def __init__(self, prompt=True, stream=None, answer=input):
        self.prompt = prompt
        self.stream = stream
        self.answer = answer
        self.log = None
        self.waits = []  # (what, seconds): time the judge spent in Hermes, kept out of the machine times

    def __call__(self, text=''):
        print(text, file=self.stream or sys.stdout, flush=True)
        if self.log is not None:
            self.log.raw(text)

    def ask(self, text, what='judge') -> bool:
        """Show `text` and wait for Enter. False when nobody can answer (no console); True at once with
        --no-prompt, which is for scripted runs: the checks after it still decide."""
        self(text)
        if not self.prompt:
            self('      (--no-prompt: not waiting)')
            return True
        began = time.monotonic()
        try:
            self.answer('      Press Enter when that is done (or close this window to stop) ... ')
            return True
        except (EOFError, KeyboardInterrupt):
            return False
        finally:
            self.waits.append((what, round(time.monotonic() - began, 1)))


class Clock:
    """Step times. Machine steps are kept apart from the time the judge spends doing things in Hermes."""

    def __init__(self, page: Page):
        self.page, self.rows, self.began = page, [], time.monotonic()

    def log(self, text):
        if self.page.log is not None:
            self.page.log(text)

    @contextlib.contextmanager
    def step(self, name, group):
        rows = []
        try:
            with launch.timed(self.log, f'{group}/{name}', rows):
                yield
        finally:
            self.rows.extend(dict(row, group=group, step=name) for row in rows)

    def totals(self) -> dict:
        found = {'prerequisites': 0.0, 'setup': 0.0}
        for row in self.rows:
            found[row['group']] = round(found.get(row['group'], 0) + row['seconds'], 1)
        inside = sum(s for what, s in self.page.waits if what == 'intake key')  # asked during the start steps
        found['setup'] = round(max(found['setup'] - inside, 0), 1)
        found['judge'] = round(sum(s for _, s in self.page.waits), 1)
        found['wall'] = round(time.monotonic() - self.began, 1)
        return found

    def save(self, desk: Path, outcome: str):
        path = desk / launch.LAUNCH_DIR / TIMING_FILE
        if not desk.is_dir():
            return
        try:
            runs = json.loads(path.read_text(encoding='utf-8')).get('runs', [])
        except (OSError, ValueError, AttributeError):
            runs = []
        runs.append({'at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'outcome': outcome, 'totals': self.totals(),
                     'steps': self.rows, 'judge_waits': [{'what': w, 'seconds': s} for w, s in self.page.waits]})
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'schema': 'agentdesk.judge-timing.v1', 'runs': runs[-20:]}, indent=2) + '\n',
                        encoding='utf-8')


# --- prerequisites -------------------------------------------------------------------------------------

def mailpit_image() -> str:
    """The Mailpit image compose.yaml pins, as NAME@DIGEST when it names a digest."""
    found = re.search(r'^\s*image:\s*(\S+)', bootstrap.COMPOSE.read_text(encoding='utf-8'), re.MULTILINE)
    image = found.group(1) if found else 'axllent/mailpit'
    name, _, digest = image.partition('@')
    return f'{name.rsplit(":", 1)[0]}@{digest}' if digest else image


def hermes_steps(provider: str, model: str) -> str:
    return f"""
STEP 1 of 4  Open your existing signed-in Hermes
  This window does not ask for, read or store credentials. If the selected provider is unavailable, use
  your existing login in Hermes itself. The console command `hermes gateway ensure` starts its gateway.
  This desk requests {provider} / {model}. For a different supported native route run:
      "{CMD_NAME}" --provider NAME --model MODEL
  No signed-in native route? README.md describes a model-free Viewer preview of saved work.
  The preview does not run agents or complete new jobs."""


class Prerequisites:
    """Every check runs, so the judge sees all gaps at once. `run` and `gateway_probe` are replaceable."""

    def __init__(self, args, run=run_cmd, which=shutil.which, gateway_probe=None):
        self.args, self.run, self.which = args, run, which
        self.gateway_probe = gateway_probe or probe_gateway
        self.rows = []  # (name, ok, detail, next step)
        self.image_missing = False

    def add(self, name, ok, detail, action=''):
        self.rows.append((name, ok, detail, action))
        return ok

    def python(self):
        ok = sys.version_info >= bootstrap.MIN_PYTHON and sys.maxsize > 2 ** 32
        return self.add('Python', ok, bootstrap.interpreter(),
                        'install 64-bit Python 3.12 or newer from python.org (tick "Add python.exe to PATH")')

    def packages(self, install=True):
        try:
            detail = bootstrap.check_packages(install=install)
            return self.add('Python packages', True, detail)
        except bootstrap.SetupError as err:
            return self.add('Python packages', False, err.problem, err.action)

    def docker(self):
        if not self.which('docker'):
            return self.add('Docker', False, 'docker is not on PATH',
                            'install Docker Desktop, start it and wait until it says it is running')
        action = 'open Docker Desktop as your normal Windows user, wait for it to be ready'
        try:
            reply = self.run(['docker', 'info', '--format', '{{.ServerVersion}}'], timeout=30)
            ok = reply.returncode == 0
            lines = [line.strip() for line in (reply.stderr or '').splitlines() if line.strip()]
            detail = lines[-1][:300] if lines else f'Docker CLI exit code {reply.returncode}'
            if 'permission denied' in detail.lower() or 'access is denied' in detail.lower():
                action = 'open Docker Desktop and Agent Desk from the same Windows account'
        except subprocess.TimeoutExpired:
            ok, detail = False, 'Docker did not respond within 30 seconds'
        except (OSError, subprocess.SubprocessError) as exc:
            ok, detail = False, str(exc)[:300]
        if not self.add('Docker', ok, 'running' if ok else detail, action):
            return False
        image = mailpit_image()
        try:
            present = self.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', image], timeout=30).returncode == 0
        except (OSError, subprocess.SubprocessError):
            present = False
        self.image_missing = not present
        return self.add('Mailpit image', True, 'present' if present else 'not present yet: setup pulls it '
                        '(internet access needed)')

    def hermes(self):
        exe = self.which('hermes')
        if not exe:
            return self.add('Hermes', False, 'the hermes command is not on PATH',
                            f'install Hermes Agent v{bootstrap.TESTED_HERMES} by its own instructions, then open a '
                            'new Command Prompt so PATH is refreshed')
        try:
            out = self.run([exe, '--version'], timeout=60).stdout or ''
        except (OSError, subprocess.SubprocessError) as exc:
            return self.add('Hermes', False, f'hermes --version failed: {exc}', 'repair the Hermes installation')
        found = re.search(r'v(\d+\.\d+\.\d+)', out)  # as bootstrap.check_hermes reads it
        version = found.group(1) if found else 'unknown'
        if version == bootstrap.TESTED_HERMES:
            return self.add('Hermes', True, f'v{version} (the tested version)')
        if found:
            candidate = tuple(map(int, version.split('.')))
            tested = tuple(map(int, bootstrap.TESTED_HERMES.split('.')))
            if candidate > tested:
                return self.add('Hermes', True, f'v{version}: newer Hermes release; continuing to live checks '
                                f'(release tested on v{bootstrap.TESTED_HERMES})')
        if self.args.allow_other_hermes:
            return self.add('Hermes', True, f'v{version}: UNVERIFIED (tested v{bootstrap.TESTED_HERMES}; allowed by '
                            '--allow-other-hermes)')
        return self.add('Hermes', False, f'v{version}, but this desk is tested only on v{bootstrap.TESTED_HERMES}',
                        f'install Hermes Agent v{bootstrap.TESTED_HERMES}, or run "{CMD_NAME}" --allow-other-hermes '
                        'to try this version anyway (UNVERIFIED)')

    def provider(self):
        """Hermes's own readback of the provider it is set to: a name. The key is never read."""
        exe = self.which('hermes') or 'hermes'
        try:
            done = self.run([exe, '-p', 'default', 'config', 'get', 'model.provider', '--json'], timeout=120)
            named = json.loads(done.stdout) if done.returncode == 0 else None
        except (OSError, subprocess.SubprocessError, ValueError):
            named = None
        plan = getattr(self.args, 'role_settings', None)
        if plan:
            providers = ', '.join(sorted({spec['provider'] for spec in plan.values()}))
            return self.add('Hermes provider', bool(named),
                            f'Hermes default is {named!r}; planned native providers: {providers}. '
                            'Enrollment turns must prove these routes work.',
                            'sign in through Hermes itself, then rerun setup')
        wanted = self.args.provider
        return self.add('Hermes provider', named == wanted,
                        f'Hermes is set to {named!r}' if named else 'Hermes names no model provider yet',
                        f'choose {wanted} in your signed-in Hermes or run "{CMD_NAME}" --provider NAME --model MODEL '
                        'for the route already available in Hermes; otherwise use the README.md inspection preview')

    def gateway(self):
        exe = self.which('hermes') or 'hermes'
        action = ('run `hermes gateway ensure` (or open Hermes Desktop), wait until it reports the gateway running, '
                  'then run this again')
        try:
            done = self.run([exe, '-p', 'default', 'gateway', 'ensure', '--json'], timeout=240)
        except (OSError, subprocess.SubprocessError) as exc:
            return self.add('Hermes gateway', False, f'hermes gateway ensure could not run: {exc}', action)
        if done.returncode:
            return self.add('Hermes gateway', False, '`hermes gateway ensure` did not finish', action)
        problem = self.gateway_probe('default')
        return self.add('Hermes gateway', problem is None,
                        'answers (websocket attach)' if problem is None else f'does not answer: {problem}', action)

    def run_all(self) -> bool:
        python = self.python()
        packages = python and self.packages()  # installs the pinned packages; the gateway probe needs them
        mailpit = (self.docker() if getattr(self.args, 'legacy_mailpit', True)
                   else self.add('Mailpit', True, 'portable Windows executable; setup verifies it'))
        if not self.hermes():
            return False
        provider = self.provider()
        if provider and packages:
            gateway = self.gateway()
        else:
            gateway = self.add('Hermes gateway', False, 'not checked yet: '
                               + ('choose the provider first' if not provider else 'the packages are missing'))
        return python and packages and mailpit and provider and gateway

    def lines(self) -> list[str]:
        return [f'  {"ok  " if ok else "MISS"}  {name:<16} {detail}' for name, ok, detail, _ in self.rows]

    def first_gap(self):
        return next(((name, detail, action) for name, ok, detail, action in self.rows if not ok and action), None)


def probe_gateway(profile=None, wait=GATEWAY_WAIT) -> str | None:
    """None when the profile's gateway accepts a websocket attach, else why not."""
    import monitor

    async def attach():
        gw = await asyncio.wait_for(monitor.Gateway.open(profile), wait)
        await gw.close()
    try:
        asyncio.run(attach())
        return None
    except Exception as exc:  # noqa: BLE001 - any failure here is "does not answer", said plainly
        return f'{type(exc).__name__}: {exc}'[:200]


# --- the start steps, with the Intake key asked once -------------------------------------------------

def judge_start_class(page: Page):
    import start

    class JudgeStart(start.Start):
        """setup/start.py's steps. Two differences: before the enrollment messages the judge is asked once for
        the Intake profile's key (the profile did not exist before enrollment), and start.py's own READY page is
        kept in the log, not shown: this flow says READY only after the Viewer and the final checks."""

        async def messages(self, rows):
            await self.intake_key(rows)
            return await super().messages(rows)

        async def intake_key(self, rows):
            if rows['intake']['profile']=='default':
                from intake_identity import shared_key
                if not shared_key(self.desk):
                    self.fail('No valid shared Intake receipt; no credentials or profile settings were changed.')
                self.note('Using your existing signed-in Hermes account. No second Intake sign-in.')
                return
            entry = self.load_state()['roles'].get('intake') or {}
            if (self.working() or entry.get('native_outcome') == 'completed'
                    or self.progress().get('intake_key_confirmed')):
                return
            await self.close_gateways()  # nothing held open while the judge works in Hermes
            profile, provider = rows['intake']['profile'], rows['intake']['provider']
            named = self.hermes_json(profile, 'model.provider')
            if named == provider:
                self.note('Intake already names the chosen provider; its native enrollment turn will verify access.')
                return
            answered = page.ask(f"""
      Verify the isolated Intake profile in Hermes itself
      The other roles use your existing login. Intake is kept separate to enforce its file-only guard.
      In another Command Prompt, select {provider} in the Intake profile:
          hermes -p {profile} model
      Use your existing Hermes sign-in if available. Do not paste credentials here.
      Without a signed-in supported route, use the model-free Viewer preview in README.md instead.""", 'intake key')
            if not answered:
                self.fail('the Intake profile route was not confirmed (no answer in this window)',
                          f'run `hermes -p {profile} model`, choose {provider}, then {self.rerun}')
            named = self.hermes_json(profile, 'model.provider')
            if named != provider:
                self.fail(f'Hermes names provider {named!r} for the Intake profile, not {provider!r}',
                          f'choose {provider} and sign in through Hermes itself, then {self.rerun}')
            self.save_progress(intake_key_confirmed=time.time())
            self.note(f'Intake profile provider read back from Hermes: {named} (the key itself is not read)')

        def finish(self, problems):
            shown = self.out
            self.out = lambda text: None  # start.py's READY page: its record is DESK/.start/start-report.json
            try:
                super().finish(problems)
            finally:
                self.out = shown
            self.problems = problems
            self.note('start steps done; the final readiness check follows')

    return JudgeStart


# --- readiness -----------------------------------------------------------------------------------------

def loopback_only(mail: dict) -> bool:
    """mail.json names Mailpit's SMTP and HTTP on a loopback address only."""
    url = str(mail.get('mailpit_http') or '')
    host = (urllib.parse.urlsplit(url).hostname or '').strip('[]')
    return bool(url) and str(mail.get('smtp_host', '')).strip('[]') in LOOPBACK and host in LOOPBACK


def mail_problems(desk: Path, get=None) -> list[str]:
    """Mailpit is named in mail.json, on loopback only, and its API answers."""
    import start
    mail = start.read_mail(desk)
    url = str(mail.get('mailpit_http') or '')
    if not loopback_only(mail):
        return ['mail.json does not name a loopback-only Mailpit (SMTP and HTTP on 127.0.0.1 or ::1)']
    try:
        with (get or launch._get)(url.rstrip('/') + '/api/v1/info', timeout=3) as reply:
            return [] if reply.status == 200 else [f'Mailpit at {url} answered {reply.status}']
    except (OSError, ValueError):
        return [f'Mailpit does not answer at {url}']


def check_ready(desk: Path, port: int, runner, mail_check=mail_problems) -> tuple[str | None, list[str]]:
    """What really runs now, plus what this run's start steps proved. Read only."""
    import start
    run_line, problems = launch.readiness(desk, port)
    report = getattr(runner, 'report', {}) or {}
    if set(report.get('readback') or {}) != set(start.ROLES):
        problems.append('the four role sessions were not read back over the gateway in this run')
    import monitor
    child = monitor.read_json(desk / monitor.STATE_DIR / monitor.CHILD, {})
    if not start.fresh_monitor_record(child):
        problems.append('the monitor heartbeat is missing or stale')
    enrollment = report.get('enrollment')
    if isinstance(enrollment, dict):
        open_roles = [r for r in start.ROLES if (enrollment.get(r) or {}).get('native_outcome') != 'completed']
        if open_roles:
            problems.append('no completed enrollment turn for ' + ', '.join(open_roles))
    elif not (isinstance(enrollment, str) and enrollment.startswith('skipped')):
        problems.append('the enrollment messages were not confirmed')
    for role, text in (getattr(runner, 'problems', None) or {}).items():
        problems.append(f'{role} reports an access problem: {text[:160]}')
    problems += mail_check(desk)
    return run_line, problems


def next_action(problems: list[str], desk: Path, rerun: str) -> str:
    first = problems[0] if problems else ''
    logs = '.start'
    if 'Viewer' in first:
        return f'read {logs}/viewer.log in the desk folder, then {rerun}'
    if 'Mailpit' in first or 'mail.json' in first:
        if guided_mailpit.uses_compose(desk):
            return f'check that Docker Desktop is running, then {rerun}'
        return f'read {logs}/mailpit.log in the desk folder, then {rerun}'
    if 'access problem' in first:
        return f'fix what the role names (its chat in Hermes shows it), then {rerun}'
    if 'enrollment' in first or 'read back' in first:
        return f'check the four ETHOS chats in Hermes (an open approval or a failed turn), then {rerun}'
    return f'read {logs}/monitor.log and {logs}/watcher.log in the desk folder, then {rerun}'


# --- the closing page ----------------------------------------------------------------------------------

def agent_prompt(desk: Path) -> str:
    """The one bounded prompt for a fresh Hermes chat: a read-only check of the sample's result."""
    import start
    # Absolute paths: a new chat's working folder is unknown.
    d, py = desk.resolve().as_posix(), f'"{Path(start.console_python()).as_posix()}" -B'
    sample, status = (f'"{(REPO / rel).as_posix()}"' for rel in ('setup/sample.py', 'runtime/ethos/monitor.py'))
    return (f'Read-only check of the Agent Desk sample run in "{d}". Do not edit, create, send, sign, start, stop '
            'or approve anything, and do not open any key, .env, auth or .ethos-owner file. Run exactly these two '
            f'commands and nothing else: {py} {sample} --desk "{d}" --check   and   {py} {status} --root "{d}" '
            '--status. Then answer in at most six lines: whether the receiving report for PO-OP3-761 exists, '
            'whether exactly one reply went out in the same email thread, the Run state, and any check that failed '
            '(quote its line). Stop after that answer.')


def ready_page(desk: Path, args, run_line, hermes_rows, clock: Clock, *, reused=False) -> str:
    import objectives
    import owner_controls
    import start
    home = Path(owner_controls.default_hermes_home()).absolute()
    record = objectives.load(desk)
    label, command = start.run_on_step(desk, home, record['run'])
    if record['run'].get('owner_hold') is True and record['run'].get('reason') == start.SETUP_HOLD:
        run_line = 'OFF: held by setup until you sign start (step 1 below)'
    d = command_path(desk)
    mail = start.read_mail(desk).get('mailpit_http')
    totals = clock.totals()
    sessions = ('four existing routes read back and idle; no fresh enrollment claimed' if reused else
                'four ETHOS role sessions read back; all enrollment turns confirmed')
    return f"""
READY: Agent Desk is set up, and every check below was observed just now.
{chr(10).join(hermes_rows)}
  ok    Sessions         {sessions}
  ok    Processes        one inbox watcher and one monitor running
  ok    Mailpit          loopback only: {mail}
  ok    Viewer           {launch.viewer_url(args.port)}
  Run: {run_line}

STEP 4 of 4  Run the sample (copy each line into a Command Prompt opened in this folder)
  1. {label}:
       {command or '(nothing to run)'}
  2. Send the sample shipment email:
       {start.py()} {start.script('setup/sample.py')} --desk "{d}"
  3. Watch the Viewer window. When the Work list shows the order closed, check the result:
       {start.py()} {start.script('setup/sample.py')} --desk "{d}" --check

Agent prompt (one, bounded, read only; after step 3, optional):
  Where: a NEW chat in Hermes (Hermes Desktop, or `hermes chat` in a Command Prompt). Not one of the four
  "ETHOS ... (v15)" chats: those belong to the desk.
  Paste exactly this:
----
{agent_prompt(desk)}
----

Stop: the "Stop Desk" shortcut in the desk folder ({shown_path(desk)}), or:
       {start.sign_command(desk, home, 'stop')}
Again: {rerun_command(args)}
(or "Launch Desk" in this desk folder) preserves this mailbox, port and Viewer and sends nothing twice.
Times: checks {totals.get('prerequisites', 0):.0f} s, setup {totals.get('setup', 0):.0f} s, your steps in Hermes \
{totals.get('judge', 0):.0f} s, total {totals['wall']:.0f} s ({launch.LAUNCH_DIR}/{TIMING_FILE} in the desk folder)."""


# --- the flow ------------------------------------------------------------------------------------------

def rerun_command(args) -> str:
    # Preserve isolated mailbox, port and export on every printed retry path.
    command = [CMD_NAME]
    if args.desk_given:
        command += ['--desk', command_path(args.desk)]
    for flag, value in (('--compose-project', getattr(args, 'compose_project', COMPOSE_PROJECT)
                         if getattr(args, 'legacy_mailpit', True) else None),
                        ('--port', args.port), ('--viewer', getattr(args, 'viewer', None)),
                        ('--viewer-current', getattr(args, 'viewer_current', None)),
                        ('--provider', args.provider), ('--model', args.model),
                        ('--reasoning', args.reasoning), ('--role-plan', getattr(args, 'role_plan', None))):
        if value is not None:
            command += [flag, str(value)]
    if args.allow_other_hermes:
        command += ['--allow-other-hermes']
    return subprocess.list2cmdline(command)


def rerun_text(args) -> str:
    return 'run ' + rerun_command(args) + ' again'



def setup_args(args):
    """Setup's own argument shape for bootstrap.make_shortcuts and start_args."""
    legacy = getattr(args, 'legacy_mailpit', True)
    return argparse.Namespace(compose_project=getattr(args, 'compose_project', COMPOSE_PROJECT) if legacy else bootstrap.PROJECT,
                              explicit_project=legacy, desktop_shortcut=False,
                              permissions='full', no_mailpit=False, provider=args.provider, model=args.model,
                              reasoning=args.reasoning, role_plan=getattr(args, 'role_plan', None),
                              timeout=args.timeout, port=args.port,
                              viewer=getattr(args, 'viewer', None), viewer_current=getattr(args, 'viewer_current', None))


def prepare(desk: Path, args, page: Page, clock: Clock, pull_image: bool, run=run_cmd):
    """Prepare the desk folders and the dedicated loopback mailbox."""
    import start
    try:
        launch.refuse_live_desk(desk)  # also by the live desk's Mailpit ports in an existing mail.json
    except launch.LaunchError as err:
        raise NotReady(err.step, err.problem, err.action) from None
    with clock.step('Desk folders', 'setup'):
        made = bootstrap.prepare_desk(desk, dry_run=False)
    page(f'      desk {shown_path(desk)}: {len(made)} item(s) created, existing files kept')
    if not getattr(args, 'legacy_mailpit', True):
        with clock.step('Portable Mailpit', 'setup'):
            page('      preparing the verified Windows Mailpit ...')
            try:
                ports = guided_mailpit.ensure_desk(desk, install=True)
            except guided_mailpit.MailpitError as err:
                raise NotReady('Mailpit', str(err), rerun_text(args)) from None
            page(f'      Portable Mailpit on loopback: http {ports["http"]}, smtp {ports["smtp"]}')
        return
    if pull_image:
        with clock.step('Mailpit image pull', 'setup'):
            page(f'      pulling {mailpit_image()} (once) ...')
            done = run(['docker', 'pull', mailpit_image()], timeout=900)
            if done.returncode:
                raise NotReady('Mailpit image', 'docker could not pull the Mailpit image: '
                               + ' '.join((done.stderr or '').split())[-200:],
                               f'check the internet connection and Docker Desktop, then {rerun_text(args)}')
    with clock.step('Mailpit', 'setup'):
        smtp, http = launch.mail_ports(start.read_mail(desk))  # the ports mail.json names stay pinned
        try:
            ports = bootstrap.start_mailpit(smtp, http, getattr(args, 'compose_project', COMPOSE_PROJECT),
                                            desk, explicit_project=True)
        except bootstrap.SetupError as err:
            raise NotReady('Mailpit', err.problem, launch.launcher_words(err.action)) from None
        page(f'      Mailpit (Compose project {getattr(args, "compose_project", COMPOSE_PROJECT)}) on loopback: '
             f'http {ports["http"]}, smtp {ports["smtp"]}')
        page(f'      {bootstrap.write_mail_config(desk, ports)}'.replace(str(desk), shown_path(desk)))
    if not loopback_only(start.read_mail(desk)):
        raise NotReady('Mailpit', 'mail.json in the desk folder names a Mailpit that is not on loopback only',
                       f'delete mail.json in the desk folder, then {rerun_text(args)}')
    # Save the Compose project once its loopback endpoints have been verified.
    from local_files import write_json
    stamp = desk / '.start' / 'judge-compose-project.json'
    stamp.parent.mkdir(exist_ok=True)
    write_json(stamp, {'name': getattr(args, 'compose_project', COMPOSE_PROJECT)}, replace=True)


def judge(args, page: Page, clock: Clock, checks=None, run=run_cmd, opener=launch.open_window,
          viewer=launch.ensure_viewer, mail_check=mail_problems) -> int:
    desk = args.desk
    first = not (desk / 'role-bindings.json').is_file()
    page(f'Agent Desk judge setup (Hermes route). Desk folder: {shown_path(desk)}')
    if desk == REPO or REPO in desk.parents:
        raise NotReady('Desk', 'the desk folder is inside the repository', f'run "{CMD_NAME}" --desk PATH with a '
                       'folder outside it')
    if desk.name.lower() in launch.LIVE_DESK_NAMES:
        raise NotReady('Desk', 'this is the live receiving desk, which the judge setup never touches',
                       f'use the default desk, or another --desk PATH')
    if not getattr(args, 'viewer_current', None):
        try:
            launch.fixed_viewer_manifest(str(Path(getattr(args, 'viewer', None) or REPO / 'visualizer').resolve()))
        except launch.LaunchError as err:
            raise NotReady(err.step, err.problem, err.action) from None
    import enroll
    try:
        args.role_settings = role_plan.select(desk, getattr(args, 'role_plan', None), enroll.REASONING_LEVELS)
    except (OSError, ValueError) as exc:
        raise NotReady('Role plan', str(exc), 'use the originally enrolled choices or choose a new desk') from None
    if args.role_settings:
        instructions = ('STEP 1 of 4  Have your existing Hermes session signed in and running.\n'
                        '  Setup will ask Hermes for these native role routes:\n' +
                        '\n'.join(f'    {role}: {spec["provider"]} / {spec["model"]} / {spec["reasoning"]}'
                                  for role, spec in args.role_settings.items()))
    else:
        instructions = hermes_steps(args.provider, args.model)
    if first:
        if not page.ask(instructions, 'hermes and provider'):
            raise NotReady('Hermes', 'no answer in this window', rerun_text(args))
    else:
        page(instructions + '\n  (This desk is already enrolled: not waiting.)')
    page('\nSTEP 2 of 4  Checking the prerequisites (nothing is created in the desk until all pass)')
    checks = checks or Prerequisites(args, run=run)
    with clock.step('Prerequisite checks', 'prerequisites'):
        ok = checks.run_all()
    for line in checks.lines():
        page(line)
    if not ok:
        gap = checks.first_gap() or ('Prerequisites', 'a check failed', rerun_text(args))
        raise NotReady(gap[0], gap[1], f'{gap[2]}, then {rerun_text(args)}')
    hermes_rows = [line for line in checks.lines() if 'Hermes' in line]
    page('\nSTEP 3 of 4  Setting up the desk (the same steps as Setup.cmd --start; safe to repeat)')
    desk.mkdir(parents=True, exist_ok=True)
    page.log = launch.Log(desk)
    page.log(f'judge setup: desk {shown_path(desk)}')
    lock = launch.acquire_lock(desk)
    if lock is None:
        page('Another setup or Launch Desk is already starting this desk; nothing was started. Wait for it; '
             f'progress is in {launch.LAUNCH_DIR}/launch.log in the desk folder.')
        return BUSY
    try:
        applied = launch.apply_env(desk)
        if applied:
            page('      environment from .launch/env.json: ' + ', '.join(applied))
        if args.role_settings:
            try:
                args.role_plan = role_plan.remember(desk, args.role_settings, enroll.REASONING_LEVELS)
            except (OSError, ValueError) as exc:
                raise NotReady('Role plan', str(exc), 'verify the desk is writable or choose a new desk') from None
        if getattr(args, 'shared_intake', False) and not args.legacy_mailpit:
            launch.refuse_live_desk(desk)
            import intake_identity
            intake_identity.select_guided_profile(desk)
        prepare(desk, args, page, clock, checks.image_missing, run=run)
        import start
        runner = judge_start_class(page)(desk, bootstrap.start_args(setup_args(args)), rerun_text(args), out=page)
        with clock.step('Start steps (enroll, readback, processes, messages)', 'setup'):
            try:
                runner.run_all()
            except start.StartError as err:
                raise NotReady(err.step, err.problem, err.action) from None
        with clock.step('Viewer', 'setup'):
            mailpit = start.read_mail(desk).get('mailpit_http')
            try:
                state = viewer(desk, args.port, mailpit, page.log, viewer=getattr(args, 'viewer', None),
                               viewer_current=getattr(args, 'viewer_current', None))
            except launch.LaunchError as err:
                raise NotReady(err.step, err.problem, err.action) from None
            page(f'      Viewer {state} on {launch.viewer_url(args.port)}')
        with clock.step('Readiness check', 'setup'):
            run_line, problems = check_ready(desk, args.port, runner, mail_check=mail_check)
        if run_line is None or problems:
            raise NotReady('Readiness', '; '.join(problems) or 'the Run state could not be read',
                           next_action(problems, desk, rerun_text(args)))
        # Never repoint the user's working shortcuts to an unverified Viewer/build.
        with clock.step('Shortcuts', 'setup'):
            result = bootstrap.make_shortcuts(desk, setup_args(args))
            page(f'      shortcuts: {result}')
            if result.startswith('WARNING:'):
                raise NotReady('Shortcuts', result, f'check the desk folder is writable, then {rerun_text(args)}')
        if not args.no_window:
            how = opener(launch.viewer_url(args.port), desk)
            page('      Viewer launch requested' + (' in an Edge app window' if how == 'edge' else ' in your default browser'))
    finally:
        lock.close()
    page(ready_page(desk, args, run_line, hermes_rows, clock, reused=not first))
    page.log('judge setup: READY')
    return 0


def parse(argv=None):
    import enroll
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--desk', default=None, help=f'desk folder (default {shown_path(DEFAULT_DESK)})')
    ap.add_argument('--provider', default=enroll.DEFAULT_PROVIDER, help='model provider for all four roles')
    ap.add_argument('--model', default=enroll.DEFAULT_MODEL, help='model for all four roles')
    ap.add_argument('--reasoning', default=enroll.DEFAULT_REASONING, choices=enroll.REASONING_LEVELS)
    ap.add_argument('--timeout', type=float, default=900, help='seconds to wait for the enrollment turns')
    ap.add_argument('--port', type=int, default=launch.VIEWER_PORT, help='Viewer loopback port')
    ap.add_argument('--compose-project',
                    help='use a legacy Docker Compose mailbox with this project name')
    viewers = ap.add_mutually_exclusive_group()
    viewers.add_argument('--viewer', help='fixed, commit-pinned Viewer export (default: this package visualizer/)')
    viewers.add_argument('--viewer-current', help='shared Viewer release root for normal development viewing')
    ap.add_argument('--allow-other-hermes', action='store_true', help='accept an untested Hermes version')
    ap.add_argument('--no-prompt', action='store_true', help='do not wait for Enter (scripted runs)')
    ap.add_argument('--no-window', action='store_true', help='do not open the Viewer window')
    ap.add_argument('--role-plan', type=Path, help='JSON file containing exact native routes for four roles')
    args = ap.parse_args(argv)
    try:
        if args.role_plan:
            args.role_plan = args.role_plan.resolve(strict=True)
        args.role_settings = role_plan.load(args.role_plan, enroll.REASONING_LEVELS) if args.role_plan else None
    except (ValueError, OSError) as exc:
        ap.error(f'invalid --role-plan: {exc}')
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', args.provider):
        ap.error('--provider must be a Hermes provider name such as openrouter')
    if not 1024 <= args.port <= 65535:
        ap.error('--port must be between 1024 and 65535')
    if not (args.timeout > 0 and args.timeout != float('inf')):
        ap.error('--timeout must be a positive number of seconds')
    args.shared_intake = True  # guided installs; never migrate legacy desks
    args.desk_given = args.desk is not None
    args.desk = Path(args.desk or DEFAULT_DESK).resolve()
    if args.compose_project is not None and (args.desk / guided_mailpit.PORTABLE_STATE).exists():
        ap.error("this desk already has a portable Mailpit; omit --compose-project")
    args.legacy_mailpit = guided_mailpit.uses_compose(args.desk, requested=args.compose_project is not None)
    if args.compose_project is None:
        args.compose_project = bootstrap.judge_compose_project(args.desk, legacy=COMPOSE_PROJECT)
    if not bootstrap.PROJECT_NAME.fullmatch(args.compose_project):
        ap.error('--compose-project must contain lowercase letters, digits, underscores or hyphens')
    return args


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Hermes and docker print symbols a cp1252 console cannot show
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')
    args = parse(argv)
    os.chdir(REPO)  # pasteable commands are relative to the repository folder
    page = Page(prompt=not args.no_prompt)
    clock = Clock(page)
    outcome = 'failed'
    try:
        code = judge(args, page, clock)
        outcome = 'ready' if code == 0 else 'busy'
        return code
    except NotReady as err:
        outcome = 'not ready'
        page(f'\nNOT READY at "{err.step}": {err.problem}\nNEXT STEP: {err.action}\n'
             'Nothing more was started. Running it again is safe.')
        return 1
    except Exception as exc:  # noqa: BLE001 - gateway, websocket, sqlite, file: a console gets a next step, not a traceback
        outcome = 'not ready'
        page(f'\nNOT READY: {type(exc).__name__}: {exc}\nNEXT STEP: check that Hermes (`hermes gateway status`) and '
             f'the mailbox are ready, then {rerun_text(args)}. Details: {launch.LAUNCH_DIR}/launch.log in the '
             'desk folder.\nNothing more was started. Running it again is safe.')
        return 1
    finally:
        clock.save(args.desk, outcome)


if __name__ == '__main__':
    sys.exit(main())
