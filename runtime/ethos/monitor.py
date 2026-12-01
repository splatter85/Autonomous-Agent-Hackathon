"""ETHOS model-free monitor: reads the desk, decides with monitor_policy, submits native wakes.

It never answers approvals, never relays a Director answer and never carries item content into a
wake. Outside the desk's own .monitor directory it writes only Current Objectives (owner STOP/start
receipts, and turning Run back on after a role's idle pause when new work arrives) and create-once
review-pile notes with no item content. It refuses to act on an owner hold. From the checkout root:

    python -B runtime/ethos/monitor.py --root DESK --once [--dry-run] [--role worker|intake]
    python -B runtime/ethos/monitor.py --root DESK --supervise
    python -B runtime/ethos/monitor.py --root DESK --status | --stop

The supervisor and the monitor child keep separate records (supervisor.json, monitor.json) so a
child write cannot hide the supervisor's child pid or restart count.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sqlite3
import stat
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from local_files import (canonical_order, has_complete_order, is_redirected, local_directory,  # noqa: E402
                         order_predates_capture, publication, write_json)
from monitor_policy import DRIFT_TOOL_ITEMS, WAKE_ATTEMPTS, Observation, choose  # noqa: E402
import objectives  # noqa: E402
import owner_controls  # noqa: E402
import inbox  # noqa: E402

HERMES = os.environ.get('HERMES_BIN', 'hermes')
STATE_DIR = '.monitor'
STATE, LOCK, STOP = 'state.json', 'monitor.lock', 'stop.flag'
WATCH_GUARD, SUPERVISOR_GUARD = 'watch.sqlite', 'supervisor.sqlite'
SUPERVISOR_LOCK = 'supervisor.lock'  # pre-upgrade metadata; never use it to terminate a process
SUPERVISOR, CHILD = 'supervisor.json', 'monitor.json'
POLL_SECONDS, MAX_RESTARTS, BACKOFF_BASE = 15, 5, 10
INTAKE_ACTIVE_POLL_SECONDS = 1.5  # Native status only; no new agent turns are requested.
FAIL_BACKOFF_SECONDS, FAIL_BACKOFF_MAX = 60, 1800
HEALTHY_SECONDS = 600  # a child up this long has recovered: its restart count starts again
MAX_RESTART_DELAY = 300
UNKNOWN_GRACE_SECONDS = 600  # report old uncertainty; elapsed time does not prove a wake was unsent
OWNER_POLL_SECONDS = 3
WAKE_TEXTS = {
    'worker': ("Monitor wake: the run switch is on. Recheck the current objective, the owner's controls "
               "and pending inputs. If no task is active, check the oldest completed Work Intake order "
               "not already recorded; admit only its approved work. Take one order per turn (order_step.py "
               "prepare, then finish, as your notes say) and then end the turn; the monitor wakes you for the next. "
               "Otherwise continue eligible assigned work. "
               "If no authorized work is underway and there is no actionable next step, "
               "record what would let work resume and turn Run off before ending. The objective may stay open. "
               "With no admitted task, waiting for the next Intake order is that ordinary rest (objectives.py "
               "pause); set a task to waiting only for a specific dependency it needs. "
               "The monitor wakes you again when new work arrives. "
               "This wake supplies no order contents and does not grant authorization."),
    'intake': ("Monitor wake: inbox item {item} is waiting with no complete work order. In ONE message read "
               "inbox/{item}/intake-page.md and current-objectives.json; in it the owner's stop is "
               "run.owner_hold: if it is true or unreadable, end your turn without acting. run.enabled false with "
               "no owner hold and "
               "set_by role:worker is the Worker resting between orders, not a stop for you: decide the item. "
               "The page is the whole message and every text attachment; its screen findings and screen summary "
               "(NO-SCREEN-FINDINGS, SCREEN-FINDINGS or NOT-A-SHIPMENT-SHAPE) say only what a script saw, so judge "
               "traps from the full page yourself. Open an original file only where the page says a "
               "part was cut or is not text, or when there is no page. In ONE message write the slip copy, any "
               "review-pile note and order.md last, using the order skeleton in your notes; never read an "
               "earlier order and do not re-read what you wrote. If Work requested is Yes and your notes enroll "
               "the order notice, then call peer_send. End your turn with one line. If the notice is refused, "
               "keep the order; the monitor offers it to the Worker. This message carries no new instruction and no item content."),
}


WATCHED = ('worker', 'intake')


def wake_text(o: Observation) -> str:
    """The fixed wake, plus item numbers only (never content) when the monitor parked older ones."""
    extra = ''
    if o.timer_draining:
        extra += (" The owner's run timer has reached its deadline: finish or checkpoint the current task; "
                  'do not admit a new order. Run turns off when the task is closed, waiting or paused.')
    if o.task_waiting:
        extra += (' The current task is waiting on a dependency and a complete order is waiting: you may set the '
                  'waiting task aside with objectives.py park and admit the order, then bring it back with '
                  'objectives.py resume-parked once its dependency is met.')
    if o.passed_over:
        extra += (f" Pass over {'items' if o.role == 'intake' else 'orders'} {', '.join(o.passed_over)}: the "
                  'monitor parked them after repeated wakes (see review-pile) and retries them when something '
                  'about them changes.')
    base, closing = WAKE_TEXTS[o.role].rsplit(' This ', 1)
    if o.role == 'intake':
        # Only a captured inbox folder number (digits) is named; never item content.
        item = o.trigger_id if isinstance(o.trigger_id, str) and re.fullmatch(r'[0-9]{6,}', o.trigger_id) else None
        base = (base.format(item=item) if item else
                base.replace('inbox item {item} is', 'an inbox item is')
                .replace('inbox/{item}/', "the oldest waiting item's inbox/N/"))
    return f'{base}{extra} This {closing}'


# --- small helpers -------------------------------------------------------------------------------

def dir_state(root: Path) -> Path:
    return local_directory(root / STATE_DIR, create=True)


class MonitorBusy(RuntimeError):
    pass


@contextmanager
def process_guard(directory: Path, name: str, *, existing_only: bool = False):
    """An OS-released lock on one stable inode; never unlink or replace the guard file."""
    path = directory / name
    if is_redirected(path) or (path.exists() and path.stat().st_nlink != 1):
        raise ValueError('invalid monitor guard path')
    uri = path.absolute().as_uri() + ('?mode=rw' if existing_only else '?mode=rwc')
    db = sqlite3.connect(uri, uri=True, timeout=0)
    try:
        try:
            db.execute('BEGIN IMMEDIATE')
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise MonitorBusy(name) from exc
            raise
        yield
    finally:
        db.close()


def guard_held(directory: Path, name: str) -> bool:
    if not (directory / name).exists():
        return False
    try:
        with process_guard(directory, name, existing_only=True):
            return False
    except MonitorBusy:
        return True


def read_json(path: Path, default):
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError):
        return default


def read_wake_state(path: Path) -> dict:
    try:
        state = json.loads(path.read_bytes())
    except FileNotFoundError:
        return {'receipts': {}}
    except (OSError, ValueError) as exc:
        raise ValueError('wake state is unreadable; refusing to submit') from exc
    if (not isinstance(state, dict) or not isinstance(state.get('receipts'), dict)
            or any(not isinstance(receipt, dict) for receipt in state['receipts'].values())):
        raise ValueError('wake state has an invalid shape; refusing to submit')
    return state


def alive(pid) -> bool:
    """Legacy PID metadata is only a conservative migration guard, not a kill authorization."""
    if type(pid) is not int or pid <= 0:
        return False
    import csv
    out = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/FO', 'CSV', '/NH'],
                         capture_output=True, text=True, timeout=5, check=True)
    return any(len(row) > 1 and row[1] == str(pid) for row in csv.reader(out.stdout.splitlines()))


def legacy_owner(directory: Path, *, supervisor: bool) -> bool:
    name, legacy_lock, key = ((SUPERVISOR, SUPERVISOR_LOCK, 'supervisor_pid') if supervisor
                              else (CHILD, LOCK, 'pid'))
    record = read_json(directory / name, {})
    if record.get('guarded') is True:
        return False
    claim = read_json(directory / legacy_lock, {})
    return alive(claim.get('pid') or record.get(key))


def role_binding(root: Path, role: str) -> dict | None:
    entry = (read_json(root / 'role-bindings.json', {}).get('roles') or {}).get(role)
    return entry if isinstance(entry, dict) and entry.get('session_id') else None


def role_db(root: Path, role: str, home: Path) -> Path:
    """A role in its own profile keeps its own store; the root home serves the default profile."""
    profile = (role_binding(root, role) or {}).get('profile')
    if profile and profile not in ('default', 'local'):
        return home / 'profiles' / profile / 'state.db'
    return home / 'state.db'


def store_rows(db: Path, sql: str, params: tuple = ()) -> list:
    import sqlite3
    try:
        con = sqlite3.connect(db.absolute().as_uri() + '?mode=ro', uri=True, timeout=2)
        try:
            return con.execute(sql, params).fetchall()
        finally:
            con.close()
    except sqlite3.Error as exc:
        raise RuntimeError('native admission store unavailable') from exc


def turn_end(session_id: str, db: Path) -> tuple[str, str | None]:
    rows = store_rows(db, "select admission_id, outcome from session_admissions "
                          "where target_session_id=? and status='terminal' order by seq desc limit 1",
                      (session_id,))
    if not rows:
        return 'none', None
    outcome = (rows[0][1] or '').lower()
    kind = ('completed' if outcome == 'completed' else
            'verified_failure' if outcome in ('failed', 'error') else 'unclassified')
    return kind, rows[0][0]


def last_activity(session_id: str, db: Path) -> float | None:
    rows = store_rows(db, 'select last_activity_at from sessions where id=?', (session_id,))
    return float(rows[0][0]) if rows and rows[0][0] else None


def idle_seconds(session_id: str, db: Path) -> float | None:
    last = last_activity(session_id, db)
    return max(0.0, time.time() - last) if last is not None else None


def tool_items(session_id: str, db: Path) -> int | None:
    rows = store_rows(db, "select count(*) from messages where session_id=? and role='tool'", (session_id,))
    return int(rows[0][0]) if rows else None


def wake_finished(admission_id, db: Path) -> bool:
    """Read the exact persisted wake; retained for inspection of pre-upgrade receipts."""
    if not admission_id:
        return False
    rows = store_rows(db, 'select status from session_admissions where admission_id=? limit 1', (admission_id,))
    return bool(rows) and rows[0][0] == 'terminal'


def receipt_key(role, turn_id, trigger_id, work_id=None):
    """Intake keys on the item, Worker on the order, or on its current task, so repeated wakes for
    the same work (failed or completed turns alike) share one attempt count."""
    if role == 'worker' and trigger_id:
        return f'worker:order:{trigger_id}'
    if role == 'worker' and work_id:
        return f'worker:task:{work_id}'
    key = trigger_id if role == 'intake' else turn_id
    return f'{role}:{key}' if key else None


def observation_key(o):
    return receipt_key(o.role, o.turn_id, o.trigger_id, o.work_id)


def reconcile_wakes(state, role, binding, db) -> bool:
    """Reconcile the original request, never resubmit based on an absent ledger row."""
    changed = False
    for key, receipt in state['receipts'].items():
        if not key.startswith(f'{role}:') or receipt.get('settled'):
            continue
        request, aid = receipt.get('input_id'), receipt.get('admission_id')
        if not (request or aid) or receipt.get('session_id', binding['session_id']) != binding['session_id']:
            continue
        if receipt.get('prepared') is True:
            receipt.update(settled=True, delivery_unknown=False, native_status='not-submitted')
            changed = True
            continue
        rows = store_rows(db, 'select admission_id, status, outcome, generation from session_admissions '
                          'where target_session_id=? and ' + ('request_id=?' if request else 'admission_id=?'),
                          (binding['session_id'], request or aid))
        if len(rows) != 1:
            continue
        admission, status, outcome, generation = rows[0]
        if aid and aid != admission:
            continue  # an accepted native admission ID must not be rebound to a different turn
        # Only a claimed native execution or its settled generation proves a start.
        started = status in ('started', 'terminal') and type(generation) is int and generation > 0
        refused = status == 'terminal' and outcome == 'rejected' and generation is None
        counted = receipt.get('counted', not request and receipt.get('started', False))
        updated = dict(receipt, admission_id=admission)
        if (started or refused) and not counted:
            updated.update(attempts=receipt.get('attempts', 0) + 1, counted=True)
        if status in ('queued', 'started', 'terminal'):
            updated.update(delivery_unknown=False, started=bool(started), native_status=status,
                           settled=status == 'terminal', native_outcome=outcome)
            if status == 'terminal' and not receipt.get('settled_at'):
                updated['settled_at'] = time.time()
        if updated != receipt:
            receipt.update(updated)
            changed = True
    return changed


def uncertain_attention(state: dict, role: str, binding: dict | None) -> list[dict]:
    return [{'identity': key, 'issue': 'native wake is unresolved; inspect its original request before retry'}
            for key, receipt in state['receipts'].items() if key.startswith(f'{role}:')
            and receipt.get('delivery_unknown') is True and not receipt.get('settled')
            and not retired_wake(receipt, binding) and type(receipt.get('at')) in (int, float)
            and time.time() - receipt['at'] >= UNKNOWN_GRACE_SECONDS]


COMPANIONS = ('director', 'continuity')
# A notice refused before admission (no resume, no gateway, a gateway refusal) is retried a few
# times, spaced out. One whose outcome is uncertain or accepted is never sent again.
NOTICE_TRIES, NOTICE_RETRY_SECONDS = 3, 120
PRE_ADMISSION_REASONS = ('submit refused', 'no gateway')  # pre-upgrade 'unavailable' entries


def notice_text(role, identity):
    return (f'Monitor notice: wake limit reached for {role} ({identity}). The monitor will not wake it again '
            'for this identity. Run monitor.py --status for the record. This notice carries no item content '
            'and grants no authorization.')


STALL_TEXTS = {
    'approval': 'an approval prompt is open',
    'hung': 'its running turn shows no activity',
    'interrupted': 'its last turn was interrupted or is unresolved',
    'drift': 'its tool use passed the drift threshold',
}


def stall_text(role, kind):
    return (f'Monitor notice: {role} needs a look: {STALL_TEXTS[kind]} and there has been no progress past '
            'the attention threshold. The monitor does not answer approvals, interrupt turns or resume them. '
            'Run monitor.py --status for the record. This notice carries no item content and grants no '
            'authorization.')


def notice_due(entry, now: float) -> bool:
    """A notice refused before admission may be tried again once its spacing has passed."""
    if not isinstance(entry, dict):
        return False
    legacy = (entry.get('state') == 'unavailable' and 'tries' not in entry
              and str(entry.get('reason', '')).startswith(PRE_ADMISSION_REASONS))
    return ((entry.get('state') == 'refused' or legacy) and entry.get('tries', 1) < NOTICE_TRIES
            and now >= entry.get('retry_at', 0))


def notices_quiet(notified, now: float) -> bool:
    """True once every companion notice is settled or waiting out its retry spacing.

    An uncertain notice is not quiet: it is never resent, but it stays under `attention`.
    """
    return isinstance(notified, dict) and bool(notified) and not any(
        notice_due(entry, now) or (isinstance(entry, dict) and entry.get('state') == 'unknown')
        for entry in notified.values())


def notice_attention(root: Path, state: dict, role: str, write_notes: bool) -> list[dict]:
    """Uncertain companion notices for this role, each with one model-free review-pile note."""
    found = []
    for identity, receipt in state['receipts'].items():
        if not identity.startswith(f'{role}:'):
            continue
        for target, entry in (receipt.get('notified') or {}).items():
            if not isinstance(entry, dict) or entry.get('state') != 'unknown':
                continue
            item = {'identity': identity, 'target': target, 'input_id': entry.get('input_id'),
                    'issue': 'notice delivery uncertain; not resent'}
            if write_notes:
                safe = re.sub(r'[^A-Za-z0-9_.-]', '-', identity)
                name = f'monitor-notice-{safe}-{target}.md'
                item['note'] = f'review-pile/{name}'
                write_review_note(root, name, f'# Monitor notice delivery uncertain\n\nRole: {role}\n'
                                  f'Notice identity: {identity}\nCompanion: {target}\n'
                                  f"Request id: {entry.get('input_id')}\n\n"
                                  'The monitor tried to tell this companion that a role is stuck (wake limit '
                                  'reached or no progress), but cannot prove the notice arrived. It was not '
                                  'resent, so it cannot be delivered twice. Check monitor.py --status and the '
                                  'companion chat.\n')
            found.append(item)
    return found


def write_review_note(root: Path, name: str, text: str) -> str | None:
    """One model-free review-pile note, created once and never rewritten. No item content."""
    note = root / 'review-pile' / name
    try:
        local_directory(note.parent, create=True)  # refuses a redirected review pile (ValueError)
        with suppress(FileExistsError), note.open('x', encoding='utf-8') as stream:
            stream.write(text)
        return f'review-pile/{name}' if note.is_file() and not is_redirected(note) else None
    except (OSError, ValueError):
        return None  # the caller records note_failed; a missing note never stops the monitor


# --- parking: one stuck item never stalls the desk ------------------------------------------------
# After the wake limit and the companion notice, the item, order or task is parked in state.json with
# a fingerprint of what could change it. Its wakes stop and the next waiting item is offered. It is
# retried, with a fresh count, only when that fingerprint changes: its work order is written or
# edited, the Worker's record of the task changes, or the owner applies a STOP or start.

def owner_marker(root: Path):
    """The owner ledger's applied STOP/start inputs, or None while it cannot be read."""
    try:
        ledger = owner_controls.read_ledger(root, owner_controls.default_ledger_dir(root))
    except ValueError:
        return None
    applied = (ledger or {}).get('applied') or []
    return [len(applied), applied[-1].get('applied_at') if applied and isinstance(applied[-1], dict) else None]


