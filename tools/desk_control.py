"""The Viewer's desk controls: Start and Stop work, and Send more work. Used by desk_view.py --control.

Start turns Run on the way the owner would by hand (setup/start.py run_on_step): a desk held by an owner
STOP, setup's hold or an ended run timer gets the owner's signed start (owner_controls.py sign-control
--action start, applied by the monitor within seconds); a desk that is only off (a role's idle pause, or a
fresh desk) is turned on with objectives.py run. Stop signs the owner STOP (the same as Stop Desk), so only
a signed start releases it. An unknown hold state is refused.

Send more work makes N fresh ordinary receiving jobs with tools/make_jobs.py and hands them to
tools/feed.py in the background, one every SPACING seconds. Each batch lives beside the desk, never in it:
<desk parent>/<desk name>-work/batch-<UTC time>/ holds the jobs, their EXPECTED.json, the schedule and
the feed log. One batch runs at a time. The feeder itself refuses the live desk, the live Hermes home and
the live Mailpit, and stops sending while the desk is held.
"""
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'runtime' / 'ethos'))

SPACING = 15  # seconds between the jobs of one batch
COUNTS = (1, 5, 10)
DEFAULT_DOMAIN = 'kestrel-fasteners.test'
TIMEOUT = 120
HIDDEN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class ControlError(Exception):
    pass


def console_python() -> str:
    """python.exe beside a pythonw.exe, so child tools print normally (the window is hidden anyway)."""
    exe = Path(sys.executable)
    twin = exe.with_name('python.exe')
    return str(twin) if exe.name.lower() == 'pythonw.exe' and twin.is_file() else str(exe)


def run_state(run: dict) -> str:
    if run.get('owner_hold') is True:
        return 'held'
    if run.get('enabled') is True:
        return 'on'
    return 'off' if run.get('owner_hold') is False else 'unknown'


