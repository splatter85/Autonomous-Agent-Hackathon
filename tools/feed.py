"""Paced feeder: send a schedule of receiving jobs to a disposable desk, one at a time, at planned times.

    python -B tools/feed.py --desk DESK --schedule SCHEDULE.json --log FEED.jsonl [--jobs JOBS] [--dry-run]

SCHEDULE.json:
    {"records": [{"source": "<folder of purchase-order.csv / dock-count.csv>", "po": "PO-..."}],
     "items": [{"at_seconds": 0, "kind": "smtp" | "drop", "source": "<fixture path>", "label": "unique-name",
                "compose": "ech5" | "sample-761"   (smtp from a packing-slip .csv only)}]}
Paths are relative to the repository. Sources inside a folder with SHA256SUMS or MANIFEST.sha256 are checked
against it. Optional header keys ("about", "pins", "slots" mapping a shared plan's offer IDs to labels or
UNSUPPORTED, "official_slots") are carried for the record; UNSUPPORTED slots are printed and logged, never sent.
`kind` is a free slot for later kinds; smtp, drop and job are sent today.

  smtp  a .eml fixture is sent with its body untouched and fresh headers: To (the desk mailbox recorded by the
        watcher in DESK/.inbox-watch.json), Message-ID and Date. A packing-slip .csv is first composed into an
        email: "ech5" like ech5 common/judge/hermes-source.eml (ech8_run.composed_email), "sample-761" as
        setup/sample.py does (build_message). SMTP goes only to the loopback Mailpit in DESK/mail.json.
  drop  a folder holding ticket.md and the slip is copied byte for byte to DESK/desk-drop/<label>.ready, built
        in a .staging folder and renamed (feed_transport.drop_ready), so the watcher never sees half a drop.
  job   {"kind": "job", "job": "job-01", ...}: a folder that tools/make_jobs.py wrote under --jobs (outside the
        desk). Every file is checked against its SHA256SUMS; its records go to DESK/records/<po>/ with the
        others, then its mail/message.eml is sent as smtp above, or its desk-drop/ folder dropped as above.
        A generated calendar job is email only: no synthetic purchase order, no desk records to copy.

Before the first send, each records folder is copied to DESK/records/<po>/ (identical files are kept; a file
with other bytes is refused). The SMTP and drop code is feed_transport.py's (smtp_deliver, drop_ready); the loopback
mail.json and watcher mailbox checks are setup/sample.py's (smtp_endpoint, desk_mailbox).

Once only: FEED.jsonl is append-only. Each send writes a "pending" row first and its result after. On a
restart every label with any sent, refused, dropped, uncertain or pending row is skipped, never resent. Only
an attempt logged "not-sent" (no SMTP connection, or a drop that failed before its rename; the pending row of
that same attempt is then resolved) is tried again. One feeder per log: FEED.jsonl.lock is held for the whole
run, and the log is re-read before every pending row. Planned times count from the first start in the log,
so a restart keeps the original timeline and sends overdue items at once, in order.

Refused: the live desk (agentware-v15-receiving, by path or folder name), the live Hermes home and owner
folder, this repository as a desk, a log inside the desk, and the live Mailpit ports 57394/57395 (SMTP or
HTTP in mail.json). STOP: before each send and while waiting, DESK/current-objectives.json is read (read only);
if Run is not on or an ordinary role idle pause, the owner hold is not false, the timer has ended, or the
file cannot be read, the feeder exits 2. Viewer-managed batches also check their persistent STOP epoch,
use one feeder lock per desk, and wait for --max-pending capacity with --min-spacing between actual sends.
--backlog-cap N (the Viewer's demo input-rate mode and test job): the schedule is a fixed input timeline, never
delayed for queue pressure; instead, before each send, if N or more desk items are waiting (the same count as
--max-pending uses) the feeder sends nothing more, logs a "backlog-capped" event and exits 3.
Explicit scheduled qualification runs retain their original timing unless those options are supplied. Ctrl+C stops
it (exit 130). --dry-run checks everything, builds every message and prints the timeline; it sends, copies
and logs nothing.
"""
import argparse
import contextlib
import datetime
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import sys
import time
import urllib.parse
import uuid
from email.utils import formatdate
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
sys.path.insert(0, str(REPO / 'runtime' / 'ethos'))
import desk_feed_state as feed_state
import feed_transport as transport
from shown_path import shown_path  # noqa: E402