def park_fingerprint(root: Path, desk: dict, identity: str) -> str | None:
    """None means unproven: a read that fails for any reason never releases a parked item."""
    marker = owner_marker(root)
    if marker is None or not isinstance(desk, dict) or desk.get('schema') != 'ethos.current-objectives.v1':
        return None
    parts = identity.split(':')
    subject = None
    if parts[-1].isdigit() and (parts[0] == 'intake' or parts[1:2] == ['order']):
        try:
            info = (root / 'work-orders' / parts[-1] / 'order.md').stat()
            subject = [info.st_size, info.st_mtime_ns]
        except FileNotFoundError:
            subject = None  # no order yet is a real state; one appearing is a change
        except OSError:
            return None
    elif parts[1:2] == ['task']:
        task = desk.get('current_task')
        if isinstance(task, dict) and task.get('id') == parts[-1]:
            subject = [task.get(field) for field in ('state', 'order', 'checkpoint', 'dependencies')]
    return hashlib.sha256(json.dumps([marker, subject], sort_keys=True).encode()).hexdigest()


def is_parked(state: dict, identity: str | None) -> bool:
    return bool(identity) and bool((state['receipts'].get(identity) or {}).get('parked'))


def parked_orders(state: dict) -> set[str]:
    return {key.rsplit(':', 1)[1] for key in state['receipts']
            if key.startswith('worker:order:') and is_parked(state, key)}


def release_parked(root: Path, state: dict, role: str) -> list[str]:
    """Give a parked identity a fresh wake count once something about it has changed."""
    desk = read_json(root / 'current-objectives.json', {})
    released = []
    for identity, receipt in list(state['receipts'].items()):
        parked = receipt.get('parked')
        if not identity.startswith(f'{role}:') or not isinstance(parked, dict):
            continue
        now = park_fingerprint(root, desk, identity)
        if now is not None and now != parked.get('fingerprint'):
            state['receipts'][identity] = {'attempts': 0, 'parks': receipt.get('parks', 1),
                                           'released': {'at': time.time(), 'parked_at': parked.get('at'),
                                                        'attempts_before': receipt.get('attempts', 0)}}
            released.append(identity)
    return released


