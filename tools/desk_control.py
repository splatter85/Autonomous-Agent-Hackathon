"""The Viewer's Start, Stop and bounded test-work controls.

Owner start/STOP still use the existing signed control path. Viewer work batches
live beside the disposable desk. Cross-process locks and durable status survive
Viewer restarts; a STOP epoch permanently cancels an older batch. New work waits
for queue capacity, retaining the feeder's pending/uncertain never-resend rule.

Demo desk only (an isolated loopback desk explicitly marked with
`python -B tools/desk_control.py demo-desk --desk DESK`, which writes DESK-work/demo-desk.json
after the same checks the feeder makes; `--off` removes it):
  * input-rate mode: send_work(count, rate=R) sends count (1-20) fresh jobs at a fixed input
    schedule of R jobs a minute (R in 1-4). It is an input rate, not a throughput claim: sends are
    never delayed for queue pressure; the batch stops, marked backlog-capped, once BACKLOG_CAP
    desk items are waiting. Stop work cancels it like any batch.
  * Send test job: send_work(1, test=True) sends exactly one fresh mail fixture through the desk's
    own loopback Mailpit (the watcher then gives it to Intake). While the previous test job is
    being sent, uncertain, or sent without a reply or report yet, another is refused with the
    reason; Stop work, then Start work, clears that refusal. Nothing is ever resent.
On any other desk both are refused (status 403) and /sandbox/state says demo is off.
/sandbox/state work.measure and work.testJob report only observed facts: feed log sends, the
desk's capture time (inAt) and its reply-delivered or report-registered time (outAt).
"""
import json
import secrets
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime
from email.parser import BytesHeaderParser
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'runtime' / 'ethos'))
sys.path.insert(0, str(REPO / 'tools'))
import desk_feed_state as feed_state

SPACING = 15  # minimum seconds between this batch's jobs; queue pressure may extend it
MAX_PENDING = 2
COUNTS = (1, 5, 10)
RATES = (1, 2, 3, 4)  # demo input rates, jobs per minute
RATE_MAX_COUNT = 20
BACKLOG_CAP = 15  # demo modes: no further send once this many desk items are waiting
TEST_POOL = 6  # the test job is the first mail (smtp) job of a fresh pool of this many
DEMO_MARKER = 'demo-desk.json'
SETUP_HOLD = 'Setup.cmd --start: desk enrolled; Run stays off until the owner signs start'
ITEM_FOLDERS = ('inbox', 'originals', 'no-work')
TIMEOUT = 120
HIDDEN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class ControlError(Exception):
    status = 409


class Refused(ControlError):
    """Not available on this desk (served as 403)."""
    status = 403


class Unconfirmed(ControlError):
    """The submission crossed a transport boundary; never report a definite rejection."""
    status = 503


def demo_refusal(desk: Path) -> str | None:
    """None when DESK is an explicitly marked, isolated loopback demo desk; otherwise the reason."""
    import ipaddress
    import urllib.parse
    import feed
    desk = Path(desk).resolve()
    try:
        marker = feed_state.read(feed_state.root(desk) / DEMO_MARKER)
    except feed_state.StateError as exc:
        return f'the demo desk marker cannot be read ({exc})'
    if not marker or marker.get('demo') is not True:
        return 'this is not a marked demo desk (python -B tools/desk_control.py demo-desk --desk DESK)'
    if marker.get('desk') != str(desk):
        return 'the demo desk marker names another desk folder'
    try:
        _, _, http, _ = feed.check_targets(desk, feed_state.root(desk) / 'demo-check.jsonl')
        host = urllib.parse.urlsplit(http).hostname if http else None
        if host is not None and host != 'localhost' and not ipaddress.ip_address(host).is_loopback:
            return 'mail.json names a Mailpit web address that is not loopback'
    except feed.FeedError as exc:
        return ' '.join(str(exc).split())
    except ValueError:
        return 'mail.json names a Mailpit web address that is not loopback'
    return None


def mark_demo(desk: Path, on: bool = True) -> str:
    """Write (or with on=False remove) the demo marker; refused unless the desk passes the feeder checks."""
    desk = Path(desk).resolve()
    path = feed_state.root(desk) / DEMO_MARKER
    if not on:
        path.unlink(missing_ok=True)
        return 'demo desk marker removed: input-rate mode and Send test job are off'
    feed_state.write(path, {'demo': True, 'desk': str(desk), 'at': time.time()})
    reason = demo_refusal(desk)
    if reason:
        path.unlink(missing_ok=True)
        raise Refused(f'not marked as a demo desk: {reason}')
    return 'marked as an isolated loopback demo desk: input-rate mode and Send test job are on'


