"""Owner STOP and start for the ETHOS desk, from two routes only.

1. The owner types `stop` or `start` in the enrolled Worker chat in Hermes Desktop. The monitor
   reads the Worker session's rows from the Hermes store (read-only) and accepts only the exact
   Desktop-typed shape. `stop` is also accepted from a steer row, since stopping is the safe
   direction. Emails, Crosstalk letters, role advice and our own gateway submissions never match.
2. A visualizer control writes a signed file into DESK/.monitor/owner-controls/. The key lives in
   the owner's private folder, outside the desk, every role cwd, the Hermes home, OneDrive and any
   Git work tree.

The authoritative ledger (cursor, applied receipts, used nonces, STOP state) lives outside the desk,
so hand-editing current-objectives.json cannot release a STOP: the monitor re-asserts it.

This is not an OS boundary. Every role runs as the same Windows user, so a role that deliberately
forges a Desktop row in the Hermes store or reads the key can defeat it. It stops relayed text.

    python -B runtime/ethos/owner_controls.py --root DESK init-owner-key
    python -B runtime/ethos/owner_controls.py --root DESK sign-control --action stop|start
    python -B runtime/ethos/owner_controls.py --root DESK sign-control --action start --duration-minutes N
    python -B runtime/ethos/owner_controls.py --root DESK status
"""
from __future__ import annotations

import argparse
import hashlib
import heapq
import hmac
import json
import math
import os
import re
import secrets
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import objectives  # noqa: E402
from local_files import is_redirected, local_directory, regular_file, write_json  # noqa: E402

SCHEMA = 'ethos.owner-controls.v1'
CHAT_CHANNEL = 'hermes-desktop:worker-chat'
VISUALIZER_CHANNEL = 'visualizer'
CONTROLS_DIR = 'owner-controls'  # under DESK/.monitor
STALE_SECONDS, FUTURE_SKEW, NONCE_KEEP = 300, 60, 900
COMMANDS = ('start', 'stop')
# Hermes stores text steered into a running turn wrapped like this (agent/prompt_builder.py).
STEER_WRAP = re.compile(r'\[OUT-OF-BAND USER MESSAGE[^\]\n]*\]\n(.*)\n\[/OUT-OF-BAND USER MESSAGE\]', re.S)
UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
DESKTOP_KEYS = {'text', 'cli_turn_v1', 'surface_v1'}
CONTROL_KEYS = {'action', 'desk_id', 'issued_at', 'nonce', 'mac'}
TIMED_KEYS = CONTROL_KEYS | {'duration_minutes'}  # a timed start: the duration is inside the signature
REFUSED_KEEP = 200


# --- locations -----------------------------------------------------------------------------------

def owner_home() -> Path:
    override = os.environ.get('ETHOS_OWNER_HOME')
    return Path(override) if override else Path.home() / '.ethos-owner'


def default_ledger_dir(root: Path) -> Path:
    return owner_home() / root.name


def default_key_path(root: Path, ledger_dir: Path | None = None) -> Path:
    base = ledger_dir.parent if ledger_dir is not None else owner_home()
    return base / f'{root.name}.key'


def default_hermes_home() -> Path:
    return Path(os.environ.get('HERMES_HOME') or (Path.home() / 'AppData/Local/hermes'))


def desk_id(root: Path) -> str:
    return hashlib.sha256(os.path.normcase(str(root.resolve())).encode('utf-8')).hexdigest()[:32]


def _norm(path: Path) -> str:
    return os.path.normcase(os.path.abspath(str(path.resolve(strict=False))))


def _inside(child: Path, base: Path) -> bool:
    c, b = _norm(child), _norm(base).rstrip('\\/')
    return c == b or c.startswith(b + os.sep)


def role_bindings(root: Path) -> dict:
    try:
        roles = json.loads((root / objectives.BINDINGS).read_bytes()).get('roles') or {}
    except (OSError, ValueError):
        return {}
    return roles if isinstance(roles, dict) else {}