def park_exhausted(root: Path, state: dict, path: Path, directory: Path, role: str, identity: str | None):
    """Park an identity whose wake limit is spent and whose companions have been told (or tried)."""
    receipt = state['receipts'].get(identity) if identity else None
    if (not isinstance(receipt, dict) or receipt.get('parked') or receipt.get('attempts', 0) < WAKE_ATTEMPTS
            or not receipt.get('notified') or not controls_open(root, directory)):
        return None
    desk = read_json(root / 'current-objectives.json', {})
    fingerprint = park_fingerprint(root, desk, identity)
    if fingerprint is None:
        return None
    parks = receipt.get('parks', 0) + 1
    is_task = ':task:' in identity
    moving_on = ('The Worker stays on this task; the monitor will not wake it again for it.' if is_task else
                 'The monitor has moved on to the next waiting item or order.')
    changes = ("the Worker's record of the task changes (a checkpoint, state, order or dependency)" if is_task
               else "the item's work order is written or edited")
    safe = re.sub(r'[^A-Za-z0-9_.-]', '-', identity)
    note = write_review_note(root, f'monitor-parked-{safe}-{parks}.md',
                             f'# Monitor parked a stuck {"task" if is_task else "item"}\n\nRole: {role}\n'
                             f'Identity: {identity}\nWakes counted: {receipt.get("attempts")}\n'
                             f'Parked at: {time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}\n\n'
                             'The monitor reached its wake limit for this identity and told the Director and '
                             f'Continuity. {moving_on} It is retried, with a fresh count, only when {changes}, '
                             'or the owner stops or starts the desk. This note carries no item content. '
                             'Check monitor.py --status and the role chat.\n')
    receipt.update(parked={'at': time.time(), 'fingerprint': fingerprint, 'note': note}, parks=parks)
    if note is None:
        receipt['parked']['note_failed'] = True
    write_json(path, state, replace=True)
    return {'identity': identity, 'note': note, **({'note_failed': True} if note is None else {})}


def refuse_notice(entry: dict, reason: str, now: float) -> None:
    tries = entry.get('tries', 1)
    if tries >= NOTICE_TRIES:
        entry.update(state='unavailable', reason=f'{reason}; gave up after {tries} tries')
    else:
        entry.update(state='refused', reason=reason, retry_at=now + NOTICE_RETRY_SECONDS)


def reconcile_notices(state, root, home) -> bool:
    """Settle companion notices from the original request id; never resubmit one."""
    changed = False
    for receipt in state['receipts'].values():
        for target, entry in (receipt.get('notified') or {}).items():
            if isinstance(entry, dict) and entry.get('state') == 'prepared':
                # Interrupted before any RPC (the 'submitting' marker was never written): provably unsent.
                refuse_notice(entry, 'interrupted before submit', time.time())
                changed = True
                continue
            if not isinstance(entry, dict) or entry.get('state') not in ('sending', 'submitting', 'sent', 'unknown'):
                continue
            binding = role_binding(root, target)
            if not entry.get('input_id') or not binding or entry.get('session_id') != binding['session_id']:
                continue
            try:
                rows = store_rows(role_db(root, target, home), 'select admission_id, status, outcome, generation '
                                  'from session_admissions where target_session_id=? and request_id=?',
                                  (binding['session_id'], entry['input_id']))
            except RuntimeError:
                continue
            if len(rows) != 1:
                if entry['state'] in ('sending', 'submitting'):
                    entry['state'], changed = 'unknown', True
                continue
            admission, status, outcome, generation = rows[0]
            started = status in ('started', 'terminal') and type(generation) is int and generation > 0
            if status == 'terminal' and outcome == 'rejected' and generation is None:
                entry['admission_id'] = admission
                refuse_notice(entry, 'native admission rejected', time.time())  # known refusal: retryable
                changed = True
                continue
            new = 'started' if started else 'sent' if status in ('queued', 'started', 'terminal') else entry['state']
            if (new, admission) != (entry['state'], entry.get('admission_id')):
                entry.update(state=new, admission_id=admission)
                changed = True
    return changed


def run_open(run) -> bool:
    """Run on, or a role's idle pause; never an owner hold or an unknown state."""
    return (isinstance(run, dict) and run.get('owner_hold') is False
            and (run.get('enabled') is True or objectives.idle_pause(run)))


def control_file_waiting(directory: Path) -> bool:
    # Conservatively defer a new admission until the monitor verifies any just-published
    # control. No filename, text, or unchecked signature can release a hold.
    folder = directory / owner_controls.CONTROLS_DIR
    try:
        if is_redirected(folder):
            return True
        return any(re.fullmatch(r'[0-9]{1,20}\.json', p.name) for p in folder.iterdir())
    except FileNotFoundError:
        return False
    except OSError:
        return True


def controls_open(root: Path, directory: Path, ledger_dir: Path | None = None) -> bool:
    """Closed if the desk record or the owner's external ledger says stopped; a desk hand-edit cannot open it."""
    desk = read_json(root / 'current-objectives.json', {})
    run = desk.get('run') if isinstance(desk, dict) else None
    return (run_open(run) and not (directory / STOP).exists()
            and not control_file_waiting(directory) and not owner_controls.ledger_stopped(root, ledger_dir))


async def notify_companions(root, role, identity, receipt, state, path, directory, gw, gateway_for,
                            home: Path | None = None, text: str | None = None) -> list:
    """Send one fixed notice to each companion, recording each receipt before it can cross the gateway.

    Hermes admits a submit only for a session this connection has resumed, so each companion is
    resumed first. A failure before admission is retried on a later cycle (NOTICE_TRIES in all);
    an uncertain or accepted notice is never sent again.
    """
    if not controls_open(root, directory):
        return []
    notices = receipt.setdefault('notified', {})
    now = time.time()
    plan = []
    for target in COMPANIONS:
        entry = notices.get(target)
        if entry is not None and not notice_due(entry, now):
            continue
        tries = entry.get('tries', 1) if isinstance(entry, dict) else 0
        if isinstance(entry, dict) and entry.get('input_id'):
            # Resend only once the store shows the refused request never arrived.
            if home is None:
                continue
            try:
                arrived = store_rows(role_db(root, target, home), 'select status, outcome, generation '
                                     'from session_admissions where request_id=?', (entry['input_id'],))
            except RuntimeError:
                continue
            if any(not (status == 'terminal' and outcome == 'rejected' and generation is None)
                   for status, outcome, generation in arrived):
                entry['state'] = 'unknown'  # it did arrive: reconcile it, never resend
                continue
        binding = role_binding(root, target)
        if not binding:
            notices[target] = dict(entry or {}, tries=tries + 1)
            refuse_notice(notices[target], 'no enrolled role binding', now)
            continue
        # 'prepared' = recorded but provably not yet handed to any RPC; see 'submitting' below.
        notices[target] = {'state': 'prepared', 'input_id': str(uuid.uuid4()), 'session_id': binding['session_id'],
                           'at': now, 'tries': tries + 1}
        plan.append((target, binding))
    write_json(path, state, replace=True)  # all notice receipts land before any request is sent
    for target, binding in plan:
        entry = notices[target]
        if not controls_open(root, directory) or role_binding(root, target) != binding:
            refuse_notice(entry, 'owner controls or target changed before send', now)
            write_json(path, state, replace=True)
            continue
        profile = binding.get('profile')
        tgt = gw
        if profile != (role_binding(root, role) or {}).get('profile'):
            try:
                tgt = await gateway_for(profile) if gateway_for else None
            except Exception:
                tgt = None
        if tgt is None:
            refuse_notice(entry, 'no gateway for the companion profile', now)
            write_json(path, state, replace=True)
            continue
        try:  # nothing has been submitted yet: any failure here is a refusal before admission
            info, error = await tgt.rpc('session.resume', session_id=binding['session_id'], omit_messages=True)
        except Exception:
            info, error = None, 'transport lost during resume'
        if error is not None or not isinstance(info, dict) or info.get('session_id') != binding['session_id']:
            detail = error.get('message', 'error') if isinstance(error, dict) else error or 'unexpected reply'
            refuse_notice(entry, f'resume refused: {detail}', now)
            write_json(path, state, replace=True)
            continue
        # Recheck the owner controls (desk record, STOP flag and external ledger) and the target after
        # the resume returns, immediately before the submit. Remaining limit: Hermes has no
        # conditional submit, so a STOP landing between this check and the gateway admitting the
        # request cannot be prevented here; the notice carries no instruction and grants nothing.
        if not controls_open(root, directory) or role_binding(root, target) != binding:
            refuse_notice(entry, 'owner controls or target changed before send', now)
            write_json(path, state, replace=True)
            continue
        entry['state'] = 'submitting'  # from here on the request may cross: never resent if unproven
        write_json(path, state, replace=True)
        try:
            result, error = await tgt.rpc('prompt.submit', session_id=binding['session_id'],
                                          text=text or notice_text(role, identity), input_id=entry['input_id'])
            aid = result.get('admission_id') if isinstance(result, dict) else None
            if isinstance(aid, str) and aid and error is None:
                entry.update(state='sent', admission_id=aid)
            elif isinstance(error, dict):  # the gateway answered with a refusal: nothing was admitted
                refuse_notice(entry, f"submit refused: {error.get('message', 'error')}", now)
            else:
                entry['state'] = 'unknown'  # no verified receipt: reconcile, never resend
        except Exception:  # transport lost mid-send: the request may have crossed
            entry['state'] = 'unknown'
        write_json(path, state, replace=True)
    return [dict(entry, target=target) for target, entry in notices.items()]


def retired_wake(receipt, binding) -> bool:
    """An unsettled wake addressed to a session that is no longer the role's enrolled one.

    reconcile_wakes never reads it (it reads only the bound session), so it can never settle. It
    is not resent (the new session never received it) and it no longer blocks the role's wakes. A
    receipt with no recorded session is treated as the current session's, as reconcile_wakes does.
    """
    session = receipt.get('session_id')
    return (isinstance(binding, dict) and isinstance(session, str) and session != binding.get('session_id')
            and not receipt.get('settled'))


def unsettled_wakes(state, role, binding=None):
    return (r for key, r in state['receipts'].items() if key.startswith(f'{role}:') and not r.get('settled')
            and not retired_wake(r, binding) and (r.get('input_id') or r.get('admission_id')
                                                 or r.get('delivery_unknown')))


def outstanding_wakes(state, role, binding=None):
    """Unsettled wakes for the role's current session block every further wake."""
    return any(unsettled_wakes(state, role, binding))


