"""The Viewer's Start, Stop and bounded test-work controls.

Owner start/STOP still use the existing signed control path. Viewer work batches
live beside the disposable desk. Cross-process locks and durable status survive
Viewer restarts; a STOP epoch permanently cancels an older batch. New work waits
for queue capacity, retaining the feeder's pending/uncertain never-resend rule.
"""
import json
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'runtime' / 'ethos'))
sys.path.insert(0, str(REPO / 'tools'))
import desk_feed_state as feed_state

SPACING = 15  # minimum seconds between this batch's jobs; queue pressure may extend it
MAX_PENDING = 2
COUNTS = (1, 5, 10)
TIMEOUT = 120
HIDDEN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class ControlError(Exception):
    pass


def console_python() -> str:
    exe = Path(sys.executable)
    twin = exe.with_name('python.exe')
    return str(twin) if exe.name.lower() == 'pythonw.exe' and twin.is_file() else str(exe)


def run_state(run: dict) -> str:
    if run.get('owner_hold') is True:
        return 'held'
    if run.get('owner_hold') is not False:
        return 'unknown'
    return 'on' if run.get('enabled') is True else 'off'


def feeder_locked(desk: Path) -> bool:
    import feed
    try:
        with feed.feed_lock(feed_state.root(desk) / 'feeder'):
            return False
    except feed.LockHeld:
        return True