def _seconds(stamp) -> float | None:
    try:
        return datetime.fromisoformat(str(stamp).replace('Z', '+00:00')).timestamp()
    except ValueError:
        return None


def _identity(desk: Path, folder: str, number: str):
    """('mail', Message-ID) or ('drop', '<label>.ready') for a captured item; None while unknown."""
    try:
        source = json.loads((desk / folder / number / 'source.json').read_text(encoding='utf-8'))
        if not isinstance(source, dict) or source.get('number') != number:
            return None
        if source.get('source') == 'desk-drop' and isinstance(source.get('source_id'), str):
            return ('drop', source['source_id'])
        if source.get('source') == 'mailpit':
            with open(desk / folder / number / 'message.eml', 'rb') as handle:
                head = BytesHeaderParser().parsebytes(handle.read(65536))
            mid = (head.get('Message-ID') or '').strip()
            return ('mail', mid) if mid else None
    except (OSError, ValueError, TypeError):
        return None
    return None


def feed_jobs(log: Path) -> list[dict]:
    """[{label, result, messageId | drop, sentAt}] from a feed log, in first-attempt order. result is
    sent / dropped / uncertain / refused / pending (no outcome logged yet) / not-sent."""
    try:
        lines = log.read_text(encoding='utf-8').splitlines()
    except FileNotFoundError:
        return []
    jobs, attempts = {}, {}
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or not isinstance(row.get('label'), str) or not isinstance(row.get('result'), str):
            continue
        job = jobs.setdefault(row['label'], {'label': row['label']})
        for key, name in (('message_id', 'messageId'), ('drop', 'drop')):
            if isinstance(row.get(key), str):
                job[name] = row[key]
        attempts.setdefault((row['label'], row.get('attempt')), set()).add(row['result'])
        if row['result'] in ('sent', 'dropped') and isinstance(row.get('actual_utc'), str):
            job.setdefault('sentAt', row['actual_utc'])
    for job in jobs.values():
        states = set().union(*(s for (label, _), s in attempts.items() if label == job['label']))
        job['result'] = next((r for r in ('sent', 'dropped', 'uncertain', 'refused') if r in states), None) or (
            'pending' if any('pending' in s and 'not-sent' not in s
                             for (label, _), s in attempts.items() if label == job['label']) else 'not-sent')
    return list(jobs.values())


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
        self.identities = {}  # item number -> ('mail', Message-ID) | ('drop', name); fixed once captured

    def run_record(self) -> dict:
        import objectives
        return objectives.load(self.desk)['run']

    def fresh_demo_hold(self) -> bool:
        """Only setup's untouched local hold is eligible, never a later owner STOP."""
        import objectives
        import owner_controls
        try:
            record = objectives.load(self.desk)
            run = record['run']
            if (run.get('reason') != SETUP_HOLD or run.get('enabled') is not False
                    or run.get('owner_hold') is not True or run.get('set_by') != 'local-operator'
                    or 'owner_input' in run or record.get('current_task')
                    or record.get('closed_tasks') or record.get('parked_tasks') or demo_refusal(self.desk)):
                return False
            if feed_state.epoch(self.desk) or any(
                    feed_state.read(feed_state.root(self.desk) / name) is not None
                    for name in ('start.json', 'active.json', 'test-job.json')):
                return False
            controls = self.desk / '.monitor' / owner_controls.CONTROLS_DIR
            if controls.is_dir() and any(controls.iterdir()):
                return False
            for name in (*ITEM_FOLDERS, 'work-orders'):
                folder = self.desk / name
                if folder.is_dir() and any(folder.iterdir()):
                    return False
            return True
        except (OSError, ValueError, TypeError, AttributeError, KeyError, feed_state.StateError):
            return False

    def start_fresh_demo_test(self) -> str:
        import owner_controls
        # Timestamp BEFORE the protected check: any later STOP wins the existing
        # monitor's issue-time arbitration, including an out-of-process STOP.
        issued = time.time()
        with self.lock:
            if not self.fresh_demo_hold():
                raise ControlError('This is no longer a fresh setup hold. Nothing was sent. Check the desk and use Start work separately.')
            try:
                owner_controls.sign_control(self.desk, 'start', self.home, now=issued)
                feed_state.acknowledge_start(self.desk, '')
            except (OSError, ValueError) as exc:
                raise ControlError(f'Start not confirmed; no test job sent ({exc})') from None
            return 'Signed start requested; waiting for Run'

    def state(self) -> dict:
        try:
            run = self.run_record()
            state, reason = run_state(run), run.get('reason') or ''
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            state, reason = 'unknown', 'the desk Run record could not be read'
        try:
            refusal = demo_refusal(self.desk)
        except Exception as exc:  # noqa: BLE001  an unreadable gate is simply off
            refusal = f'the demo desk checks failed ({type(exc).__name__})'
        demo = {'enabled': refusal is None, **({'reason': refusal} if refusal else {})}
        if state == 'held' and not refusal and self.fresh_demo_hold():
            demo['freshSetupHold'] = True
        return {'connected': True, 'run': state, 'reason': reason, 'demo': demo, 'work': self.work_state()}

    # --- observed facts: sends, captures and completions -----------------------------------------------

    def _items(self) -> dict:
        """{identity: item number} for every captured desk item whose identity is readable."""
        desk = self.desk.resolve()
        for folder in ITEM_FOLDERS:
            try:
                names = [p.name for p in (desk / folder).iterdir() if p.name.isdigit()]
            except OSError:
                continue
            for number in names:
                if number not in self.identities:
                    identity = _identity(desk, folder, number)
                    if identity:
                        self.identities[number] = identity
        found = {}
        for number in sorted(self.identities):
            found.setdefault(self.identities[number], number)
        return found

    def measure(self, folder: Path) -> dict:
        """One batch, observed facts only. sent: the feed log's sent/dropped rows; completed: those whose
        desk item has a reply-delivered or report-registered time; latency: capture (inAt) to that time."""
        meta = feed_state.read(folder / 'batch.json', {})
        jobs = feed_jobs(folder / 'feed.jsonl')
        out = {'mode': meta.get('mode') if meta.get('mode') in ('count', 'rate', 'test') else 'count'}
        if out['mode'] == 'rate' and meta.get('rate') in RATES:
            out['inputPerMinute'] = meta['rate']
            out['inputNote'] = 'input rate: planned arrivals, not completed throughput'
        sent = [job for job in jobs if job['result'] in ('sent', 'dropped')]
        out['sent'] = len(sent)
        uncertain = sum(job['result'] in ('uncertain', 'pending') for job in jobs)
        if uncertain:
            out['uncertain'] = uncertain
        if meta.get('calendarMixed') is True:
            out['calendarMixed'] = True
            out['completionUnknown'] = 'Use Work and Boss’s Calendar for mixed-job outcomes'
        elif sent:
            items = self._items()
            try:
                import desk_view
                batch_numbers = {items.get(('mail', job['messageId']) if 'messageId' in job
                                           else ('drop', job.get('drop'))) for job in jobs}
                rows, _ = desk_view.read_work_list(self.desk.resolve(), item_numbers=batch_numbers - {None})
                rows = {row['number']: row for row in rows if isinstance(row, dict) and 'number' in row}
            except Exception as exc:  # noqa: BLE001  completion stays unknown, never guessed
                rows = None
                out['completionUnknown'] = f'the desk work list could not be read ({type(exc).__name__})'
            for job in jobs:
                identity = ('mail', job['messageId']) if 'messageId' in job else ('drop', job.get('drop'))
                number = items.get(identity)
                if number is None:
                    continue
                job['item'] = number
                row = (rows or {}).get(number, {})
                for key in ('inAt', 'outAt', 'outBasis'):
                    if isinstance(row.get(key), str):
                        job[key] = row[key]
                start, end = _seconds(job.get('inAt')), _seconds(job.get('outAt'))
                if start is not None and end is not None and end >= start:
                    job['latencySeconds'] = round(end - start, 1)
            if rows is not None:
                done = [job for job in sent if 'outAt' in job]
                out['completed'] = len(done)
                out['backlog'] = len(sent) - len(done)
                times = [job['latencySeconds'] for job in done if 'latencySeconds' in job]
                if times:
                    out['latency'] = {'from': 'inAt (desk capture)', 'to': 'outAt (reply delivered or report registered)',
                                      'count': len(times), 'medianSeconds': round(statistics.median(times), 1),
                                      'maxSeconds': max(times)}
        out['jobs'] = jobs[:RATE_MAX_COUNT]
        return out

    def test_job(self) -> dict | None:
        """The latest Send test job: its exact IDs and observed progress, or None."""
        record = feed_state.read(feed_state.root(self.desk) / 'test-job.json')
        if not record or not isinstance(record.get('batch'), str) or not feed_state.BATCH_NAME.fullmatch(record['batch']):
            return None
        folder = feed_state.root(self.desk) / record['batch']
        facts = self.measure(folder)
        job = next((j for j in facts['jobs'] if j['label'] == record.get('label')), None)
        status = feed_state.read(folder / 'status.json', {})
        result = dict(job or {'label': record.get('label')}, batch=record['batch'], epoch=record.get('epoch'),
                      batchState=status.get('state', 'unknown'))
        if 'completionUnknown' in facts:
            result['completionUnknown'] = facts['completionUnknown']
        return result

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
            if progress.get('capped') is True:
                state['capped'] = True
            self._facts(state, batch['dir'])
            return state
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return {'running': True, 'sent': 0, 'total': 0,
                    'error': f'Work batch state is unknown ({type(exc).__name__}); no new batch can start.'}

    def _facts(self, state: dict, folder: Path) -> None:
        """Add measure and testJob; a failure here never hides the batch state above."""
        try:
            state['measure'] = self.measure(folder)
        except Exception as exc:  # noqa: BLE001
            state['measureError'] = f'measurement unavailable ({type(exc).__name__})'
        try:
            job = self.test_job()
            if job:
                state['testJob'] = job
        except Exception as exc:  # noqa: BLE001
            state['testJobError'] = f'test job state unavailable ({type(exc).__name__})'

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

    @staticmethod
    def _mail_job(jobs: Path) -> str:
        """The first generated job whose route is mail (smtp), read from its job.json (no outcome there)."""
        for number in range(1, TEST_POOL + 1):
            job_id = f'job-{number:02d}'
            try:
                meta = json.loads((jobs / job_id / 'job.json').read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if isinstance(meta, dict) and meta.get('route') == 'smtp':
                return job_id
        raise ControlError('the generated test pool has no mail job; nothing was sent')

    def _admit_work(self):
        reason = feed_state.run_blocked(self.run_record())
        if reason:
            raise ControlError(reason)
        if feed_state.stopped(self.desk):
            raise ControlError('Work was stopped; press Start work before sending another batch')

    def _test_job_refusal(self) -> str | None:
        """Why another test job may not be sent yet (the previous one is unresolved), or None."""
        record = feed_state.read(feed_state.root(self.desk) / 'test-job.json')
        if not record or record.get('epoch') != feed_state.epoch(self.desk):
            return None  # none yet, or Stop work since: a fresh fixture, never a resend
        job = self.test_job()
        if job is None:
            return None
        name = f"The test job {job.get('label')}" + (f" ({job['messageId']})" if job.get('messageId') else '')
        clear = ' Nothing is resent; Stop work, then Start work, clears this.'
        result = job.get('result')
        if 'outAt' in job:
            return None  # replied to or reported: resolved, whatever its send log said
        if result == 'uncertain':
            return f'{name} is uncertain: SMTP failed after connecting, so it may have arrived.{clear}'
        if result == 'pending':
            return f'{name} has no logged send outcome.{clear}'
        if result in ('sent', 'dropped') and 'outAt' not in job:
            if 'completionUnknown' in job:
                return f"{name} was sent; its completion is unknown ({job['completionUnknown']}).{clear}"
            where = f"item {job['item']}" if 'item' in job else 'not captured by the desk yet'
            return f'{name} was sent and has no reply or report yet ({where}).{clear}'
        return None

    def send_work(self, count: int, rate: int | None = None, test: bool = False, calendar: bool = False) -> str:
        import feed
        if type(calendar) is not bool:
            raise ControlError('calendar must be true or false')
        if calendar and (test or rate is None):
            raise ControlError('Mixed calendar jobs require a demo input rate')
        if type(test) is not bool:
            raise ControlError('test must be true or false')
        if test:
            if count != 1 or type(count) is not int or rate is not None:
                raise ControlError('Send test job sends exactly one job, with no input rate')
        elif rate is not None:
            if type(rate) is not int or rate not in RATES:
                raise ControlError(f'the input rate must be one of {RATES} jobs a minute')
            if type(count) is not int or not 1 <= count <= RATE_MAX_COUNT:
                raise ControlError(f'an input-rate batch sends 1 to {RATE_MAX_COUNT} jobs')
        elif type(count) is not int or count not in COUNTS:
            raise ControlError(f'count must be one of {COUNTS}')
        if test or rate is not None:
            refusal = demo_refusal(self.desk)
            if refusal:
                what = 'Send test job' if test else 'Input-rate mode'
                raise Refused(f'{what} is available only on a marked, isolated loopback demo desk: {refusal}')
        mode = 'test' if test else 'rate' if rate is not None else 'count'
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
                if test:
                    reason = self._test_job_refusal()
                    if reason:
                        raise ControlError(reason)
                domain = self.sender_domain()
                folder = candidate
                folder.mkdir(parents=True, exist_ok=False)
                feed_state.publish(self.desk, folder, count, admitted_epoch)
                feed_state.status(folder, 'preparing')
                jobs = folder / 'jobs'
                self._tool([str(REPO / 'tools' / 'make_jobs.py'), '--seed', str(secrets.randbelow(10 ** 6)),
                            '--count', str(TEST_POOL if test else count), '--out', str(jobs),
                            '--expected', str(folder / 'EXPECTED.json'),
                            '--desk', str(self.desk), '--sender-domain', domain,
                            *(['--job-mix', 'mixed'] if calendar else [])])
                if test:
                    items = [{'at_seconds': 0, 'kind': 'job', 'job': self._mail_job(jobs),
                              'label': f'{stamp}-test-job'}]
                    about = 'Viewer: Send test job (one fresh mail fixture)'
                elif rate is not None:
                    items = [{'at_seconds': i * 60 // rate, 'kind': 'job', 'job': f'job-{i + 1:02d}',
                              'label': f'{stamp}-job-{i + 1:02d}'} for i in range(count)]
                    about = f'Viewer demo: {count} job(s) at an input rate of {rate} a minute'
                else:
                    items = [{'at_seconds': i * SPACING, 'kind': 'job', 'job': f'job-{i + 1:02d}',
                              'label': f'{stamp}-job-{i + 1:02d}'} for i in range(count)]
                    about = f'Viewer: send {count} job(s)'
                schedule = folder / 'schedule.json'
                schedule.write_text(json.dumps({'about': about, 'items': items}, indent=1), encoding='utf-8')
                feed_state.write(folder / 'batch.json', {'mode': mode, 'count': count, 'rate': rate,
                                                         'labels': [item['label'] for item in items],
                                                         **({'calendarMixed': True} if calendar else {})})
                reason = feed_state.cancelled(self.desk, admitted_epoch)
                if reason:
                    raise ControlError(reason)
                self._admit_work()
                log = folder / 'feed.jsonl'
                feed_state.status(folder, 'starting')
                if test:  # recorded before the spawn: a crash after it still blocks a second test job
                    feed_state.write(feed_state.root(self.desk) / 'test-job.json',
                                     {'batch': folder.name, 'label': items[0]['label'], 'epoch': admitted_epoch,
                                      'at': time.time()})
                pacing = (['--max-pending', str(MAX_PENDING), '--min-spacing', str(SPACING)] if mode == 'count'
                          else ['--backlog-cap', str(BACKLOG_CAP)])
                with open(folder / 'feed.out', 'w', encoding='utf-8') as out:
                    spawn_attempted = True
                    proc = self.spawn([console_python(), '-B', str(REPO / 'tools' / 'feed.py'), '--desk', str(self.desk),
                                       '--schedule', str(schedule), '--log', str(log), '--jobs', str(jobs),
                                       '--managed', *pacing],
                                      stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(REPO),
                                      creationflags=HIDDEN)
                self.batch = {'dir': folder, 'count': count, 'proc': proc, 'log': log}
                if test:
                    return (f'Sending one test job ({items[0]["label"]}) through the desk Mailpit; '
                            'its Message-ID and item number appear here once known')
                if rate is not None:
                    return (f'Sending {count} job(s) at an input rate of {rate} a minute (one every {60 // rate} s); '
                            f'sending stops if {BACKLOG_CAP} desk items are waiting')
                return f'Sending {count} job(s) as the desk has room, at least {SPACING} s apart'
        except (OSError, ValueError, KeyError, feed.FeedError, ControlError) as exc:
            if folder is not None:
                feed_state.status(folder, 'uncertain' if spawn_attempted else 'failed',
                                  **({} if spawn_attempted else {'exit': 1}), error=str(exc))
            if spawn_attempted:
                raise Unconfirmed('Submission outcome unknown after starting the feeder; nothing was automatically retried') from None
            if isinstance(exc, ControlError):
                raise
            raise ControlError(str(exc)) from None


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description='Mark (or unmark) a disposable desk as an isolated loopback demo desk.')
    sub = ap.add_subparsers(dest='command', required=True)
    mark = sub.add_parser('demo-desk', help='turn input-rate mode and Send test job on (or --off) for DESK')
    mark.add_argument('--desk', required=True, type=Path)
    mark.add_argument('--off', action='store_true')
    args = ap.parse_args(argv)
    try:
        print(mark_demo(args.desk, on=not args.off))
    except (ControlError, OSError, ValueError) as exc:
        print(f'REFUSED: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