def retired_attention(state, role, binding) -> list[dict]:
    """Wakes left unresolved on a session the role no longer uses: visible, never resent."""
    return [{'identity': key, 'session_id': r.get('session_id'), 'input_id': r.get('input_id'),
             'issue': 'wake to a session no longer enrolled for this role; unresolved, not resent, not blocking'}
            for key, r in state['receipts'].items() if key.startswith(f'{role}:') and retired_wake(r, binding)
            and (r.get('input_id') or r.get('admission_id') or r.get('delivery_unknown'))]


def task_progress(task) -> str | None:
    """Fingerprint of a task's material progress: state, order, dependencies and evidence.

    A checkpoint alone is deliberately left out: a turn that only rewrites its next step is the
    loop the wake limit exists to bound.
    """
    if not isinstance(task, dict) or not isinstance(task.get('id'), str):
        return None
    parts = [task.get(field) for field in ('state', 'order', 'dependencies', 'evidence')]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def reset_on_progress(root: Path, state: dict) -> str | None:
    """Restart a Worker task's wake count once its record shows material progress since the last wake.

    Only a settled, unparked, un-notified receipt is reset; an in-flight or uncertain wake, an
    exhausted one awaiting its park, and a parked one (released by release_parked) are left alone.
    """
    desk = read_json(root / 'current-objectives.json', {})
    task = desk.get('current_task') if isinstance(desk, dict) and desk.get('schema') == 'ethos.current-objectives.v1' else None
    progress = task_progress(task)
    if progress is None:
        return None
    key = f"worker:task:{task['id']}"
    receipt = state['receipts'].get(key)
    if (not isinstance(receipt, dict) or not receipt.get('attempts') or not receipt.get('settled')
            or receipt.get('parked') or receipt.get('notified') or receipt.get('task_progress') in (None, progress)):
        return None
    receipt.update(attempts=0, task_progress=progress, progress_reset={
        'at': time.time(), 'attempts_before': receipt['attempts'],
        'count': (receipt.get('progress_reset') or {}).get('count', 0) + 1})
    return key


def worker_continuation(binding, desk, task, trigger):
    # An objective revision is not a continuation: STOP, Pause and Run also change it.
    scope = [binding.get('profile'), binding.get('route'), desk.get('standing_objective'), desk.get('mode'),
             task.get('id'), task.get('order'), trigger, task.get('checkpoint')]
    return hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()


def quiet_worker_recovery(state, binding, db, admission, input_seq, continuation):
    """Return the original recovery key only for one exact, clean native turn with no new input."""
    if not admission or input_seq is None or continuation is None:
        return None
    candidates = [(key, receipt) for key, receipt in state['receipts'].items()
                  if key.startswith('worker:') and receipt.get('session_id') == binding['session_id']
                  and receipt.get('admission_id') == admission and receipt.get('input_id')
                  and receipt.get('settled') is True and receipt.get('native_outcome') == 'completed'
                  and receipt.get('worker_continuation') == continuation
                  and type(receipt.get('native_input_seq')) is int]
    if len(candidates) != 1:
        return None
    key, receipt = candidates[0]
    baseline = receipt['native_input_seq']
    # The per-session high water must be this recovery. Exclude any other native input that
    # arrived after the pre-submit observation, even if it ran/was steered without remaining queued.
    return key if store_rows(db, """select 1 from session_admissions as wake
        where wake.target_session_id=? and wake.admission_id=? and wake.request_id=?
          and wake.status='terminal' and wake.outcome='completed' and wake.generation > 0
          and wake.seq=? and wake.seq > ? and not exists (
            select 1 from session_admissions as other where other.target_session_id=wake.target_session_id
            and other.seq > ? and other.seq <> wake.seq)""",
        (binding['session_id'], admission, receipt['input_id'], input_seq, baseline, baseline)) else None


def ingested_drop_names(root: Path) -> set[str]:
    """Drop names the spool has already recorded, from the live, archived or no-work item."""
    recorded = set()
    for parent in ('inbox', 'originals', 'no-work'):
        for source in (root / parent).glob('*/source.json'):
            try:
                value = json.loads(source.read_bytes()).get('source_id')
            except (OSError, ValueError):
                continue
            if isinstance(value, str):
                recorded.add(value)
    return recorded


def ingest_backlog(root: Path, stale_seconds: float = 60.0) -> int:
    """Published drops still waiting to be ingested; a healthy spool clears these within seconds.

    A drop the spool has recorded (live item or archived item) is consumed, not backlog - the spool
    leaves the published directory in place, so the record is what distinguishes the two.
    """
    drop = root / 'desk-drop'
    if not drop.is_dir():
        return 0
    recorded = ingested_drop_names(root)
    now = time.time()
    total = 0
    for item in drop.glob('*.ready'):
        try:
            if item.name in recorded:
                continue
            if item.is_dir() and now - item.stat().st_mtime >= stale_seconds:
                total += 1
        except OSError:
            continue
    return total


SPOOL_HELD_ATTENTION_SECONDS = 300
SPOOL_FRESH_SECONDS = 60  # the watcher rewrites its held list every 2 s pass
SET_ASIDE_ATTENTION_SECONDS = 86400  # a crash-left temp file moved aside is shown for a day (the archive keeps it)


def spool_attention(root: Path, now: float | None = None) -> list[dict]:
    """Inbox spool problems nobody would otherwise see; reported, never acted on.

    A watcher that is not running captures and archives nothing, and its stdout is read by no one.
    An item the archive has held for SPOOL_HELD_ATTENTION_SECONDS stalls every later item behind it
    (PUB-01); the barrier is not skipped, the item and its reason are shown instead. Any failure here,
    the inbox import included, becomes an attention line: it never ends the monitor's watch.
    """
    try:
        return _spool_attention(root, time.time() if now is None else now)
    except Exception as exc:
        return [{'issue': f'inbox spool state unreadable ({type(exc).__name__}: {exc})'}]