def refuse_shared_location(path: Path, root: Path, hermes_home: Path, what: str) -> None:
    """The key and ledger belong in the owner's private folder, not anywhere a role or sync reaches."""
    shared = [(root, 'the desk'), (hermes_home, 'the Hermes home')]
    for role, entry in role_bindings(root).items():
        if isinstance(entry, dict) and isinstance(entry.get('cwd'), str) and entry['cwd']:
            shared.append((Path(entry['cwd']), f'the {role} working directory'))
    for env in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial'):
        if os.environ.get(env):
            shared.append((Path(os.environ[env]), 'OneDrive'))
    for base, label in shared:
        if _inside(path, base):
            raise ValueError(f'{what} must not be inside {label}')
    resolved = Path(_norm(path))
    if any(part.casefold().startswith('onedrive') for part in resolved.parts):
        raise ValueError(f'{what} must not be inside OneDrive')
    for parent in resolved.parents:
        if (parent / '.git').exists():
            raise ValueError(f'{what} must not be inside a Git work tree')


# --- ledger --------------------------------------------------------------------------------------

def ledger_path(ledger_dir: Path) -> Path:
    return ledger_dir / 'controls.json'


def read_ledger(root: Path, ledger_dir: Path) -> dict | None:
    path = ledger_path(ledger_dir)
    if not path.exists() and not is_redirected(path):
        return None
    try:
        if not regular_file(path):
            raise ValueError
        data = json.loads(path.read_bytes())
        if (not isinstance(data, dict) or data.get('schema') != SCHEMA or type(data.get('stopped')) is not bool
                or not isinstance(data.get('cursors'), dict) or not isinstance(data.get('applied'), list)
                or not isinstance(data.get('nonces'), dict)):
            raise ValueError
    except (OSError, ValueError) as exc:
        raise ValueError('owner controls ledger is unreadable; failing closed') from exc
    if data.get('desk_root') != _norm(root):
        raise ValueError('owner controls ledger belongs to a different desk; failing closed')
    return data


def ledger_stopped(root: Path, ledger_dir: Path | None = None) -> bool:
    """True when the external ledger holds a STOP, or when it exists but cannot be trusted."""
    try:
        data = read_ledger(root, ledger_dir or default_ledger_dir(root))
    except ValueError:
        return True
    return bool(data and data['stopped'])


def save_ledger(ledger_dir: Path, data: dict) -> None:
    data['updated_at'] = time.time()
    data['refused'] = data.get('refused', [])[-REFUSED_KEEP:]
    local_directory(ledger_dir, create=True)
    write_json(ledger_path(ledger_dir), data, replace=True)


# --- the Worker chat adapter ---------------------------------------------------------------------

def worker_db(binding: dict, hermes_home: Path) -> Path:
    profile = binding.get('profile')
    if profile and profile not in ('default', 'local'):
        return hermes_home / 'profiles' / profile / 'state.db'
    return hermes_home / 'state.db'


def read_rows(db: Path, sql: str, params: tuple) -> list:
    if not regular_file(db):
        raise RuntimeError('Worker store unavailable; owner chat controls failing closed')
    try:
        con = sqlite3.connect(db.absolute().as_uri() + '?mode=ro', uri=True, timeout=2)
        try:
            return con.execute(sql, params).fetchall()
        finally:
            con.close()
    except sqlite3.Error as exc:
        raise RuntimeError('Worker store unreadable; owner chat controls failing closed') from exc


ROWS = """select m.id, m.role, m.content, m.active, m.timestamp, m.platform_message_id, m.display_kind,
       m.display_metadata, a.seq, a.admission_id, a.request_id, a.principal_id, a.payload_json, a.outcome,
       a.target_session_id
  from messages as m left join session_admissions as a on a.admission_id = m.platform_message_id
 where m.session_id = ? and m.id > ? order by m.id"""


def _json(value):
    if not isinstance(value, str):
        return None
    try:
        return json.loads(value)
    except ValueError:
        return None