class Control:
    Error = ControlError

    def __init__(self, desk: Path, hermes_home: Path | None = None, runner=subprocess.run, spawn=subprocess.Popen):
        import owner_controls
        self.desk = Path(desk)
        self.home = Path(hermes_home or owner_controls.default_hermes_home()).absolute()
        self.runner, self.spawn = runner, spawn
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.batch = None  # {'dir', 'count', 'proc', 'log'}

    # ------------------------------------------------------------ state

    def run_record(self) -> dict:
        import objectives
        return objectives.load(self.desk)['run']

    def state(self) -> dict:
        try:
            run = self.run_record()
            state, reason = run_state(run), run.get('reason') or ''
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            state, reason = 'unknown', 'the desk Run record could not be read'
        return {'connected': True, 'run': state, 'reason': reason, 'work': self.work_state()}

    def work_state(self) -> dict:
        batch = self.batch
        if not batch:
            return {'running': False, 'sent': 0, 'total': 0}
        sent = 0
        try:
            for line in batch['log'].read_text(encoding='utf-8').splitlines():
                row = json.loads(line) if line.strip() else {}
                sent += row.get('result') in ('sent', 'dropped')
        except (OSError, ValueError):
            pass
        code = batch['proc'].poll()
        state = {'running': code is None, 'sent': sent, 'total': batch['count'], 'exit': code}
        if code:  # a failed feeder is shown, not hidden
            try:
                tail = (batch['dir'] / 'feed.out').read_text(encoding='utf-8', errors='replace').strip().splitlines()
            except OSError:
                tail = []
            state['error'] = ' '.join(tail[-2:])[-300:] or f'the feeder stopped (exit {code})'
        return state

    # ------------------------------------------------------------ Run

    def _tool(self, argv: list[str]) -> str:
        done = self.runner([console_python(), '-B', *argv], capture_output=True, encoding='utf-8',
                           errors='replace', timeout=TIMEOUT, creationflags=HIDDEN, cwd=str(REPO))
        if done.returncode:
            detail = ' '.join(((done.stderr or '') + ' ' + (done.stdout or '')).split())[-300:]
            raise ControlError(detail or f'{Path(argv[0]).name} failed')
        return ' '.join((done.stdout or '').split())[-200:]

    def _sign(self, action: str) -> None:
        self._tool([str(REPO / 'runtime' / 'ethos' / 'owner_controls.py'), '--root', str(self.desk),
                    '--hermes-home', str(self.home), 'sign-control', '--action', action])

    def start(self) -> str:
        import objectives
        with self.lock:
            run = self.run_record()
            state = run_state(run)
            if state == 'on':
                return 'Run is already on'
            if state == 'unknown':
                raise ControlError('the Run hold state is unknown, so nothing was started; check monitor.py --status')
            if state == 'held' or objectives.timer_expired_by_timer(run) or isinstance(run.get('timer'), dict):
                self._sign('start')
                return 'Signed start sent; the monitor turns Run on within a few seconds'
            self._tool([str(REPO / 'runtime' / 'ethos' / 'objectives.py'), '--root', str(self.desk), 'run',
                        '--owner-input', 'owner start (Viewer)', '--reason', 'Started from the Viewer.'])
            return 'Run is on'

    def stop(self) -> str:
        # no lock: STOP never waits behind a start or a batch being generated
        self._sign('stop')
        return 'STOP signed; the monitor holds the desk within a few seconds'

    # ------------------------------------------------------------ work

    def sender_domain(self) -> str:
        try:
            policy = json.loads((self.desk / 'owner' / 'sender-policy.json').read_text(encoding='utf-8-sig'))
            domains = [d for d in policy.get('known_external_domains') or [] if isinstance(d, str) and d]
        except (OSError, ValueError, AttributeError):
            domains = []
        return domains[0] if domains else DEFAULT_DOMAIN

    def batch_folder(self, stamp: str) -> Path:
        """<desk parent>/<desk name>-work/batch-<stamp>, refused when it would land in the desk or the repository."""
        desk = self.desk.resolve()
        if not desk.name or desk.parent == desk:
            raise ControlError('the desk has no parent folder to hold work batches beside it')
        folder = (desk.parent / f'{desk.name}-work' / f'batch-{stamp}').resolve()
        for root, what in ((desk, 'the desk'), (REPO.resolve(), 'the repository')):
            if folder == root or root in folder.parents:
                raise ControlError(f'a work batch would land inside {what}; nothing was sent')
        return folder

    def send_work(self, count: int) -> str:
        if count not in COUNTS:
            raise ControlError(f'count must be one of {COUNTS}')
        with self.lock:
            if self.batch and self.batch['proc'].poll() is None:
                raise ControlError('a batch is still being sent; wait for it to finish')
            stamp = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime()) + '-' + secrets.token_hex(2)
            folder = self.batch_folder(stamp)
            folder.mkdir(parents=True, exist_ok=False)
            jobs = folder / 'jobs'
            self._tool([str(REPO / 'tools' / 'make_jobs.py'), '--seed', str(secrets.randbelow(10 ** 6)),
                        '--count', str(count), '--out', str(jobs), '--expected', str(folder / 'EXPECTED.json'),
                        '--desk', str(self.desk), '--sender-domain', self.sender_domain()])
            items = [{'at_seconds': i * SPACING, 'kind': 'job', 'job': f'job-{i + 1:02d}',
                      'label': f'{stamp}-job-{i + 1:02d}'} for i in range(count)]
            schedule = folder / 'schedule.json'
            schedule.write_text(json.dumps({'about': f'Viewer: send {count} job(s)', 'items': items}, indent=1),
                                encoding='utf-8')
            log = folder / 'feed.jsonl'
            with open(folder / 'feed.out', 'w', encoding='utf-8') as out:
                proc = self.spawn([console_python(), '-B', str(REPO / 'tools' / 'feed.py'), '--desk', str(self.desk),
                                   '--schedule', str(schedule), '--log', str(log), '--jobs', str(jobs)],
                                  stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(REPO),
                                  creationflags=HIDDEN)
            self.batch = {'dir': folder, 'count': count, 'proc': proc, 'log': log}
            span = (count - 1) * SPACING
            return f'Sending {count} job(s)' + (f' over {span} s' if span else '')