def _spool_attention(root: Path, now: float) -> list[dict]:
    import inbox
    found = []
    record, updated = None, None
    for attempt in (1, 2):  # the watcher replaces the list every pass; a replace in progress is retried once
        try:
            record = json.loads((root / inbox.HELD_RECORD).read_bytes())
            updated = record.get('updated')
        except FileNotFoundError:
            pass
        except PermissionError as exc:
            if attempt == 1:
                time.sleep(0.05)
                continue
            found.append({'issue': f'inbox held list unreadable ({type(exc).__name__})'})
        except (OSError, ValueError, AttributeError) as exc:
            found.append({'issue': f'inbox held list unreadable ({type(exc).__name__})'})
        break
    fresh = type(updated) in (int, float) and now - updated < SPOOL_FRESH_SECONDS
    if not fresh:  # the watcher writes the list every pass; only a stale list costs a lock probe
        try:
            live = inbox.watcher_state(root)['live']
        except Exception as exc:  # unknown is reported as such; it must not fail the monitor cycle
            found.append({'issue': f'inbox watcher state unreadable ({type(exc).__name__})'})
        else:
            if not live:
                found.append({'issue': 'inbox watcher is not running: new mail and desk drops are not captured, '
                                       'and completed orders are not archived; restart it with setup/start.py '
                                       'unless the owner stopped the desk'})
            elif type(updated) in (int, float) and now - updated >= SPOOL_HELD_ATTENTION_SECONDS:
                found.append({'issue': 'inbox watcher is running but has not finished a scan recently',
                              'minutes_since_scan': int((now - updated) // 60)})
    rows = record.get('held') if isinstance(record, dict) else None
    for row in rows if isinstance(rows, list) else []:
        since = row.get('since') if isinstance(row, dict) else None
        if type(since) in (int, float) and now - since >= SPOOL_HELD_ATTENTION_SECONDS:
            found.append({'issue': 'inbox item not archived; later items wait behind it (PUB-01)',
                          'item': row.get('number'), 'reason': row.get('reason'),
                          'held_minutes': int((now - since) // 60)})
    aside = record.get('set_aside') if isinstance(record, dict) else None
    for row in aside if isinstance(aside, list) else []:
        at = row.get('at') if isinstance(row, dict) else None
        if type(at) in (int, float) and now - at < SET_ASIDE_ATTENTION_SECONDS:
            found.append({'issue': 'a write left unfinished in a complete order was moved aside and the item archived '
                                   'without it; check that the order still has every work document',
                          'item': row.get('number'), 'moved_to': row.get('moved_to')})
    pages = record.get('no_intake_page') if isinstance(record, dict) else None
    for row in pages if isinstance(pages, list) else []:
        at = row.get('at') if isinstance(row, dict) else None
        if type(at) in (int, float) and now - at < SET_ASIDE_ATTENTION_SECONDS:
            found.append({'issue': 'an inbox item was captured without its Intake page (too large, too slow or '
                                   'failed to build); Intake reads the original files for it, so check its order',
                          'item': row.get('number'), 'reason': row.get('reason')})
    return found


def inbox_waiting(root: Path) -> list[str]:
    """Numbers of captured inbox items whose work order is not complete yet (publication.inbox_waiting).

    One rule for the monitor's Intake wake and Intake's write guard, which allows numbered writes
    only for the first eligible item (publication.current_item: not parked, and no older item
    complete but still unarchived, frozen PUB-01).
    """
    return publication.inbox_waiting(root)


HOLD_PREFIXES = ('held:', 'unbound')


def worker_order_scan(root: Path, desk: dict, parked=frozenset()) -> tuple[str | None, list[dict]]:
    """The oldest archived Intake order that asks for work, plus flags for orders it had to skip.

    The header signals work availability, not authorization. Nothing unreadable is dropped silently.
    Orders already recorded as closed, parked or current are not offered; an order number in
    `parked` (the monitor parked it after its wake limit) is passed over and flagged.
    ECH-6: the package is recomputed against its archive manifest (publication.admission_hold). A
    changed, unbound (legacy), incomplete or "No" order in originals/ is flagged with a stable hold
    text (`hold: true`) and not offered; the Worker's task admission applies the same check.
    The scan covers every archived order, so flags after the first ready order are reported too;
    the first ready order is still the one offered. A missing, linked, unreadable or mismatched
    source.json is a hold (publication.source_hold).
    """
    originals = root / 'originals'
    orders = root / 'work-orders'
    flags: list[dict] = []
    first = None
    if not originals.is_dir() or not orders.is_dir() or is_redirected(originals) or is_redirected(orders):
        return None, flags
    recorded = [*(desk.get('closed_tasks') or []), *(desk.get('parked_tasks') or []), desk.get('current_task')]
    closed = {canonical_order(entry['order'], root) for entry in recorded
              if isinstance(entry, dict) and isinstance(entry.get('order'), str)}
    numbers = (p.name for p in originals.iterdir() if re.fullmatch(r'[0-9]{6,}', p.name)
               and p.is_dir() and not is_redirected(p))
    for number in sorted(numbers, key=lambda n: (int(n), n)):
        relative = f'work-orders/{number}/order.md'
        if relative in closed:
            continue
        manifest = originals / number / 'source.json'
        order = root / relative
        try:
            if (is_redirected(order.parent) or is_redirected(order)
                    or order.exists() and (not order.is_file() or order.stat().st_nlink != 1)):
                flags.append({'number': number, 'hold': True,
                              'reason': f'{publication.HOLD_CHANGED} (a package entry is missing, linked or unreadable)'})
                continue
            # source.json, package, completeness and header: the same check as task admission
            hold, _ = publication.admission_hold(root, number)
            if hold:
                flags.append({'number': number, 'reason': hold,
                              **({'hold': True} if hold.startswith(HOLD_PREFIXES) else {}),
                              **({'operator_step': f'after reading the changed paths: python -B inbox.py --root '
                                                   f'DESK rebind {number}'}
                                 if hold.startswith(publication.HOLD_CHANGED) else {})})
            elif order_predates_capture(order, manifest):
                flags.append({'number': number, 'reason': 'order was written before its item was captured'})
            elif number in parked:
                flags.append({'number': number, 'reason': 'parked by the monitor after repeated wakes',
                              'parked': True})
            elif first is None:
                first = number  # offered; later ready orders simply wait their turn
        except OSError:
            flags.append({'number': number, 'reason': 'order could not be read'})
            continue
    return first, flags


# --- gateway client ------------------------------------------------------------------------------

class Gateway:
    def __init__(self, ws):
        self.ws, self._id = ws, 0
        self.transport_failed = False

    @classmethod
    async def open(cls, profile: str | None = None):
        from websockets.asyncio.client import connect
        command = [HERMES, *(('-p', profile) if profile else ()), 'gateway', 'attach', '--json']
        ticket = await asyncio.to_thread(lambda: json.loads(subprocess.run(
            command, check=True, capture_output=True, encoding='utf-8', timeout=30).stdout))
        return cls(await connect(ticket['url'], subprotocols=ticket['protocols'], open_timeout=15, close_timeout=2))

    async def close(self):
        await self.ws.close()

    async def rpc(self, method, timeout: float = 30.0, **params):
        """Bound the whole exchange, even if the gateway keeps producing unrelated frames."""
        from websockets.exceptions import ConnectionClosed
        self._id += 1
        rid = self._id
        try:
            async with asyncio.timeout(timeout):
                await self.ws.send(json.dumps({'jsonrpc': '2.0', 'id': rid, 'method': method, 'params': params}))
                while True:
                    msg = json.loads(await self.ws.recv())
                    if not isinstance(msg, dict):
                        raise ValueError('expected one RPC frame')
                    if msg.get('id') == rid:
                        return msg.get('result'), msg.get('error')
        except TimeoutError:
            self.transport_failed = True
            return None, f'no response to {method} within {timeout:g}s'
        except (OSError, ValueError, ConnectionClosed):
            self.transport_failed = True
            return None, f'transport error on {method}'


# --- observe / decide / act ---------------------------------------------------------------------

def approval_state(info: dict) -> bool | None:
    current = info.get('pending_approval')
    legacy = (info.get('prompts'), info.get('open_requests'))
    if current is True or (isinstance(current, dict) and current):
        return True
    if any(isinstance(items, list) and items for items in legacy):
        return True
    if (current is None or current is False) and all(isinstance(items, list) for items in legacy):
        return False
    return None


async def observe(root: Path, role: str, gw: Gateway, home: Path, state: dict) -> Observation:
    binding = role_binding(root, role)
    db = role_db(root, role, home)
    info, error = (await gw.rpc('session.resume', session_id=binding['session_id'], omit_messages=True)
                   if binding else (None, 'no binding'))
    readable = (isinstance(info, dict) and error is None and binding is not None
                and info.get('session_id') == binding['session_id'] and type(info.get('running')) is bool)
    info = info if readable else {}
    pending = info.get('pending')
    open_requests = info.get('open_requests')
    prompts = info.get('prompts')
    running = info.get('running') is True
    unsettled_native = store_rows(
        db, "select admission_id, request_id, status from session_admissions "
        "where target_session_id=? and status in ('unknown','started') limit 2",
        (binding['session_id'],)) if readable else []
    kind, admission = turn_end(binding['session_id'], db) if readable else ('none', None)
    # Read owner controls after the native snapshot. The effect boundary checks them again.
    desk = read_json(root / 'current-objectives.json', {})
    desk = desk if isinstance(desk, dict) and desk.get('schema') == 'ethos.current-objectives.v1' else {}
    run, task = desk.get('run'), desk.get('current_task')
    run = run if isinstance(run, dict) else {}
    task = task if isinstance(task, dict) else {}

    task_waiting = role == 'worker' and task.get('state') == 'waiting'
    paused = objectives.idle_pause(run)
    # Past the owner's run-timer deadline no new item or order is offered; work already taken continues.
    no_new_work = objectives.timer_blocks_new_work(run)
    backlog = 0
    passed_over: tuple[str, ...] = ()
    if role == 'intake':
        waiting = [] if no_new_work else inbox_waiting(root)
        backlog = ingest_backlog(root)
        parked = {number for number in waiting if is_parked(state, f'intake:{number}')}
        # ready[0] is publication.current_item: a later item waits until older completed items are archived
        ready = [] if no_new_work else publication.eligible_items(root, parked)
        passed_over = tuple(number for number in waiting if ready and int(number) < int(ready[0]))
        current_work = bool(ready) or running
        trigger = ready[0] if ready else None
    else:
        trigger = None
        # A task waiting on a dependency does not hold the line: a new complete order is still offered,
        # and the Worker may park the waiting task (objectives.py park) to admit it.
        if not running and (not task or task_waiting) and not no_new_work:
            trigger, flags = worker_order_scan(root, desk, parked_orders(state))
            passed_over = (tuple(f['number'] for f in flags if f.get('parked') and int(f['number']) < int(trigger))
                           if trigger else ())
        current_work = (bool(task) and not task_waiting) or trigger is not None
    waiting_for_owner = task_waiting and trigger is None
    execution = ('active' if running else
                 'waiting_reply' if waiting_for_owner else
                 'deliberate_stop' if run.get('enabled') is False and run.get('owner_hold') else
                 'idle' if readable and not unsettled_native else 'unknown')
    # Worker wakes for its current task (after a failed or a completed turn) are the same work, not a
    # new turn each time, so they share one wake limit; reset_on_progress restarts it on real progress.
    work = task.get('id') if role == 'worker' and isinstance(task.get('id'), str) else None
    key = receipt_key(role, admission, trigger, work)
    receipts = state['receipts'].get(key, {})
    if retired_wake(receipts, binding):
        receipts = {'attempts': receipts.get('attempts', 0)}  # its start belongs to a session no longer bound
    retry_in = 0.0
    attempts = receipts.get('attempts', 0)
    if kind == 'verified_failure' and attempts and receipts.get('settled'):
        base = receipts.get('settled_at') or receipts.get('at') or 0
        delay = min(FAIL_BACKOFF_SECONDS * 2 ** (attempts - 1), FAIL_BACKOFF_MAX)
        retry_in = max(0.0, base + delay - time.time())
    head = None
    pending_known = isinstance(pending, list)
    if pending_known and pending:
        first = pending[0]
        head = (first.get('admission_id') or first.get('identity') or first.get('input_id')
                if isinstance(first, dict) else None)
        pending_known = isinstance(head, str) and bool(head)
    approval = approval_state(info)
    # Native live resume may omit empty request fields. Inspect the current wire shape as
    # well as the legacy lists, only for the lamp; this does not authorize a scheduler action.
    intake_view_approval = None
    if role == 'intake' and readable:
        pending_approval = info.get('pending_approval')
        if (pending_approval or prompts or open_requests):
            intake_view_approval = True
        elif (all(value is None or isinstance(value, list) for value in (prompts, open_requests))
              and pending_approval in (None, False)):
            intake_view_approval = False
    delivery_unknown = outstanding_wakes(state, role, binding)
    tracked_active = False
    if running and len(unsettled_native) == 1 and unsettled_native[0][2] == 'started':
        active_id, request_id, _status = unsettled_native[0]
        outstanding = list(unsettled_wakes(state, role, binding))
        if len(outstanding) == 1:
            wake = outstanding[0]
            tracked_active = (wake.get('session_id') == binding['session_id'] and wake.get('started') is True
                              and wake.get('admission_id') == active_id and wake.get('input_id') == request_id)
    scope = input_seq = quiet_origin = None
    if role == 'worker' and readable:
        scope = worker_continuation(binding, desk, task, trigger)
        input_seq, queued = store_rows(db, "select coalesce(max(seq), 0), max(status='queued') "
                                          "from session_admissions where target_session_id=?",
                                      (binding['session_id'],))[0]
        if queued and head is None:
            pending_known = False  # an older gateway snapshot must not hide a durable queued input
        if (execution == 'idle' and kind == 'completed' and pending_known and head is None
                and approval is False and not delivery_unknown):
            quiet_origin = quiet_worker_recovery(state, binding, db, admission, input_seq, scope)
    return Observation(
        role=role, run=run.get('enabled'), owner_hold=run.get('owner_hold'), current_work=current_work,
        route_verified=readable, execution=execution, pending_head=head,
        approval_open=approval,
        turn_end=kind, turn_id=admission,
        attempts_started_or_refused=receipts.get('attempts', 0),
        delivery_unknown=delivery_unknown, prior_wake_started=bool(receipts.get('started')),
        idle_seconds=idle_seconds(binding['session_id'], db) if readable else None,
        completed_tool_items=tool_items(binding['session_id'], db) if readable else None,
        trigger_id=trigger, pending_known=pending_known, tracked_active=tracked_active,
        already_notified=notices_quiet(receipts.get('notified'), time.time()),
        prior_wake_finished=bool(receipts.get('settled')) if trigger or work else False,
        ingest_backlog=backlog, desk_revision=desk.get('revision'),
        worker_continuation=scope, native_input_seq=input_seq, quiet_recovery_origin=quiet_origin,
        idle_pause=paused, work_id=work, retry_in=retry_in, passed_over=passed_over,
        task_waiting=task_waiting and trigger is not None,
        timer_draining=no_new_work and run.get('enabled') is True,
        intake_view_approval=intake_view_approval,
    )


def new_work_identity(identity: str | None) -> bool:
    """A wake that would take new work: an Intake item or a Worker order (not the current task)."""
    return isinstance(identity, str) and (identity.startswith('intake:') or identity.startswith('worker:order:'))


def settle_run_timer(root: Path, role: str, o: Observation, dry_run: bool, now: float | None = None) -> dict:
    """The owner's run timer as this cycle sees it, re-read from the desk (never held in memory).

    Past the deadline the run drains: nothing new is offered, and Run is turned off (set_by
    timer:<run_id>, no owner hold) once the Worker is not mid-turn and has no open active task, or
    in any case once the drain grace (objectives.TIMER_DRAIN_GRACE_SECONDS) has run out; an open
    task then stays recorded, open. Only the Worker's cycle expires the run; a dry run only reports.
    """
    now = time.time() if now is None else now
    desk = read_json(root / 'current-objectives.json', {})
    desk = desk if isinstance(desk, dict) and desk.get('schema') == 'ethos.current-objectives.v1' else {}
    run = desk.get('run') if isinstance(desk.get('run'), dict) else {}
    timer = objectives.timer_state(run, now)
    if timer['state'] != 'draining' or role != 'worker':
        return timer
    if objectives.drain_overdue(run, now):
        pass  # the grace has run out: Run turns off whatever is still open or reported active
    elif o.execution in ('active', 'unknown') or not o.route_verified or objectives.draining_work(desk):
        return dict(timer, waiting_for='active work to finish, checkpoint or pause')
    if dry_run:
        return dict(timer, would_expire=True)
    # Checked again under the objectives lock: only this exact run, past its deadline, never a hold.
    objectives.expire_timer(root, timer['run_id'], now)
    return objectives.timer_state(objectives.load(root).get('run'), now)


async def run_once(root: Path, role: str, gw: Gateway, home: Path, dry_run: bool, gateway_for=None) -> dict:
    directory = root / STATE_DIR if dry_run else dir_state(root)
    path = directory / STATE
    state = read_wake_state(path)
    binding = role_binding(root, role)
    changed = bool(binding) and reconcile_wakes(state, role, binding, role_db(root, role, home))
    released = release_parked(root, state, role)
    progressed = reset_on_progress(root, state) if role == 'worker' else None
    if reconcile_notices(state, root, home) or changed or released or progressed:
        if not dry_run:
            write_json(path, state, replace=True)
    if not dry_run:
        await retry_parked_notices(root, role, state, path, directory, gw, gateway_for, home)
    observation = await observe(root, role, gw, home, state)
    if observation.quiet_recovery_origin and not dry_run:
        origin = state['receipts'][observation.quiet_recovery_origin]
        if origin.get('quiet_recovery') is not True:
            origin['quiet_recovery'] = True
            write_json(path, state, replace=True)
    decision = choose(observation)
    identity = observation_key(observation)
    record = {'role': role, 'identity': identity, 'execution': observation.execution,
              'turn_end': observation.turn_end, 'action': decision.action, 'reason': decision.reason,
              'reference': decision.reference, 'submitted': False}
    if (role == 'intake' and binding and observation.route_verified and observation.owner_hold is False
            and (observation.intake_view_approval is False or
                 (observation.intake_view_approval is None and observation.approval_open is False))):
        if observation.execution in ('active', 'unknown'):
            # The next eligible item is not necessarily the item the native turn
            # is reading. Join the sole started admission to its original wake.
            try:
                live = store_rows(role_db(root, role, home),
                                  "select admission_id, request_id, generation from session_admissions "
                                  "where target_session_id=? and status='started' limit 2", (binding['session_id'],))
            except (OSError, RuntimeError):
                live = []  # Optional lamp failure must not change actual Intake scheduling.
            if len(live) == 1 and type(live[0][2]) is int and live[0][2] > 0:
                admission, request_id, _ = live[0]
                matching = [key[7:] for key, wake in state['receipts'].items()
                            if re.fullmatch(r'intake:[0-9]{6,12}', key) and isinstance(wake, dict)
                            and wake.get('session_id') == binding['session_id']
                            and wake.get('admission_id') == admission and wake.get('input_id') == request_id
                            and bool(admission and request_id) and not wake.get('settled')]
                if len(matching) == 1:
                    record['intake_activity'] = {'item': matching[0], 'phase': 'reading', 'at': time.time()}
        elif (observation.execution == 'idle' and not observation.delivery_unknown
              and isinstance(observation.trigger_id, str) and re.fullmatch(r'[0-9]{6,12}', observation.trigger_id)):
            record['intake_activity'] = {'item': observation.trigger_id, 'phase': 'waiting', 'at': time.time()}
        if observation.execution == 'idle' and observation.turn_end == 'completed':
            # Fast real turns can finish before the capsule presentation does. Show the
            # exact completed admission as checked, never as still reading.
            matching = [(key[7:], wake['settled_at']) for key, wake in state['receipts'].items()
                        if re.fullmatch(r'intake:[0-9]{6,12}', key) and isinstance(wake, dict)
                        and wake.get('session_id') == binding['session_id'] and wake.get('input_id')
                        and wake.get('admission_id') == observation.turn_id and wake.get('started') is True
                        and wake.get('settled') is True and wake.get('native_outcome') == 'completed'
                        and type(wake.get('settled_at')) in (int, float)
                        and 0 <= time.time() - wake['settled_at'] < 22]
            if len(matching) == 1:
                item, seen = matching[0]
                record['intake_activity'] = {'item': item, 'phase': 'checked', 'at': seen}
    timer = settle_run_timer(root, role, observation, dry_run)
    if timer['state'] != 'none':
        record['run_timer'] = timer
    attention = [*notice_attention(root, state, role, write_notes=not dry_run),
                 *retired_attention(state, role, binding), *uncertain_attention(state, role, binding)]
    if attention:
        record['attention'] = attention
    if released:
        record['released'] = released  # parked identities retried after a change
    if progressed:
        record['progress_reset'] = progressed  # the task moved forward: its wake count starts again
    if role == 'intake':
        pending = publication.archive_pending(root)
        if pending:
            record['archive_pending'] = pending  # later items wait for its archive (PUB-01); see inbox.py held
    if role == 'worker':
        desk = read_json(root / 'current-objectives.json', {})
        flags = worker_order_scan(root, desk if isinstance(desk, dict) else {}, parked_orders(state))[1]
        if flags:
            record['order_flags'] = flags  # visible in --status; these orders are not offered
    if decision.action == 'schedule_existing':
        # This gateway drains its FIFO itself; its submit RPC cannot schedule an existing head.
        return dict(record, action='wait', reason='native input is already queued; no separate head scheduler')
    if decision.action == 'notify_exhausted':
        if dry_run or not identity or identity not in state['receipts']:
            return dict(record, reason='wake limit reached; companion notice not sent')
        notices = await notify_companions(root, role, identity, state['receipts'][identity], state, path,
                                          directory, gw, gateway_for, home)
        attention = notice_attention(root, state, role, write_notes=True)
        if attention:
            record['attention'] = attention
        record = dict(record, reason='wake limit reached; companion notices recorded' if notices
                      else 'wake limit reached; owner controls closed, no notice sent', notices=notices)
        parked = park_exhausted(root, state, path, directory, role, identity)
        return dict(record, parked=parked) if parked else record
    if decision.action == 'assess_continuity':
        return await notify_stall(root, role, decision, record, state, path, directory, gw, gateway_for, home,
                                  dry_run)
    if not dry_run and decision.action == 'wait':
        parked = park_exhausted(root, state, path, directory, role, identity)  # pre-upgrade exhausted receipts
        if parked:
            record['parked'] = parked
    parked_now = sorted(key for key in state['receipts'] if key.startswith(f'{role}:') and is_parked(state, key))
    if parked_now:
        record['parked_items'] = parked_now
    unwritten = [{'identity': key, 'issue': 'parked; its review-pile note could not be written', 'note_failed': True}
                 for key in parked_now if state['receipts'][key]['parked'].get('note_failed')]
    if unwritten:
        record['attention'] = [*record.get('attention', []), *unwritten]
    if dry_run or decision.action != 'propose_wake' or not (binding and identity):
        return record

    latest = await observe(root, role, gw, home, state)
    latest_key = observation_key(latest)
    if (choose(latest) != decision or latest_key != identity or latest.desk_revision != observation.desk_revision
            or latest.worker_continuation != observation.worker_continuation
            or latest.native_input_seq != observation.native_input_seq
            or role_binding(root, role) != binding):
        return dict(record, action='wait', reason='owner controls, target or native eligibility changed before admission')

    expected_revision = latest.desk_revision
    if latest.idle_pause:
        # New work after a role's idle pause: turn Run back on first, so the role sees it on.
        # Never across an owner STOP; a hold is not an idle pause.
        if (directory / STOP).exists() or owner_controls.ledger_stopped(root) or type(expected_revision) is not int:
            return dict(record, action='wait', reason='owner controls closed before idle resume')
        resumed = objectives.idle_resume(root, expected_revision, f'New work for {role} ({identity})')
        if resumed is None:
            return dict(record, action='wait', reason='owner controls, target or native eligibility changed before admission')
        expected_revision = resumed['revision']
        record['idle_resumed'] = True

    previous = state['receipts'].get(identity)
    rid = str(uuid.uuid4())
    receipt = {'attempts': (previous or {}).get('attempts', 0), 'input_id': rid,
               'session_id': binding['session_id'], 'prepared': True, 'delivery_unknown': True, 'at': time.time()}
    if (previous or {}).get('parks'):
        receipt['parks'] = previous['parks']  # a released item keeps its park count for the next note
    if retired_wake(previous or {}, binding):
        # Keep the trail of the unresolved wake to the old session; it is never resent there.
        receipt['superseded'] = {key: previous.get(key) for key in ('input_id', 'admission_id', 'session_id', 'at')}
    if role == 'worker':
        receipt.update(worker_continuation=latest.worker_continuation, native_input_seq=latest.native_input_seq)
        if identity.startswith('worker:task:'):
            desk_now = read_json(root / 'current-objectives.json', {})
            receipt['task_progress'] = task_progress(desk_now.get('current_task') if isinstance(desk_now, dict)
                                                     else None)
    state['receipts'][identity] = receipt
    write_json(path, state, replace=True)
    receipt.pop('prepared')
    write_json(path, state, replace=True)  # from here on the request may cross; reconcile by the original ID
    owner = read_json(root / 'current-objectives.json', {})
    if ((directory / STOP).exists() or control_file_waiting(directory) or owner_controls.ledger_stopped(root)
            or not isinstance(owner, dict) or type(expected_revision) is not int
            or owner.get('revision') != expected_revision or role_binding(root, role) != binding
            or not isinstance(owner.get('run'), dict) or owner['run'].get('enabled') is not True
            or owner['run'].get('owner_hold') is not False
            or (new_work_identity(identity) and objectives.timer_blocks_new_work(owner['run']))):
        if previous is None:
            del state['receipts'][identity]
        else:
            state['receipts'][identity] = previous
        write_json(path, state, replace=True)
        return dict(record, action='wait', reason='owner controls or target changed at admission boundary')

    try:
        result, error = await gw.rpc('prompt.submit', session_id=binding['session_id'],
                                     text=wake_text(latest), input_id=rid)
    except OSError:
        result, error = None, 'transport lost before receipt'
    aid = result.get('admission_id') if isinstance(result, dict) else None
    if error is not None or not isinstance(aid, str) or not aid:
        return dict(record, outcome={'state': 'uncertain', 'input_id': rid})
    receipt.update(admission_id=aid, delivery_unknown=False, native_status='accepted')
    write_json(path, state, replace=True)
    return dict(record, submitted=True, outcome={'state': 'accepted', 'input_id': rid, 'admission_id': aid})


async def retry_parked_notices(root, role, state, path, directory, gw, gateway_for, home) -> None:
    """A parked identity is no longer observed, so its refused companion notices are retried here."""
    now = time.time()
    for identity, receipt in list(state['receipts'].items()):
        if (identity.startswith(f'{role}:') and receipt.get('parked')
                and any(notice_due(entry, now) for entry in (receipt.get('notified') or {}).values())):
            await notify_companions(root, role, identity, receipt, state, path, directory, gw, gateway_for, home)


async def notify_stall(root, role, decision, record, state, path, directory, gw, gateway_for, home, dry_run):
    """No progress past the attention threshold: tell the Director and Continuity once per stall.

    A stall is keyed on the session's last activity (or, for drift, on each further block of tool
    items), so a stall that continues is told once and a new stall after progress is told again.
    The monitor never answers an approval, interrupts a turn or wakes the role for it.
    """
    if dry_run:
        return record
    binding = role_binding(root, role)
    db = role_db(root, role, home)
    if decision.reference == 'drift':
        episode = (tool_items(binding['session_id'], db) or 0) // DRIFT_TOOL_ITEMS
    else:
        episode = int(last_activity(binding['session_id'], db) or 0)
    key = f'{role}:stall:{decision.reference}:{episode}'
    receipt = state['receipts'].setdefault(key, {'stall': decision.reference, 'at': time.time()})
    notices = await notify_companions(root, role, key, receipt, state, path, directory, gw, gateway_for, home,
                                      text=stall_text(role, decision.reference))
    stall = {'identity': key, 'issue': decision.reason,
             'notices': {entry['target']: entry.get('state') for entry in notices}}
    if not notices:
        stall['issue'] += '; owner controls closed, no notice sent'
    attention = notice_attention(root, state, role, write_notes=True)
    return dict(record, attention=[stall, *attention], identity=key)


# --- process shapes ------------------------------------------------------------------------------

async def watch(root: Path, role: str, home: Path, *, supervised: bool = False) -> int:
    directory = dir_state(root)
    if legacy_owner(directory, supervisor=False):
        print('legacy monitor still owns this desk', file=sys.stderr)
        return 3
    try:
        with process_guard(directory, WATCH_GUARD):
            return await watch_locked(root, directory, role, home, supervised=supervised)
    except MonitorBusy:
        print('monitor already owns this desk', file=sys.stderr)
        return 3


def archive_stamp(originals: Path) -> tuple[int, int, int] | None:
    """A cheap hint that the spool moved an item into originals/; the normal scan decides eligibility."""
    try:
        info = originals.lstat()
    except OSError:
        return None
    if (not stat.S_ISDIR(info.st_mode)
            or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        return None
    return info.st_dev, info.st_ino, info.st_mtime_ns


async def await_with_owner_controls(operation, root: Path, home: Path):
    # A slow gateway acknowledgement must not hide an independently signed STOP for the
    # entire RPC. There is still only one synchronous ledger writer on this event loop.
    # No gateway cancellation is attempted: a wake already accepted by the harness may finish.
    task = asyncio.create_task(operation)
    try:
        while True:
            done, _ = await asyncio.wait((task,), timeout=OWNER_POLL_SECONDS)
            if done:
                return task.result()
            if control_file_waiting(root / STATE_DIR):
                owner_controls.apply_safely(root, home)
    finally:
        if not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


async def watch_locked(root: Path, directory: Path, role: str, home: Path, *, supervised: bool = False) -> int:
    gateways: dict[str | None, Gateway] = {}
    stop_flag = directory / STOP
    originals = root / 'originals'

    def stopped():
        return stop_flag.exists() or (supervised and not guard_held(directory, SUPERVISOR_GUARD))

    try:
        while not stopped():
            archive_before_scan = archive_stamp(originals)  # capture moves made during observation too
            records = {}
            # Owner STOP/start (Worker chat, signed visualizer control) lands before any role is observed.
            owner = owner_controls.apply_safely(root, home)
            for watched in WATCHED:
                if stopped():
                    break
                if not owner['ok']:  # unreadable owner controls fail closed for this cycle
                    records[watched] = {'role': watched, 'action': 'wait', 'execution': 'unknown',
                                        'submitted': False, 'reason': owner['reason']}
                    continue
                binding = role_binding(root, watched)
                if binding is None:
                    records[watched] = {'role': watched, 'action': 'wait', 'execution': 'unknown',
                                        'submitted': False, 'reason': 'no enrolled role binding'}
                    continue
                profile = binding.get('profile')
                try:
                    if profile not in gateways:
                        gateways[profile] = await await_with_owner_controls(Gateway.open(profile), root, home)
                    gw = gateways[profile]
                    async def gateway_for(other):
                        if other not in gateways:
                            gateways[other] = await Gateway.open(other)
                        return gateways[other]
                    records[watched] = await await_with_owner_controls(
                        run_once(root, watched, gw, home, dry_run=False, gateway_for=gateway_for), root, home)
                    if gw.transport_failed:
                        records[watched]['route_health'] = 'transport degraded; will reconnect'
                        await gateways.pop(profile).close()
                except Exception as exc:  # a broken route must be recorded, not fatal to the other role
                    records[watched] = {'role': watched, 'action': 'wait', 'execution': 'unknown',
                                        'submitted': False, 'reason': str(exc) if type(exc) is RuntimeError
                                        else f'role observation failed ({type(exc).__name__})'}
                    dead = gateways.pop(profile, None)
                    if dead:
                        with suppress(Exception):
                            await dead.close()
            spool = spool_attention(root) if 'intake' in records else []
            if spool:  # with the Intake record, where --status and the desk view count attention
                records['intake']['attention'] = [*(records['intake'].get('attention') or []), *spool]
            write_json(directory / CHILD, {'state': 'running', 'guarded': True, 'supervised': supervised,
                                           'pid': os.getpid(),
                                           'watched': list(WATCHED), 'at': time.time(), 'records': records,
                                           'owner_controls': owner}, replace=True)
            intake_record = records.get('intake') or {}
            intake_busy = intake_record.get('submitted') is True or intake_record.get('execution') == 'active'
            deadline = time.monotonic() + (INTAKE_ACTIVE_POLL_SECONDS if intake_busy else POLL_SECONDS)
            next_owner_check = time.monotonic() + OWNER_POLL_SECONDS
            while not stopped() and time.monotonic() < deadline:
                await asyncio.sleep(min(0.5, max(0, deadline - time.monotonic())))
                if time.monotonic() >= next_owner_check:
                    next_owner_check = time.monotonic() + OWNER_POLL_SECONDS
                    if owner_controls.apply_safely(root, home).get('applied'):
                        break  # an owner STOP or start landed: run the next cycle now
                if archive_stamp(originals) != archive_before_scan:
                    break  # a new archive can be offered via the ordinary, fully checked cycle
        write_json(directory / CHILD, {'state': 'stopped', 'guarded': True, 'supervised': supervised,
                                       'pid': os.getpid(), 'role': role,
                                       'reason': 'stop-requested', 'at': time.time()}, replace=True)
        return 0
    finally:
        for gw in gateways.values():
            with suppress(Exception):
                await gw.close()


def supervise(root: Path, role: str, home: Path, inbox_args: list[str] | None = None,
              preserve_process_stop: bool = False) -> int:
    directory = dir_state(root)
    if legacy_owner(directory, supervisor=True) or legacy_owner(directory, supervisor=False):
        print('legacy supervisor or monitor still owns this desk', file=sys.stderr)
        return 3
    try:
        with process_guard(directory, SUPERVISOR_GUARD):
            if guard_held(directory, WATCH_GUARD):
                raise MonitorBusy(WATCH_GUARD)
            # A deliberate supervisor start clears only the process stop marker: never the owner's hold.
            if not preserve_process_stop:
                (directory / STOP).unlink(missing_ok=True)
            return supervise_locked(root, directory, role, home, inbox_args)
    except MonitorBusy:
        print('supervisor or watcher already owns this desk', file=sys.stderr)
        return 3


def child_output() -> dict:
    """The watch child writes where the supervisor writes. When the supervisor's output is a file (a hidden
    start sends it to DESK/.start/monitor.log), it is passed on explicitly: Windows does not hand a file
    handle to a child by default, so the child's output would otherwise be lost."""
    try:
        sys.stdout.flush()
        sys.stdout.fileno()
    except (AttributeError, OSError, ValueError):
        return {}
    return {'stdout': sys.stdout, 'stderr': subprocess.STDOUT}


@dataclass
class Service:
    name: str
    command: list[str]
    process: subprocess.Popen | None = None
    started: float = 0
    failures: int = 0
    retry_at: float = 0
    retry_at_unix: float | None = None
    state: str = 'starting'
    note: str | None = None

    def failed(self, root: Path, now: float) -> None:
        self.failures += 1
        delay = min(BACKOFF_BASE * 2 ** min(self.failures - 1, MAX_RESTARTS), MAX_RESTART_DELAY)
        self.retry_at, self.retry_at_unix = now + delay, time.time() + delay
        self.state = 'cooldown' if self.failures > MAX_RESTARTS else 'restarting'
        if self.failures == MAX_RESTARTS + 1:
            stamp = time.time_ns()
            self.note = write_review_note(root, f'{self.name.replace(" ", "-")}-restart-cooldown-{stamp}.md',
                                          f'# {self.name.capitalize()} is retrying in cooldown\n\n'
                                          'Repeated short process failures triggered slower retries. '
                                          'Use monitor.py --status to see recovery. A process restart does not '
                                          'authorize replay.\n')

    def poll(self, root: Path, now: float) -> int | None:
        if self.process is None:
            return None
        code = self.process.poll()
        if now - self.started >= HEALTHY_SECONDS:
            self.failures, self.note = 0, None
        if code is not None:
            self.process = None
            self.failed(root, now)
        return code

    def start(self, root: Path, now: float) -> None:
        if self.process is not None or now < self.retry_at:
            return
        try:
            self.process = subprocess.Popen(self.command, **child_output())
        except OSError as exc:
            print(f'{self.name} process could not start ({type(exc).__name__}); retrying', file=sys.stderr)
            self.failed(root, now)
        else:
            self.started, self.state = now, 'running'
            self.retry_at_unix = None

    def record(self) -> dict:
        return {'state': self.state, 'child_pid': self.process.pid if self.process is not None else None,
                'restarts': self.failures, 'retry_at': self.retry_at_unix,
                'note': self.note}


def supervise_locked(root: Path, directory: Path, role: str, home: Path,
                     inbox_args: list[str] | None = None) -> int:
    stop_flag = directory / STOP
    base = [sys.executable, '-B']
    source = Path(__file__).resolve()
    watcher = Service('inbox watcher', base + [str(source.with_name('inbox.py')), '--root', str(root),
                                               '--supervised', *inbox_args, 'watch']) if inbox_args is not None else None
    monitor = Service('monitor', base + [str(source), '--root', str(root), '--role', role,
                                         '--hermes-home', str(home.absolute()), '--watch', '--managed-child'])
    record = {'guarded': True, 'supervisor_pid': os.getpid(), 'role': role, 'manages_inbox': watcher is not None}
    last = None
    while True:
        now = time.monotonic()
        if monitor.poll(root, now) == 3:
            write_json(directory / SUPERVISOR, dict(record, state='conflict', at=time.time()), replace=True)
            return 3
        if watcher is not None:
            watcher.poll(root, now)
        stopped = stop_flag.exists()
        if not stopped:
            monitor.start(root, now)
            if watcher is not None and watcher.process is None:
                if (root / inbox.STOP_MARKER).exists():
                    watcher.state = 'paused'
                elif inbox.watcher_state(root)['live']:
                    watcher.state = 'existing'
                elif not stop_flag.exists():
                    watcher.start(root, now)
        elif monitor.process is None and (watcher is None or watcher.process is None):
            write_json(directory / SUPERVISOR, dict(record, state='stopped', at=time.time()), replace=True)
            return 0
        status = dict(record, **monitor.record())
        if watcher is not None:
            status['inbox'] = watcher.record()
        if stopped:
            status['state'] = 'stopping'
        if status != last:
            write_json(directory / SUPERVISOR, dict(status, at=time.time()), replace=True)
            last = status
        time.sleep(0.5)


def status_attention(root: Path, supervisor: dict, child: dict, records: dict, *, supervising: bool) -> list:
    found = [dict(item, role=role) for role, record in records.items() if isinstance(record, dict)
             for item in record.get('attention') or [] if isinstance(item, dict)]
    if supervisor.get('state') == 'exhausted' or child.get('supervisor_exhausted'):
        exhausted = child.get('supervisor_exhausted') or {}
        found.append({'issue': 'supervisor restart limit reached; nothing is restarting the monitor',
                      'note': exhausted.get('note'),
                      **({'note_failed': True} if exhausted.get('note_failed') else {})})
    for name, service in [('monitor', supervisor), ('inbox watcher', supervisor.get('inbox'))]:
        if supervising and isinstance(service, dict) and service.get('state') == 'cooldown':
            found.append({'issue': f'{name} is retrying after repeated process failures', 'note': service.get('note'),
                          'retry_at': service.get('retry_at')})
    desk = read_json(root / 'current-objectives.json', {})
    parked = desk.get('parked_tasks') if isinstance(desk, dict) else None
    if isinstance(parked, list) and parked:
        found.append({'issue': 'Worker tasks parked while waiting; the Worker resumes them',
                      'parked_tasks': [task.get('id') for task in parked if isinstance(task, dict)]})
    return found


def process_owners(directory: Path) -> tuple[bool, bool]:
    return (guard_held(directory, SUPERVISOR_GUARD) or legacy_owner(directory, supervisor=True),
            guard_held(directory, WATCH_GUARD) or legacy_owner(directory, supervisor=False))


def status(root: Path) -> int:
    directory = dir_state(root)
    supervisor = read_json(directory / SUPERVISOR, {})
    child = read_json(directory / CHILD, {})
    supervising, watching = process_owners(directory)
    stop_requested = (directory / STOP).exists()
    running = watching and not stop_requested
    if stop_requested:
        state = 'stopping' if supervising or watching else 'stopped'
    elif watching:
        state = 'running'
    elif supervising:
        state = supervisor.get('state') if supervisor.get('state') in ('restarting', 'cooldown') else 'starting'
    else:
        old_state = supervisor.get('state') or child.get('state')
        state = ('not-running' if old_state in ('running', 'starting', 'restarting', 'cooldown', 'stopping')
                 else old_state or 'never-started')
    records = child.get('records') or {}
    desk = read_json(root / 'current-objectives.json', {})
    run_timer = objectives.timer_state(desk.get('run') if isinstance(desk, dict) else None)
    print(json.dumps({'state': state, 'running': running, 'run_timer': run_timer,
                      'supervisor': supervisor, 'child': child,
                      'supervisor_lock_live': supervising, 'monitor_lock_live': watching,
                      'stop_flag': stop_requested, 'records': records,
                      'attention': status_attention(root, supervisor, child, records, supervising=supervising)},
                     indent=1))
    return 0 if running else 1


def stop(root: Path) -> int:
    directory = dir_state(root)
    flag = directory / STOP
    if is_redirected(flag):
        raise ValueError('invalid monitor stop flag')
    flag.touch()
    supervising, watching = process_owners(directory)
    stopped = not (supervising or watching)
    print(json.dumps({'stopped': stopped, 'stop_flag': True,
                      'supervisor_lock_live': supervising, 'monitor_lock_live': watching}))
    return 0 if stopped else 5


async def main_async(args) -> int:
    root = local_directory(args.root.absolute())
    if args.status:
        return status(root)
    if args.stop:
        return stop(root)
    if args.supervise:
        spool = None
        if args.manage_inbox:
            spool = []
            if args.inbox_mailpit:
                inbox.Mailpit(args.inbox_mailpit, args.inbox_mailbox)  # validate before supervising effects
                spool = ['--mailpit', args.inbox_mailpit, '--mailbox', args.inbox_mailbox]
        return await asyncio.to_thread(supervise, root, args.role, args.hermes_home, spool,
                                       args.preserve_process_stop)
    if args.watch:
        return await watch(root, args.role, args.hermes_home, supervised=args.managed_child)
    async def check_once() -> int:
        binding = role_binding(root, args.role)
        if not binding:
            print(f'no enrolled {args.role} binding', file=sys.stderr)
            return 2
        gw = await Gateway.open(binding.get('profile'))
        try:
            result = await run_once(root, args.role, gw, args.hermes_home, dry_run=args.dry_run)
            print(json.dumps(result, indent=1))
            return 0
        finally:
            await gw.close()

    if args.dry_run:
        return await check_once()
    directory = dir_state(root)
    if legacy_owner(directory, supervisor=True) or legacy_owner(directory, supervisor=False):
        print('legacy supervisor or monitor still owns this desk', file=sys.stderr)
        return 3
    try:
        with process_guard(directory, WATCH_GUARD):
            if guard_held(directory, SUPERVISOR_GUARD):
                raise MonitorBusy(SUPERVISOR_GUARD)
            return await check_once()
    except MonitorBusy:
        print('supervisor or watcher already owns this desk', file=sys.stderr)
        return 3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--role', choices=('worker', 'intake'), default='worker')
    parser.add_argument('--hermes-home', type=Path,
                        default=Path(os.environ.get('HERMES_HOME') or (Path.home() / 'AppData/Local/hermes')))
    group = parser.add_mutually_exclusive_group(required=True)
    for flag in ('--once', '--watch', '--supervise', '--status', '--stop'):
        group.add_argument(flag, action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--manage-inbox', action='store_true', help='also supervise the desk inbox watcher')
    parser.add_argument('--preserve-process-stop', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--managed-child', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--inbox-mailpit', help='exact loopback URL for a managed inbox watcher')
    parser.add_argument('--inbox-mailbox', default='receiving@ourshop.test.invalid')
    args = parser.parse_args()
    if args.dry_run and not args.once:
        parser.error('--dry-run requires --once')
    if ((args.manage_inbox or args.preserve_process_stop) and not args.supervise
            or args.inbox_mailpit and not args.manage_inbox or args.managed_child and not args.watch):
        parser.error('managed inbox options require --supervise --manage-inbox')
    return asyncio.run(main_async(args))


if __name__ == '__main__':
    sys.exit(main())