ECH8_DIR = REPO / 'docs' / 'campaigns' / 'ETHOS-CONVERGENCE-HARDENING' / 'ech8'


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Existing source-side consumers patch the feeder transport through this name.
ech8 = transport
sample = _load('sample_for_feed', REPO / 'setup' / 'sample.py')

KINDS = ('smtp', 'drop', 'job')
COMPOSERS = ('ech5', 'sample-761')
LABEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,60}')
DONE = ('sent', 'refused', 'dropped', 'uncertain', 'pending')  # a label with any of these is never resent


class FeedError(Exception):
    pass


class Stopped(Exception):
    pass


class BacklogCapped(Exception):
    pass


CAPPED = 3  # exit code: the --backlog-cap was reached; nothing more was sent


def utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


# --- identity checks -------------------------------------------------------------------------------------

def check_targets(desk: Path, log: Path) -> tuple[str, int, str, str]:
    """Refuse the live desk and ports; return (smtp host, smtp port, mailpit http, desk mailbox or '')."""
    problems = []
    if desk.name.casefold() == transport.LIVE_DESK.name.casefold():
        problems.append(f'the desk folder name {desk.name} is the live desk\'s')
    for other, label in ((transport.LIVE_DESK, 'the live desk'), (transport.LIVE_HERMES_HOME, 'the live Hermes home'),
                         (transport.LIVE_OWNER_HOME, 'the live owner folder'), (REPO, 'this repository')):
        if transport.inside(desk, other) or transport.inside(other, desk):
            problems.append(f'the desk overlaps {label}')
    if transport.inside(log, desk) or transport.inside(log, transport.LIVE_DESK):
        problems.append('the feed log must be outside the desk')
    if problems:
        raise FeedError('refused:\n  ' + '\n  '.join(problems))
    try:
        host, port, http = sample.smtp_endpoint(desk)
    except sample.SampleError as exc:
        raise FeedError(f'refused: {exc}') from None
    http_port = None
    try:
        http_port = urllib.parse.urlsplit(http).port if http else None
    except ValueError:
        pass
    if port in transport.LIVE_PORTS or http_port in transport.LIVE_PORTS:
        raise FeedError(f'refused: mail.json names a live Mailpit port ({transport.LIVE_PORTS[0]}/{transport.LIVE_PORTS[1]})')
    try:
        mailbox = sample.desk_mailbox(desk)
    except sample.SampleError:
        mailbox = ''
    return host, port, http, mailbox


def stop_state(desk: Path, admitted_epoch: str | None = None) -> str | None:
    """Read-only admission: running or ordinary idle rest; never STOP, unknown or expired."""
    if admitted_epoch is not None:
        reason = feed_state.cancelled(desk, admitted_epoch)
        if reason:
            return reason
    try:
        data = json.loads((desk / 'current-objectives.json').read_bytes())
        run = data['run']
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return f'the desk STOP flag cannot be read ({type(exc).__name__}); treated as STOP'
    return feed_state.run_blocked(run)


# --- schedule and sources --------------------------------------------------------------------------------