class Control:
    Error = ControlError

    def __init__(self, desk: Path, hermes_home: Path | None = None, runner=subprocess.run, spawn=subprocess.Popen):
        import owner_controls
        self.desk = Path(desk)
        self.home = Path(hermes_home or owner_controls.default_hermes_home()).absolute()
        self.runner, self.spawn = runner, spawn
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.batch = None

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
        try:
            active = feed_state.active(self.desk)
            batch = self.batch
            if active is not None:
                folder = active['folder']
                proc = batch.get('proc') if batch and batch['dir'] == folder else None
                batch = {'dir': folder, 'count': active['count'], 'proc': proc, 'log': folder / 'feed.jsonl'}
            if not batch:
                return {'running': False, 'sent': 0, 'total': 0}
            cancelled = active is not None and feed_state.cancelled(self.desk, active['epoch'])
            live = feeder_locked(self.desk)
            # An old epoch can never send again. Once its OS lease is free, a
            # broken status file must not prevent Stop/Start from recovering it.
            progress = {} if cancelled and not live else feed_state.read(batch['dir'] / 'status.json', {})
            code = batch['proc'].poll() if batch.get('proc') is not None else None
            if code is None and progress:
                phase = progress.get('state')
                if phase not in (*feed_state.TERMINAL, 'preparing', 'starting', 'running', 'uncertain'):
                    raise feed_state.StateError('the feeder status is unknown')
                if phase in feed_state.TERMINAL:
                    exit_code = progress.get('exit')
                    if (type(exit_code) is not int or (phase == 'finished' and exit_code != 0)
                            or (phase != 'finished' and exit_code == 0)):
                        raise feed_state.StateError('the feeder terminal status has no valid exit')
                    code = exit_code
            if cancelled and not live:
                code = 2
            running = live or code is None
            sent, seen = 0, set()
            try:
                lines = batch['log'].read_text(encoding='utf-8').splitlines()
            except FileNotFoundError:
                lines = []
            for index, line in enumerate(lines):
                try:
                    row = json.loads(line)
                except ValueError:
                    continue  # a torn line must not hide valid later progress
                if not isinstance(row, dict) or row.get('result') not in ('sent', 'dropped'):
                    continue
                label = row.get('label')
                if not isinstance(label, str):
                    label = index
                if label not in seen:
                    sent += 1
                    seen.add(label)
            state = {'running': running, 'sent': sent, 'total': batch['count'], 'exit': code}
            if progress.get('waiting'):
                state['waiting'] = progress['waiting']
            if running and not live and not batch.get('proc'):
                state['error'] = ('The previous batch has no confirmed exit yet; Stop work cancels it '
                                  'before another batch can be sent.')
            if code:
                try:
                    tail = (batch['dir'] / 'feed.out').read_text(encoding='utf-8', errors='replace').strip().splitlines()
                except OSError:
                    tail = []
                state['error'] = str(cancelled or progress.get('error') or ' '.join(tail[-2:])[-300:]
                                     or f'the feeder stopped (exit {code})')
            return state
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return {'running': True, 'sent': 0, 'total': 0,
                    'error': f'Work batch state is unknown ({type(exc).__name__}); no new batch can start.'}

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
            try:
                observed_epoch = feed_state.epoch(self.desk)
                feeding_stopped = feed_state.stopped(self.desk)
                run = self.run_record()
                state = run_state(run)
                if state == 'unknown':
                    raise ControlError('the Run hold state is unknown, so nothing was started; check monitor.py --status')
                if state == 'on' and not feeding_stopped:
                    return 'Run is already on'
                if feeding_stopped or state == 'held' or objectives.timer_expired_by_timer(run) or isinstance(run.get('timer'), dict):
                    self._sign('start')
                    message = 'Signed start sent; the monitor turns Run on within a few seconds'
                else:
                    self._tool([str(REPO / 'runtime' / 'ethos' / 'objectives.py'), '--root', str(self.desk), 'run',
                                '--owner-input', 'owner start (Viewer)', '--reason', 'Started from the Viewer.'])
                    message = 'Run is on'
                feed_state.acknowledge_start(self.desk, observed_epoch)
                return message
            except (OSError, ValueError) as exc:
                raise ControlError(str(exc)) from None

    def stop(self) -> str:
        # Never wait behind generation or Start. A newer epoch survives a concurrent Start acknowledgment.
        try:
            feed_state.request_stop(self.desk)
        except (OSError, ValueError) as exc:
            # Still attempt the actual owner STOP if feeder bookkeeping is unwritable.
            self._sign('stop')
            raise ControlError(f'Owner STOP signed, but feeder cancellation could not be saved: {exc}') from None
        self._sign('stop')
        return ('STOP signed and the work batch cancelled; an in-flight delivery may finish, '
                'but the feeder sends no next item')

    def sender_domain(self) -> str:
        import re
        try:
            policy = json.loads((self.desk / 'owner' / 'sender-policy.json').read_text(encoding='utf-8-sig'))
            domains = policy.get('known_external_domains')
            if not isinstance(domains, list) or not domains:
                raise ValueError('no known external supplier domain')
            domain = domains[0]
            if (not isinstance(domain, str) or len(domain) > 253
                    or not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', domain)
                    or '..' in domain or '.' not in domain):
                raise ValueError('invalid known external supplier domain')
            return domain
        except (OSError, ValueError, AttributeError) as exc:
            raise ControlError('A valid known supplier domain is required in owner/sender-policy.json; '
                               f'nothing was sent ({type(exc).__name__})') from None

    def batch_folder(self, stamp: str) -> Path:
        desk = self.desk.resolve()
        folder = (feed_state.root(desk) / f'batch-{stamp}').resolve()
        for target, what in ((desk, 'the desk'), (REPO.resolve(), 'the repository')):
            if folder == target or target in folder.parents:
                raise ControlError(f'a work batch would land inside {what}; nothing was sent')
        return folder

    def _admit_work(self):
        reason = feed_state.run_blocked(self.run_record())
        if reason:
            raise ControlError(reason)
        if feed_state.stopped(self.desk):
            raise ControlError('Work was stopped; press Start work before sending another batch')

    def send_work(self, count: int) -> str:
        import feed
        if type(count) is not int or count not in COUNTS:
            raise ControlError(f'count must be one of {COUNTS}')
        folder, spawn_attempted = None, False
        try:
            # Validate the destination before creating coordination files or a batch.
            stamp = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime()) + '-' + secrets.token_hex(4)
            candidate = self.batch_folder(stamp)
            feed.check_targets(self.desk.resolve(), candidate / 'feed.jsonl')
            with self.lock, feed.feed_lock(feed_state.root(self.desk) / 'submission'):
                admitted_epoch = feed_state.epoch(self.desk)
                self._admit_work()
                if self.work_state()['running'] or feeder_locked(self.desk):
                    raise ControlError('a batch is still being sent or has an unknown exit; wait or Stop work first')
                domain = self.sender_domain()
                folder = candidate
                folder.mkdir(parents=True, exist_ok=False)
                feed_state.publish(self.desk, folder, count, admitted_epoch)
                feed_state.status(folder, 'preparing')
                jobs = folder / 'jobs'
                self._tool([str(REPO / 'tools' / 'make_jobs.py'), '--seed', str(secrets.randbelow(10 ** 6)),
                            '--count', str(count), '--out', str(jobs), '--expected', str(folder / 'EXPECTED.json'),
                            '--desk', str(self.desk), '--sender-domain', domain])
                items = [{'at_seconds': i * SPACING, 'kind': 'job', 'job': f'job-{i + 1:02d}',
                          'label': f'{stamp}-job-{i + 1:02d}'} for i in range(count)]
                schedule = folder / 'schedule.json'
                schedule.write_text(json.dumps({'about': f'Viewer: send {count} job(s)', 'items': items}, indent=1),
                                    encoding='utf-8')
                reason = feed_state.cancelled(self.desk, admitted_epoch)
                if reason:
                    raise ControlError(reason)
                self._admit_work()
                log = folder / 'feed.jsonl'
                feed_state.status(folder, 'starting')
                with open(folder / 'feed.out', 'w', encoding='utf-8') as out:
                    spawn_attempted = True
                    proc = self.spawn([console_python(), '-B', str(REPO / 'tools' / 'feed.py'), '--desk', str(self.desk),
                                       '--schedule', str(schedule), '--log', str(log), '--jobs', str(jobs),
                                       '--managed', '--max-pending', str(MAX_PENDING), '--min-spacing', str(SPACING)],
                                      stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(REPO),
                                      creationflags=HIDDEN)
                self.batch = {'dir': folder, 'count': count, 'proc': proc, 'log': log}
                return f'Sending {count} job(s) as the desk has room, at least {SPACING} s apart'
        except (OSError, ValueError, KeyError, feed.FeedError, ControlError) as exc:
            if folder is not None:
                feed_state.status(folder, 'uncertain' if spawn_attempted else 'failed',
                                  **({} if spawn_attempted else {'exit': 1}), error=str(exc))
            if isinstance(exc, ControlError):
                raise
            raise ControlError(str(exc)) from None