def classify(row: tuple, owner_principal, session: str) -> tuple[str | None, str | None]:
    """Return (action, refusal) for one Worker-session row; (None, None) when it is not a command."""
    (mid, role, content, active, _ts, platform_id, display_kind, display_meta,
     seq, aid, request_id, principal, payload_json, outcome, target) = row
    if role != 'user' or not isinstance(content, str):
        return None, None
    text = content.strip()
    if display_kind == 'steer' and (wrapped := STEER_WRAP.fullmatch(text)):
        text = wrapped.group(1)
    word = text.strip().casefold()
    if word not in COMMANDS:
        return None, None
    if display_kind == 'steer':
        if aid is not None:
            return None, 'steer row with an admission record is an unknown shape'
        return ('stop', None) if word == 'stop' else (None, 'start is not accepted from a steer row')
    if aid is None:
        return None, 'no native admission for this row'
    payload = _json(payload_json)
    meta = _json(display_meta)
    surface = payload.get('surface_v1') if isinstance(payload, dict) else None
    client = surface.get('client') if isinstance(surface, dict) else None
    checks = (
        (target == session and principal == owner_principal and isinstance(principal, str)
         and principal.startswith('sid:'), 'not typed under the owner principal'),
        (isinstance(payload, dict) and set(payload) == DESKTOP_KEYS, 'not a Hermes Desktop submission'),
        (isinstance(payload, dict) and payload.get('cli_turn_v1') == {'clarify_batch': True},
         'not a Hermes Desktop submission'),
        (isinstance(client, dict) and client.get('kind') == 'desktop' and client.get('name') == 'hermes-desktop',
         'not a Hermes Desktop submission'),
        (isinstance(payload, dict) and isinstance(payload.get('text'), str)
         and payload['text'].strip().casefold() == word, 'typed text and stored row disagree'),
        (isinstance(request_id, str) and UUID.fullmatch(request_id) is not None, 'not a Desktop request id'),
        (isinstance(meta, dict) and meta.get('submission_id') == request_id, 'row is not bound to its submission'),
        (active == 1, 'inactive row'),
        (outcome != 'rejected', 'native admission was rejected'),
    )
    for ok, reason in checks:
        if not ok:
            return None, reason
    return word, None


def chat_events(root: Path, hermes_home: Path, ledger: dict, now: float) -> list[dict]:
    binding = (role_bindings(root).get('worker') or None)
    if not isinstance(binding, dict) or not isinstance(binding.get('session_id'), str):
        return []
    session = binding['session_id']
    db = worker_db(binding, hermes_home)
    cursor = ledger['cursors'].get(session)
    if type(cursor) is not int:
        # First sight of this Worker session: history is never applied.
        top = read_rows(db, 'select coalesce(max(id), 0) from messages where session_id=?', (session,))
        ledger['cursors'][session] = int(top[0][0])
        return []
    owner = read_rows(db, 'select user_id from sessions where id=?', (session,))
    principal = owner[0][0] if len(owner) == 1 else None
    events = []
    for row in read_rows(db, ROWS, (session, cursor)):
        action, refusal = classify(row, principal, session)
        mid, ts, seq, aid, request_id = row[0], row[4], row[8], row[9], row[10]
        receipt = {'channel': CHAT_CHANNEL, 'session_id': session, 'admission_id': aid,
                   'request_id': request_id, 'message_id': mid, 'seq': seq, 'typed_at': ts}
        events.append({'time': ts if isinstance(ts, (int, float)) else now, 'cursor': (session, mid),
                       'action': action, 'refusal': refusal, 'receipt': receipt})
    return events


# --- the visualizer route ------------------------------------------------------------------------