def load_schedule(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as exc:
        raise FeedError(f'schedule {shown_path(path)} cannot be read: {exc}') from None
    items = data.get('items') if isinstance(data, dict) else None
    if not isinstance(items, list) or not items:
        raise FeedError('the schedule needs a non-empty "items" list')
    labels, last = set(), -1
    for item in items:
        if not isinstance(item, dict):
            raise FeedError(f'schedule item {item!r} is not an object')
        label, at = item.get('label'), item.get('at_seconds')
        if not isinstance(label, str) or not LABEL.fullmatch(label) or label.casefold() in labels:
            raise FeedError(f'label {label!r} must be unique: letters, digits, ".", "_" or "-"')
        labels.add(label.casefold())
        if type(at) not in (int, float) or not math.isfinite(at) or at < last:
            raise FeedError(f'{label}: at_seconds must be a finite number, in non-decreasing order')
        last = at
        if item.get('kind') not in KINDS:
            raise FeedError(f'{label}: kind {item.get("kind")!r} is not sent by this feeder (only {", ".join(KINDS)})')
        if item['kind'] == 'job':
            if not isinstance(item.get('job'), str) or not LABEL.fullmatch(item['job']):
                raise FeedError(f'{label}: a job item names a generated job folder in "job" (for example job-01)')
        elif not isinstance(item.get('source'), str):
            raise FeedError(f'{label}: source must be a repository path')
        if item.get('compose') not in (None, *COMPOSERS):
            raise FeedError(f'{label}: compose must be one of {", ".join(COMPOSERS)}')
    for entry in data.get('records') or []:
        if not (isinstance(entry, dict) and isinstance(entry.get('source'), str)
                and isinstance(entry.get('po'), str) and LABEL.fullmatch(entry['po'])):
            raise FeedError(f'records entry {entry!r} needs "source" and a plain "po"')
    return data


def source_path(rel: str) -> Path:
    path = (REPO / rel).resolve()
    if not transport.inside(path, REPO):
        raise FeedError(f'source {rel} is outside the repository')
    return path


def pinned(path: Path) -> bytes:
    """The file's bytes, checked against the nearest SHA256SUMS or MANIFEST.sha256 above it (if any)."""
    data = path.read_bytes()
    for folder in path.parents:
        if not transport.inside(folder, REPO):
            break
        for name in ('SHA256SUMS', 'MANIFEST.sha256'):
            sums = folder / name
            if sums.is_file():
                rel = path.relative_to(folder).as_posix()
                for line in sums.read_text(encoding='utf-8').splitlines():
                    if line.strip():
                        digest, listed = line.split(None, 1)
                        if listed.strip().lstrip('*') == rel:
                            if hashlib.sha256(data).hexdigest() != digest:
                                raise FeedError(f'{rel} does not match {shown_path(sums, REPO)}; restore it')
                            return data
                raise FeedError(f'{rel} is not listed in {shown_path(sums, REPO)}')
    return data


def with_headers(raw: bytes, values: dict) -> bytes:
    """RAW with each header in VALUES replaced (folded lines included); the body is kept byte for byte."""
    end = re.search(rb'\r?\n\r?\n', raw)
    if end is None:
        raise FeedError('the email has no header/body separator')
    head, body = raw[:end.start()], raw[end.start():]
    eol = b'\r\n' if b'\r\n' in head else b'\n'
    names = {name.lower().encode('ascii') for name in values}
    kept, dropping = [], False
    for line in head.split(eol):
        if line[:1] in (b' ', b'\t'):
            if not dropping:
                kept.append(line)
            continue
        dropping = line.split(b':', 1)[0].strip().lower() in names
        if not dropping:
            kept.append(line)
    kept += [f'{name}: {value}'.encode('ascii') for name, value in values.items()]
    return eol.join(kept) + body


def message_id(label: str, sender: str) -> str:
    domain = sender.rpartition('@')[2] or 'feed.test'
    return f'<feed-{label.lower()}-{uuid.uuid4().hex[:12]}@{domain}>'


def build_email(item: dict, mailbox: str) -> tuple[str, list, bytes, str]:
    """(sender, recipients, bytes, Message-ID) for an smtp item: fixture body, fresh To/Message-ID/Date."""
    path = source_path(item['source'])
    data = pinned(path)
    compose = item.get('compose')
    if path.suffix.lower() == '.eml' and compose is None:
        raw = data
    elif path.suffix.lower() == '.csv' and compose == 'ech5':
        # This historical composer needs the original frozen fixture renderer.
        # Judge jobs, public sample mail, and physical drops use only package files.
        legacy = ECH8_DIR / 'ech8_run.py'
        if not legacy.is_file():
            raise FeedError('The ech5 composer requires the original campaign fixtures; use the sample-761 composer or a generated job.')
        raw = _load('ech8_fixture_composer', legacy).composed_email(data)
    elif path.suffix.lower() == '.csv' and compose == 'sample-761':
        raw = sample.build_message(mailbox, data).as_bytes()
    else:
        raise FeedError(f'{item["label"]}: smtp needs a .eml, or a .csv slip with "compose"')
    return fresh_headers(raw, item['label'], mailbox)


def fresh_headers(raw: bytes, label: str, mailbox: str) -> tuple[str, list, bytes, str]:
    sender, _ = transport.mail_endpoints(raw)
    mid = message_id(label, sender)
    raw = with_headers(raw, {'To': mailbox, 'Message-ID': mid, 'Date': formatdate(localtime=True)})
    return sender, [mailbox], raw, mid


def drop_files(item: dict) -> dict:
    folder = source_path(item['source'])
    if not (folder / 'ticket.md').is_file():
        raise FeedError(f'{item["label"]}: a drop source must be a folder holding ticket.md')
    return {p.relative_to(folder).as_posix(): pinned(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def load_job(jobs: Path, job_id: str) -> dict:
    """A tools/make_jobs.py job folder: {'meta', 'records', 'mail' | 'drop'}, every file checked against its
    SHA256SUMS; a file that is missing, changed or not listed is refused."""
    folder = jobs / job_id
    try:
        listed = {}
        for line in (folder / 'SHA256SUMS').read_text(encoding='utf-8').splitlines():
            if line.strip():
                digest, rel = line.split(None, 1)
                listed[rel.strip().lstrip('*')] = digest
        on_disk = {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()} - {'SHA256SUMS'}
        if on_disk != set(listed):
            raise FeedError(f'job {job_id}: files differ from its SHA256SUMS ({sorted(on_disk ^ set(listed))})')
        files = {}
        for rel, digest in listed.items():
            data = (folder / rel).read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise FeedError(f'job {job_id}: {rel} does not match its SHA256SUMS')
            files[rel] = data
        meta = json.loads(files['job.json'])
    except (OSError, ValueError, KeyError) as exc:
        raise FeedError(f'job {job_id} cannot be read from the jobs folder ({type(exc).__name__}: {exc})') from None
    if isinstance(meta, dict) and meta.get('kind') == 'calendar':
        if meta.get('route') != 'smtp' or set(files) != {'job.json', 'mail/message.eml'} or not files['mail/message.eml']:
            raise FeedError(f'job {job_id}: calendar job requires only a local SMTP message and no desk records')
        return {'meta': meta, 'records': {}, 'mail': files['mail/message.eml']}
    if not (isinstance(meta, dict) and isinstance(meta.get('po'), str) and LABEL.fullmatch(meta['po'])
            and meta.get('route') in ('smtp', 'drop')):
        raise FeedError(f'job {job_id}: job.json needs a plain po and route smtp or drop')
    job = {'meta': meta, 'records': {rel.split('/', 1)[1]: data for rel, data in files.items()
                                     if rel.startswith('records/') and rel.count('/') == 1}}
    if meta['route'] == 'smtp':
        job['mail'] = files.get('mail/message.eml')
    else:
        job['drop'] = {rel.split('/', 1)[1]: data for rel, data in files.items() if rel.startswith('desk-drop/')}
    if not job['records'] or not (job.get('mail') or (job.get('drop') or {}).get('ticket.md')):
        raise FeedError(f'job {job_id}: needs records/*.csv and mail/message.eml or desk-drop/ticket.md')
    return job


def records_plan(desk: Path, schedule: dict, jobs: dict | None = None) -> list[tuple[Path, bytes, bool]]:
    """[(target, bytes, already there)] for every records file (schedule records, then each generated job's);
    refuses a target with other bytes."""
    wanted = []
    for entry in schedule.get('records') or []:
        folder = source_path(entry['source'])
        files = [p for p in sorted(folder.iterdir()) if p.is_file() and p.suffix.lower() == '.csv']
        if not files:
            raise FeedError(f'records {entry["source"]} holds no .csv files')
        wanted += [(entry['po'], path.name, pinned(path)) for path in files]
    for job in (jobs or {}).values():
        wanted += [(job['meta']['po'], name, data) for name, data in sorted(job['records'].items())]
    plan, seen = [], {}
    for po, name, data in wanted:
        target = desk / 'records' / po / name
        if seen.setdefault(target, data) != data:
            raise FeedError(f'two sources give {shown_path(target, desk)} different bytes')
        if target.exists() and target.read_bytes() != data:
            raise FeedError(f'{shown_path(target, desk)} exists with other bytes; use a fresh desk')
        if all(t != target for t, _, _ in plan):
            plan.append((target, data, target.exists()))
    return plan


def sender_policy_warnings(desk: Path, senders: set) -> list[str]:
    try:
        policy = json.loads((desk / 'owner' / 'sender-policy.json').read_bytes())
        known = {d.casefold() for d in policy.get('known_external_domains') or []}
    except (OSError, ValueError, AttributeError):
        return ['DESK/owner/sender-policy.json cannot be read; check how the suppliers will be classified']
    return [f'{domain} is not a known-external domain in DESK/owner/sender-policy.json'
            for domain in sorted({s.rpartition('@')[2].casefold() for s in senders}) if domain not in known]


# --- the log ---------------------------------------------------------------------------------------------

def read_log(log: Path) -> list[dict]:
    try:
        lines = log.read_text(encoding='utf-8').splitlines()
    except FileNotFoundError:
        return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
            if isinstance(row, dict):
                rows.append(row)
        except ValueError:
            continue  # a torn last line from a crash; the pending row before it still blocks a resend
    return rows


def append(log: Path, **row) -> dict:
    """One JSON line. A torn last line left by a crash is ended first, so this row stays readable."""
    row = {'actual_utc': utc(), **row}
    with open(log, 'a+b') as handle:
        handle.seek(0, os.SEEK_END)
        prefix = b''
        if handle.tell():
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b'\n':
                prefix = b'\n'
            handle.seek(0, os.SEEK_END)
        handle.write(prefix + (json.dumps(row) + '\n').encode('utf-8'))
        handle.flush()
    return row


def finished_labels(rows: list) -> dict:
    """{label: first blocking result} for labels that must never be sent again: ANY row with a DONE result
    blocks the label, whatever comes after it. The one exception is a pending row whose own attempt ended
    not-sent (same attempt id: no connection, or a drop that never reached the rename); that attempt is
    retryable, unless another row blocks the label."""
    resolved = {(r.get('label'), r.get('attempt')) for r in rows
                if r.get('result') == 'not-sent' and r.get('attempt')}
    done = {}
    for row in rows:
        if not row.get('label') or row.get('result') not in DONE:
            continue
        if row['result'] == 'pending' and (row['label'], row.get('attempt')) in resolved:
            continue
        done.setdefault(row['label'], row['result'])
    return done


def reserved_labels(rows: list[dict]) -> set[str]:
    """Labels with a delivery or an unresolved attempt; rejected/not-sent attempts release capacity.

    The never-resend reader intentionally preserves a first blocking pending row.
    Capacity instead joins each pending row to that same attempt's actual outcome.
    An uncertain/delivered attempt is never released by a different rejected one.
    """
    attempts = {}
    for row in rows:
        label, result = row.get('label'), row.get('result')
        if isinstance(label, str) and isinstance(result, str):
            attempts.setdefault((label, row.get('attempt')), set()).add(result)
    return {label for (label, attempt), states in attempts.items()
            if states & {'sent', 'dropped', 'uncertain'}
            or ('pending' in states and not states & {'refused'}
                and not (attempt and 'not-sent' in states))}


class LockHeld(FeedError):
    pass


@contextlib.contextmanager
def feed_lock(log: Path):
    """An exclusive lock on LOG.lock for the whole run, released by the OS if the feeder dies."""
    path = log.with_name(log.name + '.lock')
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, 'a+b')
    try:
        try:
            if os.name == 'nt':
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise LockHeld(f'another feeder is running on this log ({shown_path(path)} is locked); '
                           'one feeder per log, nothing was sent') from None
        try:
            yield
        finally:
            if os.name == 'nt':
                import msvcrt
                handle.seek(0)
                with contextlib.suppress(OSError):
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    finally:
        handle.close()


# --- run -------------------------------------------------------------------------------------------------

def run(desk: Path, schedule_path: Path, log: Path, dry: bool, clock=time.time, sleep=time.sleep,
        poll: float = 5.0, jobs: Path | None = None, max_pending: int | None = None,
        min_spacing: float = 0, managed: bool = False, backlog_cap: int | None = None) -> int:
    desk, log = desk.resolve(), log.resolve()
    if max_pending is not None and (type(max_pending) is not int or max_pending < 1):
        raise FeedError('max_pending must be a positive whole number')
    if backlog_cap is not None and (type(backlog_cap) is not int or backlog_cap < 1):
        raise FeedError('backlog_cap must be a positive whole number')
    if type(min_spacing) not in (int, float) or not math.isfinite(min_spacing) or min_spacing < 0:
        raise FeedError('min_spacing must be finite and non-negative')
    if not managed or dry:
        return _run(desk, schedule_path, log, dry, clock, sleep, poll, jobs, max_pending, min_spacing,
                    backlog_cap=backlog_cap)
    # Validate the target before writing any coordination/status file.
    check_targets(desk, log)
    active = feed_state.active(desk)
    if active is None or active['folder'] != log.parent or log.name != 'feed.jsonl':
        raise FeedError('this is not the active Viewer batch; nothing was sent')
    with feed_lock(feed_state.root(desk) / 'feeder'):
        feed_state.status(log.parent, 'running')
        try:
            code = _run(desk, schedule_path, log, False, clock, sleep, min(poll, 1.0), jobs,
                        max_pending, min_spacing, active['epoch'], backlog_cap=backlog_cap)
        except BaseException as exc:
            feed_state.status(log.parent, 'failed', exit=130 if isinstance(exc, KeyboardInterrupt) else 1,
                              error=f'{type(exc).__name__}: {exc}')
            raise
        extra = {}
        if code == CAPPED:
            capped = [r for r in read_log(log) if r.get('event') == 'backlog-capped']
            extra = {'capped': True, 'error': capped[-1]['reason'] if capped else 'backlog-capped'}
        feed_state.status(log.parent, 'finished' if code == 0 else 'stopped', exit=code, **extra)
        return code


def _run(desk: Path, schedule_path: Path, log: Path, dry: bool, clock, sleep, poll,
         jobs: Path | None, max_pending: int | None, min_spacing: float,
         admitted_epoch: str | None = None, backlog_cap: int | None = None) -> int:
    desk, log = desk.resolve(), log.resolve()
    host, port, http, mailbox = check_targets(desk, log)
    schedule = load_schedule(schedule_path)
    items = schedule['items']
    if any(i['kind'] in ('smtp', 'job') for i in items) and not mailbox:
        if not dry:
            raise FeedError('start the desk\'s inbox watcher first (watch, with --mailpit): it records the mailbox')
        mailbox = 'receiving@agentware.test'
        print(f'(dry run: no watcher mailbox recorded; showing {mailbox})')
    rows = read_log(log)
    done = finished_labels(rows)
    starts = [r['started_at'] for r in rows if r.get('event') == 'start' and 'started_at' in r]
    job_ids = sorted({i['job'] for i in items if i['kind'] == 'job'})
    if job_ids and jobs is None:
        raise FeedError('the schedule names generated jobs: pass --jobs, the folder tools/make_jobs.py wrote')
    if jobs is not None:
        jobs = jobs.resolve()
        if transport.inside(jobs, desk) or transport.inside(desk, jobs):
            raise FeedError('refused: the jobs folder must be outside the desk')
    loaded = {job_id: load_job(jobs, job_id) for job_id in job_ids}
    plan = records_plan(desk, schedule, loaded)
    built = {}
    for item in items:  # build everything first: a bad fixture stops the feed before anything is sent
        if item['kind'] == 'job':
            job = loaded[item['job']]
            item['source'] = f'job:{item["job"]} {job["meta"].get("po", "calendar-invite")}'
            item['route'] = job['meta']['route']
            built[item['label']] = (fresh_headers(job['mail'], item['label'], mailbox) if 'mail' in job
                                    else job['drop'])
        else:
            item['route'] = item['kind']
            built[item['label']] = build_email(item, mailbox) if item['kind'] == 'smtp' else drop_files(item)
    print(f'Desk {shown_path(desk)}: SMTP {host}:{port} (loopback), mailbox {mailbox or "-"}, '
          f'{len(items)} item(s) over {items[-1]["at_seconds"]:.0f}s, log {shown_path(log)}')
    unsupported = [s.get('id') for s in schedule.get('slots') or []
                   if isinstance(s, dict) and s.get('hermes') == 'UNSUPPORTED']
    if unsupported:
        print(f'UNSUPPORTED slots (nothing is sent for them): {", ".join(map(str, unsupported))}')
    for warning in sender_policy_warnings(desk, {b[0] for b in built.values() if isinstance(b, tuple)}):
        print('WARNING: ' + warning)
    reason = stop_state(desk, admitted_epoch)
    if reason:
        print(f'STOPPED: {reason}; nothing is sent.')
        return 2
    if dry:
        for target, _, there in plan:
            print(f'  records: {"keep" if there else "would copy"} {shown_path(target, desk)}')
        for item in items:
            what = built[item['label']]
            detail = (f'from {what[0]}, Message-ID {what[3]}' if item['route'] == 'smtp' else
                      f'-> desk-drop/{item["label"]}.ready ({len(what)} files)')
            state = f'skip ({done[item["label"]]})' if item['label'] in done else 'would send'
            print(f'  +{item["at_seconds"]:>6.0f}s  {item["label"]:<24} {item["kind"]:<5} {state}: '
                  f'{item["source"]} {detail}')
        print('DRY RUN: nothing was sent, copied or logged.')
        return 0
    log.parent.mkdir(parents=True, exist_ok=True)
    with feed_lock(log):
        return feed_locked(desk, schedule_path, log, items, built, plan, unsupported, host, port, clock, sleep,
                           poll, max_pending, min_spacing, admitted_epoch, backlog_cap)


def feed_locked(desk, schedule_path, log, items, built, plan, unsupported, host, port, clock, sleep, poll,
                max_pending=None, min_spacing=0, admitted_epoch=None, backlog_cap=None) -> int:
    rows = read_log(log)  # again, under the lock
    done = finished_labels(rows)
    starts = [r['started_at'] for r in rows if r.get('event') == 'start' and 'started_at' in r]
    started = starts[0] if starts else clock()
    append(log, event='start' if not starts else 'restart', started_at=started, schedule=shown_path(schedule_path),
           already_done=sorted(done), unsupported=unsupported)
    reason = stop_state(desk, admitted_epoch)
    if reason:
        append(log, event='stopped', reason=reason)
        return 2
    capacity = next((r for r in rows if r.get('event') == 'capacity'), None)
    if (max_pending is not None or backlog_cap is not None) and capacity is None:
        pending, terminal = feed_state.workload(desk)
        capacity = append(log, event='capacity', pending=pending, terminal=terminal,
                          previous_labels=sorted(done))
    def outstanding_work():
        pending, terminal = feed_state.workload(desk)
        sent = reserved_labels(read_log(log))
        own = len(sent - set(capacity['previous_labels']))
        # Reserve capacity for delivered mail or drops not imported yet, and for
        # attempts whose result was uncertain. Never resend to fill the gap.
        reserved = capacity['pending'] + own - max(0, terminal - capacity['terminal'])
        return max(pending, reserved)
    last_send = max((r.get('dispatch_at', 0) for r in rows
                     if type(r.get('dispatch_at')) in (int, float)), default=0)
    for target, data, _ in plan:
        reason = stop_state(desk, admitted_epoch)
        if reason:
            append(log, event='stopped', reason=reason)
            return 2
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, 'xb') as handle:
                handle.write(data)
            print(f'records: copied {shown_path(target, desk)}')
    try:
        for item in items:
            label = item['label']
            if label in done:
                print(f'skip {label}: already {done[label]} (never resent)')
                continue
            due = started + item['at_seconds']
            earliest = max(due, last_send + min_spacing)
            waiting_reason = None
            while True:
                reason = stop_state(desk, admitted_epoch)
                if reason:
                    raise Stopped(reason)
                if clock() < earliest:
                    sleep(min(poll, max(0.0, earliest - clock())))
                    continue
                if max_pending is not None:
                    outstanding = outstanding_work()
                    if outstanding >= max_pending:
                        message = f'Waiting for the desk ({outstanding} pending, limit {max_pending})'
                        if waiting_reason != message:
                            append(log, event='backpressure', pending=outstanding, limit=max_pending)
                            print(message, flush=True)
                            if admitted_epoch is not None:
                                feed_state.status(log.parent, 'running', waiting=message)
                            waiting_reason = message
                        sleep(min(poll, 1.0))
                        continue
                break
            if backlog_cap is not None:
                # A fixed input timeline is never delayed for queue pressure; it ends at the cap instead.
                outstanding = outstanding_work()
                if outstanding >= backlog_cap:
                    raise BacklogCapped(f'backlog-capped: {outstanding} desk items waiting (cap {backlog_cap}); '
                                        'no further item is sent')
            if waiting_reason and admitted_epoch is not None:
                feed_state.status(log.parent, 'running')
            blocked = finished_labels(read_log(log)).get(label)
            if blocked:
                print(f'skip {label}: already {blocked} (never resent)')
                continue
            reason = stop_state(desk, admitted_epoch)
            if reason:
                raise Stopped(reason)
            last_send = clock()
            send(desk, log, item, built[label], host, port, due, dispatch_at=last_send,
                 admitted_epoch=admitted_epoch)
    except Stopped as exc:
        append(log, event='stopped', reason=str(exc))
        print(f'STOPPED: {exc}; no further item is sent.')
        return 2
    except BacklogCapped as exc:
        append(log, event='backlog-capped', reason=str(exc))
        print(f'STOPPED: {exc}.')
        return CAPPED
    except KeyboardInterrupt:
        append(log, event='interrupted')
        print('Interrupted (Ctrl+C); items already logged are never resent.')
        return 130
    append(log, event='finished')
    print('FINISHED: every item was sent or skipped.')
    return 0


def send(desk: Path, log: Path, item: dict, what, host: str, port: int, due: float,
         dispatch_at: float | None = None, admitted_epoch: str | None = None) -> None:
    label, planned = item['label'], datetime.datetime.fromtimestamp(due, datetime.timezone.utc).isoformat(
        timespec='seconds')
    base = dict(label=label, kind=item['kind'], source=item['source'], planned_at_seconds=item['at_seconds'],
                planned_utc=planned, attempt=uuid.uuid4().hex[:12],
                dispatch_at=time.time() if dispatch_at is None else dispatch_at)
    if item['route'] == 'smtp':
        sender, recipients, raw, mid = what
        append(log, result='pending', message_id=mid, **base)
        reason = stop_state(desk, admitted_epoch)
        if reason:
            append(log, result='not-sent', message_id=mid, error=reason, **base)
            raise Stopped(reason)
        try:
            refused = transport.smtp_deliver(host, port, sender, recipients, raw)
        except transport.SmtpNotSent as exc:
            append(log, result='not-sent', message_id=mid, error=str(exc), **base)
            raise FeedError(f'{label}: {exc}; rerun to try it again') from None
        except transport.SmtpUncertain as exc:
            append(log, result='uncertain', message_id=mid, error=str(exc), **base)
            print(f'{label}: SMTP failed after connecting; logged uncertain, never resent')
            return
        result = 'refused' if refused else 'sent'
        append(log, result=result, message_id=mid, **base)
        print(f'{utc()} {label}: {result} {mid}')
    else:
        name = f'{label}.ready'
        append(log, result='pending', drop=name, **base)
        reason = stop_state(desk, admitted_epoch)
        if reason:
            append(log, result='not-sent', drop=name, error=reason, **base)
            raise Stopped(reason)
        drop = desk / 'desk-drop'
        try:
            transport.drop_ready(drop, name, what)
        except (OSError, transport.TransportError) as exc:
            if (drop / name).exists():  # the rename may have happened: keep pending, never redrop
                raise FeedError(f'{label}: drop state unclear ({exc}); logged pending, never redropped') from None
            shutil.rmtree(drop / (name[:-len('.ready')] + '.staging'), ignore_errors=True)
            append(log, result='not-sent', drop=name, error=f'{type(exc).__name__}: {exc}', **base)
            raise FeedError(f'{label}: drop failed before it was published ({exc}); rerun to try it again') from None
        append(log, result='dropped', drop=name, **base)
        print(f'{utc()} {label}: dropped desk-drop/{name}')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--desk', required=True, type=Path)
    ap.add_argument('--schedule', required=True, type=Path)
    ap.add_argument('--log', required=True, type=Path, help='append-only feed log (jsonl), outside the desk')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--jobs', type=Path, help='folder written by tools/make_jobs.py, for "kind": "job" items')
    ap.add_argument('--managed', action='store_true', help='use the Viewers durable batch and cancellation records')
    ap.add_argument('--max-pending', type=int, help='wait while this many desk items are pending')
    ap.add_argument('--min-spacing', type=float, default=0, help='minimum seconds between actual sends')
    ap.add_argument('--backlog-cap', type=int, help='send nothing more once this many desk items are waiting (exit 3)')
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')
    try:
        return run(args.desk, args.schedule, args.log, args.dry_run, jobs=args.jobs,
                   max_pending=args.max_pending, min_spacing=args.min_spacing, managed=args.managed,
                   backlog_cap=args.backlog_cap)
    except KeyboardInterrupt:
        print('Interrupted before sending started.')
        return 130
    except (FeedError, transport.TransportError, OSError, ValueError, UnicodeError) as exc:
        what = '' if isinstance(exc, (FeedError, transport.TransportError)) else f'{type(exc).__name__}: '
        print(f'FEED FAILED: {what}{exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