def canonical(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('utf-8')


def control_mac(key: bytes, action, desk, issued_at, nonce, duration_minutes=None) -> str:
    body = {'action': action, 'desk_id': desk, 'issued_at': issued_at, 'nonce': nonce}
    if duration_minutes is not None:
        body['duration_minutes'] = duration_minutes  # so the duration cannot be added, changed or removed
    return hmac.new(key, canonical(body), hashlib.sha256).hexdigest()


def load_key(key_path: Path, root: Path, hermes_home: Path) -> bytes:
    refuse_shared_location(key_path, root, hermes_home, 'the owner key')
    if not regular_file(key_path):
        raise ValueError('no owner key; run init-owner-key')
    key = key_path.read_bytes()
    if len(key) != 32:
        raise ValueError('owner key is not a 32-byte key')
    return key


def init_owner_key(root: Path, hermes_home: Path, key_path: Path | None = None) -> dict:
    key_path = Path(key_path or default_key_path(root)).absolute()
    refuse_shared_location(key_path, root, hermes_home, 'the owner key')
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key = secrets.token_bytes(32)
    try:
        descriptor = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
    except FileExistsError as exc:
        raise ValueError('owner key already exists; nothing was overwritten') from exc
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(key)
        stream.flush()
        os.fsync(stream.fileno())
    return {'key_path': str(key_path), 'created': True}


def sign_control(root: Path, action: str, hermes_home: Path, key_path: Path | None = None,
                 now: float | None = None, duration_minutes: int | None = None) -> Path:
    if action not in COMMANDS:
        raise ValueError('action must be stop or start')
    if duration_minutes is not None:
        if action != 'start':
            raise ValueError('--duration-minutes applies only to --action start')
        objectives.timer_minutes(duration_minutes)
    key = load_key(Path(key_path or default_key_path(root)).absolute(), root, hermes_home)
    issued_at, nonce, desk = (time.time() if now is None else now), secrets.token_hex(16), desk_id(root)
    record = {'action': action, 'desk_id': desk, 'issued_at': issued_at, 'nonce': nonce,
              'mac': control_mac(key, action, desk, issued_at, nonce, duration_minutes)}
    if duration_minutes is not None:
        record['duration_minutes'] = duration_minutes
    folder = local_directory(root / '.monitor' / CONTROLS_DIR, create=True)
    # Never expose a half-written command to the monitor. Stage on the same volume but
    # outside its inbox; publish without replacing a simultaneous owner's command.
    stage = local_directory(folder.parent / 'owner-control-staging', create=True)
    scratch = stage / f'{nonce}.tmp'
    with scratch.open('xb') as stream:
        try:
            stream.write(canonical(record) + b'\n')
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            scratch.unlink(missing_ok=True)
            raise
    try:
        for _ in range(8):
            target = folder / f'{secrets.randbits(64):020d}.json'
            try:
                if os.name == 'nt':
                    os.rename(scratch, target)  # Windows rename never replaces an existing name
                else:
                    os.link(scratch, target)  # POSIX no-clobber atomic publication
                return target
            except FileExistsError:
                continue
        raise FileExistsError('could not allocate a unique owner control filename')
    finally:
        scratch.unlink(missing_ok=True)


def verify_control(data, key: bytes | None, desk: str, ledger: dict, now: float) -> str | None:
    """Authenticate controls; only START expires while waiting for a desk to come back."""
    if not isinstance(data, dict) or set(data) not in (CONTROL_KEYS, TIMED_KEYS):
        return 'not an owner control record'
    action, issued, nonce, mac = data['action'], data['issued_at'], data['nonce'], data['mac']
    duration = data.get('duration_minutes')
    if 'duration_minutes' in data:
        try:
            objectives.timer_minutes(duration)
        except ValueError:
            return 'invalid run duration'
        if action != 'start':
            return 'a run duration is only valid on a start'
    if (action not in COMMANDS or data['desk_id'] != desk or type(issued) not in (int, float)
            or (type(issued) is int and issued.bit_length() > 63) or not math.isfinite(issued)
            or not isinstance(nonce, str) or not re.fullmatch(r'[0-9a-f]{32}', nonce)
            or not isinstance(mac, str)):
        return 'not an owner control for this desk'
    if key is None:
        return 'no usable owner key'
    if not re.fullmatch(r'[0-9a-f]{64}', mac) or not hmac.compare_digest(
            control_mac(key, action, desk, issued, nonce, duration), mac):
        return 'bad signature'
    if action == 'start' and now - issued > STALE_SECONDS:
        return 'stale control'
    if issued - now > FUTURE_SKEW:
        return 'control issued in the future'
    if nonce in ledger['nonces']:
        return 'replayed control'
    return None


def visualizer_events(root: Path, hermes_home: Path, ledger_dir: Path, ledger: dict, now: float,
                      key_path: Path | None) -> list[dict]:
    folder = root / '.monitor' / CONTROLS_DIR
    if not folder.is_dir() or is_redirected(folder):
        return []
    try:
        key = load_key(Path(key_path or default_key_path(root, ledger_dir)).absolute(), root, hermes_home)
        key_problem = None
    except (OSError, ValueError) as exc:
        key, key_problem = None, str(exc)
    desk, events = desk_id(root), []
    for item in sorted(folder.iterdir(), key=lambda p: p.name):
        if item.is_dir() and not is_redirected(item):
            continue  # processed/ and rejected/
        receipt = {'channel': VISUALIZER_CHANNEL, 'file': item.name, 'desk_id': desk}
        event = {'time': now, 'file': item, 'action': None, 'refusal': None, 'receipt': receipt}
        if not re.fullmatch(r'[0-9]{1,20}\.json', item.name) or not regular_file(item):
            event['refusal'] = 'unexpected control file'
        else:
            try:
                data = json.loads(item.read_bytes())
            except (OSError, ValueError):
                data = None
            reason = verify_control(data, key, desk, ledger, now)
            if reason == 'no usable owner key' and key_problem:
                reason = f'no usable owner key ({key_problem})'
            if reason:
                event['refusal'] = reason
            else:
                event.update(action=data['action'], time=data['issued_at'])
                receipt.update(nonce=data['nonce'], issued_at=data['issued_at'])
                if 'duration_minutes' in data:
                    receipt['duration_minutes'] = data['duration_minutes']
        events.append(event)
    return sorted(events, key=lambda e: e['time'])


def settle_file(item: Path, outcome: str, reason: str | None = None) -> None:
    target_dir = local_directory(item.parent / outcome, create=True)
    target = target_dir / item.name
    n = 0
    while target.exists() or is_redirected(target):
        n += 1
        target = target_dir / f'{item.name}.{n}'
    os.replace(item, target)
    if reason:
        (target_dir / f'{target.name}.reason').write_text(reason + '\n', encoding='utf-8')


# --- applying ------------------------------------------------------------------------------------

def desk_held(run) -> bool:
    return isinstance(run, dict) and run.get('enabled') is False and run.get('owner_hold') is True


def owner_time(receipt: dict) -> float | None:
    """When the owner gave this input: typed (Worker chat) or signed (visualizer)."""
    value = receipt.get('typed_at', receipt.get('issued_at'))
    return float(value) if type(value) in (int, float) and math.isfinite(value) else None


def reassert(root: Path, ledger: dict, now: float) -> bool:
    if not ledger['stopped'] or desk_held(objectives.load(root)['run']):
        return False
    last = next((r for r in reversed(ledger['applied']) if r.get('action') == 'stop'), None)
    # The re-asserted hold keeps the time the STOP was given, so an owner start given after it
    # still releases it and one given before it never does.
    objectives.stop(root, 'Owner STOP re-asserted from the external owner ledger',
                    receipt=dict(last, reasserted_at=now) if last else None,
                    at=ledger.get('held_since', now))
    return True


def finish_start(ledger: dict, ledger_dir: Path, receipt: dict) -> None:
    ledger['stopped'] = False
    ledger['applied'].append(receipt)
    ledger.pop('pending_start', None)
    save_ledger(ledger_dir, ledger)


def release_pending(root: Path, ledger: dict, ledger_dir: Path, pending: dict, now: float) -> dict | None:
    """Release the desk for a recorded start unless a STOP given after the start is in force.

    The most recent owner action wins: the hold's time is compared with when the owner gave the
    start, under the objectives lock that writes the release, so a later STOP is never cleared
    however the two interleave. Returns the refusal entry when superseded.
    """
    given_at = owner_time(pending)
    try:
        if given_at is None:
            raise objectives.Superseded('owner start has no time; cannot order it against a STOP')
        if objectives.load(root)['run'].get('owner_hold') is True:
            # The deadline counts from when the start was applied (recorded in the receipt), so a
            # start recovered after a crash keeps the deadline it was first given.
            objectives.owner_release(root, pending, given_at=given_at, minutes=pending.get('duration_minutes'),
                                     applied_at=pending.get('applied_at'))
    except objectives.Superseded as exc:
        ledger.pop('pending_start', None)
        ledger['stopped'] = True
        entry = dict(pending, refused_at=now, reason=f'superseded: {exc}')
        ledger['refused'].append(entry)
        save_ledger(ledger_dir, ledger)
        return entry
    finish_start(ledger, ledger_dir, pending)
    return None


def start_unheld_pending(root: Path, ledger: dict, ledger_dir: Path, pending: dict, now: float) -> dict | None:
    """Apply a recorded unheld start (see apply_owner_inputs). The receipt was saved as pending, with
    its applied_at and spent nonce, before the desk write, so a crash in between is finished here
    with the same deadline; a desk that already carries this receipt is not written again.
    Returns the refusal entry when a STOP or hold landed first, or the desk no longer allows it."""
    try:
        if objectives.load(root)['run'].get('owner_input') != pending:
            objectives.owner_start_unheld(root, pending, pending.get('duration_minutes'), pending['applied_at'])
    except ValueError as exc:  # a STOP or hold landed first: the STOP wins
        ledger.pop('pending_start', None)
        entry = dict(pending, refused_at=now, reason=f'superseded: {exc}')
        ledger['refused'].append(entry)
        save_ledger(ledger_dir, ledger)
        return entry
    ledger['applied'].append(pending)
    ledger.pop('pending_start', None)
    save_ledger(ledger_dir, ledger)
    return None


def timed_start_allowed(root: Path, receipt: dict) -> bool:
    """With no hold in force, a start applies only if it carries a signed duration or replaces a
    timed run (including one its timer ended). An ordinary start with nothing to release stays refused."""
    if receipt.get('duration_minutes') is not None:
        return True
    run = objectives.load(root).get('run')
    return isinstance(run, dict) and run.get('owner_hold') is False and isinstance(run.get('timer'), dict)


def apply_owner_inputs(root: Path, hermes_home: Path, ledger_dir: Path | None = None,
                       key_path: Path | None = None, now: float | None = None) -> dict:
    """Read owner STOP/start inputs, apply them in order and keep the external ledger authoritative.

    An unreadable Worker store closes admission and START, not independently signed STOP.
    Other read failures raise; the caller must fail closed for the cycle.
    """
    root = root.absolute()
    ledger_dir = Path(ledger_dir or default_ledger_dir(root)).absolute()
    refuse_shared_location(ledger_dir, root, hermes_home, 'the owner ledger')
    now = time.time() if now is None else now
    ledger = read_ledger(root, ledger_dir)
    desk = objectives.load(root)
    fresh = ledger is None
    if fresh:
        ledger = {'schema': SCHEMA, 'desk_root': _norm(root), 'stopped': False,
                  'cursors': {}, 'applied': [], 'refused': [], 'nonces': {}}
    summary = {'applied': [], 'refused': [], 'stopped': None, 'reasserted': False}
    dirty = fresh
    cursors_before = dict(ledger['cursors'])
    try:
        chat = chat_events(root, hermes_home, ledger, now)
    except (OSError, RuntimeError, ValueError, sqlite3.Error):
        # Never skip a potentially unseen owner STOP, nor let a broken chat store disable
        # the independent signed STOP route. Leave the cursor unchanged for recovery.
        ledger['cursors'] = cursors_before
        chat = []
        summary['reason'] = 'Worker owner chat unavailable; START and admissions are closed'
    dirty = dirty or ledger['cursors'] != cursors_before
    files = visualizer_events(root, hermes_home, ledger_dir, ledger, now, key_path)

    # A start interrupted between the ledger and the desk finishes before anything else reads the
    # desk, so its still-present hold is never adopted as a new STOP or re-asserted.
    # A newer STOP placed after the crash (the desk revision moved while still held) wins: the old
    # start is abandoned and recorded, never replayed over it.
    pending = ledger.get('pending_start')
    pending_block = summary.get('reason')
    if isinstance(pending, dict) and not pending_block:
        given_at = owner_time(pending)
        if any(event['action'] == 'stop' and (given_at is None or event['time'] >= given_at)
               for stream in (chat, files) for event in stream):
            pending_block = 'superseded: a later owner STOP is already waiting'
    if isinstance(pending, dict) and pending_block:
        # Never transiently release if a later STOP exists or the chat may conceal one.
        entry = dict(pending, refused_at=now, reason=pending_block)
        ledger['refused'].append(entry)
        summary['refused'].append(entry)
        ledger.pop('pending_start')
        save_ledger(ledger_dir, ledger)
    elif isinstance(pending, dict):
        recover = start_unheld_pending if pending.get('unheld') is True else release_pending
        superseded = recover(root, ledger, ledger_dir, pending, now)
        if superseded:
            summary['refused'].append(superseded)
        else:
            summary['applied'].append(dict(pending, recovered=True))
        desk = objectives.load(root)

    # An owner hold placed by any route is adopted, so a later hand-edit of the desk cannot lift it.
    if desk['run'].get('owner_hold') is not False and not ledger['stopped']:
        held_at = desk['run'].get('at')
        ledger['stopped'], dirty = True, True
        ledger['held_since'] = held_at if type(held_at) in (int, float) else now
    for nonce, issued in list(ledger['nonces'].items()):
        if not isinstance(issued, (int, float)) or now - issued > NONCE_KEEP:
            del ledger['nonces'][nonce]
            dirty = True
    done = {(r.get('channel'), r.get('admission_id') or r.get('message_id') or r.get('nonce'))
            for r in ledger['applied']}

    if reassert(root, ledger, now):
        summary['reasserted'] = True
    for event in heapq.merge(chat, files, key=lambda e: e['time']):
        dirty = True
        receipt, action, refusal = event['receipt'], event['action'], event['refusal']
        identity = (receipt['channel'], receipt.get('admission_id') or receipt.get('message_id')
                    or receipt.get('nonce'))
        if action and identity in done:
            action, refusal = None, None  # never apply one admission twice; nothing new to record
        if action == 'stop' and receipt['channel'] == VISUALIZER_CHANNEL and any(
            row.get('action') == 'start' and (given := owner_time(row)) is not None and given > event['time']
            for row in ledger['applied'] if isinstance(row, dict)
        ):
            # Recheck here: a newer pending start may just have been recovered above.
            action, refusal = None, 'superseded: a newer owner start was already applied'
        if action == 'start' and 'reason' in summary:
            action, refusal = None, summary['reason']  # spent, not silently re-played on recovery
        unheld_start = action == 'start' and not ledger['stopped']
        if unheld_start and not timed_start_allowed(root, receipt):
            action, refusal = None, 'no owner hold in force'
            unheld_start = False
        if event.get('cursor'):
            session, mid = event['cursor']
            ledger['cursors'][session] = max(ledger['cursors'].get(session, 0), mid)
        if 'nonce' in receipt:
            ledger['nonces'][receipt['nonce']] = receipt['issued_at']
        if action:
            receipt = dict(receipt, action=action, applied_at=now)
            done.add(identity)
            if unheld_start:
                # A timed start, or a start replacing a timed run, with no hold to release: the run
                # gets a new run id, so an earlier timer can no longer end it. Pending first (with
                # applied_at, the spent nonce and the chat cursor), so a crash before the receipt is
                # recorded finishes on the next pass with the same deadline, never a second run.
                receipt['unheld'] = True
                ledger['pending_start'] = receipt
                save_ledger(ledger_dir, ledger)
                entry = start_unheld_pending(root, ledger, ledger_dir, receipt, now)
                if entry:
                    summary['refused'].append(entry)
                    if 'file' in event:
                        settle_file(event['file'], 'rejected', entry['reason'])
                    continue
            elif action == 'stop':
                # Ledger first: a crash before the desk changes is re-asserted on the next pass.
                given_at = owner_time(receipt) or now
                previous = ledger.get('held_since') if ledger['stopped'] else None
                ledger['stopped'] = True
                ledger['held_since'] = max(given_at, previous) if type(previous) in (int, float) else given_at
                ledger['applied'].append(receipt)
                save_ledger(ledger_dir, ledger)
                objectives.stop(root, f'Owner STOP via {receipt["channel"]}', receipt=receipt, at=given_at)
            else:
                # The ledger stays stopped with the start pending until the desk is released; a
                # crash in between is finished by the next pass (see pending_start above).
                ledger['pending_start'] = receipt
                save_ledger(ledger_dir, ledger)
                superseded = release_pending(root, ledger, ledger_dir, receipt, now)
                if superseded:
                    summary['refused'].append(superseded)
                    if 'file' in event:  # the nonce was spent when the pending start was saved
                        settle_file(event['file'], 'rejected', superseded['reason'])
                    continue
            summary['applied'].append(receipt)
        elif refusal:
            entry = dict(receipt, refused_at=now, reason=refusal)
            ledger['refused'].append(entry)
            summary['refused'].append(entry)
        if 'file' in event:
            save_ledger(ledger_dir, ledger)  # the nonce is spent before the file moves
            settle_file(event['file'], 'rejected' if refusal or not action else 'processed', refusal)

    # Hand-edits of the desk record cannot release a STOP the ledger holds.
    if reassert(root, ledger, now):
        summary['reasserted'] = True
    if dirty:
        save_ledger(ledger_dir, ledger)
    summary['stopped'] = ledger['stopped']
    return summary


def apply_safely(root: Path, hermes_home: Path, ledger_dir: Path | None = None) -> dict:
    """Monitor entry point: never raises; `ok` False means the cycle must fail closed."""
    try:
        summary = apply_owner_inputs(root, hermes_home, ledger_dir)
        return dict(summary, ok='reason' not in summary)
    except Exception as exc:  # noqa: BLE001 - any failure here closes the controls for this cycle
        reason = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else type(exc).__name__
        return {'ok': False, 'reason': f'owner controls unavailable: {reason}'}


# --- CLI -----------------------------------------------------------------------------------------

def desk_timer(root: Path) -> dict:
    try:
        return objectives.timer_state(objectives.load(root).get('run'))
    except (OSError, ValueError):
        return {'state': 'unknown'}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--hermes-home', type=Path, default=default_hermes_home())
    parser.add_argument('--key', type=Path, help='owner key path (default: %%USERPROFILE%%/.ethos-owner/DESK.key)')
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('init-owner-key')
    sign = actions.add_parser('sign-control')
    sign.add_argument('--action', dest='control', choices=COMMANDS, required=True)
    sign.add_argument('--duration-minutes', type=int, default=None,
                      help=f'start only: a one-shot timed run of N minutes (1..{objectives.TIMER_MAX_MINUTES}); '
                           'omit for an indefinite run')
    actions.add_parser('status')
    args = parser.parse_args()
    try:
        root = local_directory(args.root.absolute())
        if args.action == 'init-owner-key':
            result = init_owner_key(root, args.hermes_home, args.key)
        elif args.action == 'sign-control':
            result = {'written': str(sign_control(root, args.control, args.hermes_home, args.key,
                                                  duration_minutes=args.duration_minutes))}
            if args.duration_minutes is not None:
                result['duration_minutes'] = args.duration_minutes
        else:
            ledger = read_ledger(root, default_ledger_dir(root))
            result = {'ledger': str(ledger_path(default_ledger_dir(root))), 'present': ledger is not None,
                      'stopped': bool(ledger and ledger['stopped']),
                      'last_applied': (ledger or {}).get('applied', [])[-1:],
                      'last_refused': (ledger or {}).get('refused', [])[-3:],
                      'run_timer': desk_timer(root)}
        print(json.dumps(result, indent=1))
        return 0
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
