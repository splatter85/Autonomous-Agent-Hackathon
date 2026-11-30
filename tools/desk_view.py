"""Read-only desk view for the Operator's Workshop visualizer.

  python -B tools/desk_view.py --root DESK [--mailpit http://127.0.0.1:PORT] --out PATH.json
  python -B tools/desk_view.py --root DESK [--mailpit ...] --serve [--viewer DIR] [--port 8765]

Reads the desk and never writes to it. --out writes one observation publication (the exact
`agent-visualizer.observation-publication.v1` envelope, version 2 facts, that the viewer's reader
accepts) and nothing else; a path inside the desk is refused. --summary-out adds a fixed-vocabulary
desk summary (counts and states the viewer has no vocabulary for). --serve serves the viewer folder
plus /observations.json and /desk-summary.json on 127.0.0.1 or ::1 only, rebuilt from the desk at
most once a second, and overlays /prototype/observation-source.json so the page attaches to it.

What is published: item numbers (NNNNNN), opaque review and transfer IDs, counts and fixed state
words. Never published: email bodies, subjects or addresses, sender records, review-note names or
text, order text, PO or shipment numbers, reply text, session IDs or payloads from originals/.
originals/, no-work/ and inbox/ are listed by folder name. Their bounded source.json capture
manifests supply only the fixed source kind and original UTC receipt timestamp; payload files are
never opened. sender-records/ is only counted.
Mailpit (loopback only) is read with list GETs; only Message-IDs are compared, then discarded.
A missing or unreadable source leaves its fact out, which the viewer shows as unavailable.

--serve also answers /work-list.json: per item number, source-backed UTC stamps only (capture receipt,
monitor wake and settle receipts, proven reply delivery or ledger report registration) and fixed words;
an unprovable stamp is left out, never estimated. GET /desk-file/<number>/<kind> shows one desk file to
the owner's own loopback browser: <kind> is a fixed word (message, ticket, attachment-K, order, slip,
report, reply) and the server alone maps it to a path from the item folders and the ledger, then checks
it against a strict pattern, desk containment, no symlink or junction, one hard link and a size cap.
owner/, .monitor/, mail.json, sender-records/, roles/ and everything else are never served.
GET /api/desk-calendar is an owner-only loopback view of confirmed bookings from this desk's local
calendar, not a feed of invitations: only title, UTC interval, source timezone and item number are returned.

The default server is read-only. With --control, the local Viewer offers Start and Stop through the
same signed owner commands and can submit bounded test work. The server checks its loopback Host,
origin and per-session token before accepting a control request.
"""
from __future__ import annotations

import argparse
import hashlib
import http.server
import ipaddress
import json
import math
import os
import re
import secrets
import socket
import stat
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'runtime' / 'ethos'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shown_path import shown_path  # noqa: E402
from local_files import is_redirected, order_header, regular_file  # noqa: E402  (stdlib-only module)
from objectives import idle_pause, timer_blocks_new_work, timer_state as run_timer_state  # noqa: E402  (stdlib-only; read only)
from viewer_current import CurrentViewer, FixedViewer, music_overlay  # noqa: E402

PROFILE = 'agent-visualizer.observation-publication.v1'
SUMMARY_PROFILE = 'hermes-desk-view.summary.v1'
PRODUCER = 'hermes-desk-view'
VERSION = 2
SOURCE, WORKER, QUEUE = 'hermes-desk', 'worker', 'receiving'
DEFAULT_RUN = 'desk-view'
ENDPOINT, SUMMARY_ENDPOINT = '/observations.json', '/desk-summary.json'
WORK_LIST_ENDPOINT, WORK_LIST_PROFILE = '/work-list.json', 'hermes-desk-view.work-list.v1'
CALENDAR_ENDPOINT = '/api/desk-calendar'
MAX_CALENDAR_BYTES, MAX_CALENDAR_EVENTS = 1_000_000, 2_000
DESK_FILE_ROUTE = re.compile(r'/desk-file/([0-9]{6,9})/(message|ticket|order|slip|report|reply|attachment-[1-9])')
MAX_DESK_FILE_BYTES = 2_000_000
MAX_WORK_ROWS = 100
ATTACHMENT_NAME = r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.(?:csv|txt|pdf)'
DESK_FILE_TYPES = {'.pdf': 'application/pdf'}  # everything else is shown as plain text
SETUP_PATH = '/prototype/observation-source.json'
LIFETIME_S = 60
CACHE_S = 1.0
WORK_LIST_S = 2.5
CONTROLS_NOTE = ('Start and Stop use signed owner commands. A read-only Viewer cannot send them. '
                 'The local Viewer enables these commands when the desk is served with --control.')
LOOPBACK = ('127.0.0.1', '::1')
ITEM_FOLDERS = ('inbox', 'originals', 'no-work')
SERVED_TOPS = ('prototype', 'assets')
NOT_SERVED_PARTS = {'evidence', 'qa', 'work-notes', 'logs', 'node_modules', 'concepts', 'references', 'provenance'}
SERVED_SUFFIXES = {'.html', '.js', '.mjs', '.css', '.json', '.png', '.jpg', '.jpeg', '.webp', '.svg', '.gif',
                   '.ico', '.wav', '.mp3', '.ogg', '.woff', '.woff2'}
TIMER_WORDS = ('none', 'running', 'draining', 'expired')
CUMULATIVE = ('received', 'completed', 'dispatched', 'delivered')
MAX_PUBLICATION_PACKETS = 128  # bounded reconnect window, independent of arrival presentation capacity
MAX_PUBLICATION_MEMBERS = 8192  # leave headroom below the reader's 16,384 snapshot-witness budget
MAX_PUBLICATION_BYTES = 1_500_000  # leave envelope headroom below the reader's 2 MB response limit
IDENTITY_WINDOW, WINDOW_RESTART_KEEP = 400, 120
CAPTURE_STAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|\+00:00)')
IDENT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}')
NUMBER = re.compile(r'[0-9]{6,9}')  # the desk's item-number width
STAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z')
ORDER_PATH = re.compile(r'(?:^|[/\\])work-orders[/\\]([0-9]{6,9})[/\\]order\.md$')
FIXED_TEXT = {PROFILE, SUMMARY_PROFILE, CONTROLS_NOTE}
FORBIDDEN = ('@', 'AGW-CANARY', '\\')
VOCAB = {
    'execution': {'idle', 'running', 'busy', 'waiting', 'interrupted', 'failed', 'unknown'},
    'action': {'wait', 'wake', 'resume', 'notify', 'park', 'submit', 'skip'},
    'process': {'running', 'stopped', 'starting', 'restarting', 'exhausted', 'conflict'},
    'task': {'open', 'waiting'},
}


# ---------------------------------------------------------------- desk reading (read only)

MAX_JSON_BYTES = 4_000_000
ORDER_TAIL_BYTES = 4_096
MAX_ORDER_BYTES = 2_000_000
MAILPIT_BUDGET_S = 1.5


def _contained(desk: Path, path: Path) -> bool:
    """True when no component from the desk down to path is a symlink or junction."""
    try:
        relative = path.relative_to(desk)
    except ValueError:
        return False
    current = desk
    for part in relative.parts:
        current = current / part
        if is_redirected(current):
            return False
    return True


def _json(desk: Path, relative: str, max_bytes: int = MAX_JSON_BYTES):
    """Parsed JSON from a regular, unredirected desk file of bounded size; None otherwise."""
    path = desk / relative
    try:
        if not _contained(desk, path) or not regular_file(path) or path.stat().st_size > max_bytes:
            return None
        return json.loads(path.read_text(encoding='utf-8-sig'), parse_constant=lambda _: None)
    except (OSError, ValueError, RecursionError):
        return None


def _names(desk: Path, relative: str, dirs: bool):
    """Entry names only (never opened); None when the folder is missing, redirected or unreadable.
    Symlinked and junction entries are skipped."""
    folder = desk / relative
    if not _contained(desk, folder):
        return None
    try:
        with os.scandir(folder) as entries:
            names = []
            for entry in entries:
                if entry.is_symlink() or (hasattr(entry, 'is_junction') and entry.is_junction()):
                    continue
                if is_redirected(Path(entry.path)):
                    continue
                if entry.is_dir(follow_symlinks=False) if dirs else entry.is_file(follow_symlinks=False):
                    names.append(entry.name)
            return sorted(names)
    except OSError:
        return None


def _word(value, kind: str) -> str:
    return value if isinstance(value, str) and value in VOCAB[kind] else ('unknown' if value is None else 'other')


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value) -> list:
    return value if isinstance(value, list) else []


def order_number(value) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if NUMBER.fullmatch(text):
        return text
    match = ORDER_PATH.search(text)
    return match.group(1) if match else None


def complete_order(desk: Path, number: str) -> str:
    """'yes' (complete Yes order), 'no' (anything else readable), 'missing' or 'unreadable'."""
    path = desk / 'work-orders' / number / 'order.md'
    try:
        if not _contained(desk, path):
            return 'unreadable'
        if not path.exists():
            return 'missing'
        if not regular_file(path) or path.stat().st_size > MAX_ORDER_BYTES:
            return 'unreadable'
        answer, _ = order_header(path, number)  # reads at most 8 lines of 256 bytes
        if answer != 'yes':
            return 'no'
        with path.open('rb') as stream:
            stream.seek(max(0, path.stat().st_size - ORDER_TAIL_BYTES))
            lines = stream.read(ORDER_TAIL_BYTES).splitlines(keepends=True)
        return 'yes' if lines and lines[-1].rstrip(b'\r\n') == b'END OF ORDER' else 'no'
    except (OSError, ValueError):
        return 'unreadable'


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        fp.close()
        raise urllib.error.HTTPError(req.full_url, code, 'redirect refused', headers, None)


_MAILPIT = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def mailpit_ids(base: str, budget: float = MAILPIT_BUDGET_S) -> dict | None:
    """{'total','unread','ids'} from Mailpit's message list: GET only (nothing is marked read), no proxy,
    no redirects, one overall time budget. None when unreachable, slow or malformed."""
    ids, start, total, unread = set(), 0, 0, 0
    deadline = time.monotonic() + budget
    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            url = f'{base.rstrip("/")}/api/v1/messages?start={start}&limit=250'
            with _MAILPIT.open(url, timeout=remaining) as response:
                if response.status != 200 or response.geturl() != url:
                    return None
                page = json.loads(response.read(8_000_000), parse_constant=lambda _: None)
            if time.monotonic() > deadline:
                return None
            if not isinstance(page, dict) or type(page.get('total')) is not int or type(page.get('unread')) is not int:
                return None
            total, unread = max(0, page['total']), max(0, page['unread'])
            messages = _list(page.get('messages'))
            for message in messages:
                mid = _dict(message).get('MessageID')
                if isinstance(mid, str) and mid.strip().strip('<>').strip():
                    ids.add(mid.strip().strip('<>').strip())
            start += len(messages)
            if not messages or start >= total or start >= 10_000:
                break
    except Exception:  # noqa: BLE001  any failure leaves delivery unknown
        return None
    return {'total': total, 'unread': unread, 'ids': ids}


def _capture(desk: Path, number: str) -> dict | None:
    """Allowlist two original capture fields; never publish the rest of a manifest."""
    for folder in ITEM_FOLDERS:
        manifest = _json(desk, f'{folder}/{number}/source.json', max_bytes=16_384)
        if not isinstance(manifest, dict) or manifest.get('number') != number:
            continue
        source, stamp = manifest.get('source'), manifest.get('received_utc')
        if source not in ('mailpit', 'desk-drop') or not isinstance(stamp, str) or not CAPTURE_STAMP.fullmatch(stamp):
            continue
        try:
            datetime.fromisoformat(stamp.replace('Z', '+00:00'))
        except ValueError:
            continue
        return {'source': source, 'receivedAt': stamp}
    return None


def _items(desk, facts, counts, state):
    folders = {name: _names(desk, name, dirs=True) for name in ITEM_FOLDERS}
    state['no_work'] = set(folders.get('no-work') or [])
    state['unsealed'] = set(folders.get('inbox') or []) - set(folders.get('originals') or [])
    if any(v is not None for v in folders.values()):
        received = sorted({n for names in folders.values() if names for n in names if NUMBER.fullmatch(n)})
        facts['received'] = received
        counts['received'] = len(received)
        state['known'].update(received)
    for name, key in (('inbox', 'inboxWaiting'), ('no-work', 'noWork')):
        names = folders[name]
        counts[key] = None if names is None else sum(1 for n in names if NUMBER.fullmatch(n))
    senders = _names(desk, 'sender-records', dirs=False)
    counts['senderRecords'] = None if senders is None else len(senders)
    orders = _names(desk, 'work-orders', dirs=True)
    state['orders'] = None if orders is None else [n for n in orders if NUMBER.fullmatch(n)]
    state['known'].update(state['orders'] or [])


def _objectives(desk, facts, counts, state):
    objectives = _json(desk, 'current-objectives.json')
    if not (isinstance(objectives, dict) and objectives.get('schema') == 'ethos.current-objectives.v1'):
        return
    closed = [t for t in _list(objectives.get('closed_tasks')) if isinstance(t, dict)]
    parked = [t for t in _list(objectives.get('parked_tasks')) if isinstance(t, dict)]
    closed_orders = {n for n in (order_number(t.get('order')) for t in closed) if n}
    held = {n for n in (order_number(t.get('order')) for t in parked) if n}
    run = _dict(objectives.get('run'))
    who = run.get('set_by') if isinstance(run.get('set_by'), str) else ''
    set_by = next((p for p in ('owner', 'role', 'monitor', 'timer', 'setup', 'local-operator')
                   if who == p or who.startswith(p + ':')), 'other' if who else 'unknown')
    task = objectives.get('current_task') if isinstance(objectives.get('current_task'), dict) else None
    item = order_number(task.get('order')) if task else None
    current = {'item': item, 'state': _word(task.get('state'), 'task')} if task else None
    if item:
        held.add(item)
    if run.get('owner_hold') is True or (run.get('enabled') is False and set_by == 'owner'):
        run_state, phase = 'owner-stop', {'phase': 'stopped.owner', 'item': None}
    elif run.get('enabled') is False:
        run_state, phase = 'off', {'phase': 'stopped', 'item': None}
        # A role may rest between orders with Run off. Preserve the actual
        # switch state in the summary; paint only the attested worker activity.
        if idle_pause(run) and not timer_blocks_new_work(run):
            if task is None:
                phase = {'phase': 'idle', 'item': None}
            elif task.get('state') == 'waiting':
                phase = {'phase': 'waiting', 'item': item}
    elif run.get('enabled') is True:
        run_state = 'on'
        phase = ({'phase': 'waiting' if task.get('state') == 'waiting' else 'working', 'item': item}
                 if task else {'phase': 'idle', 'item': None})
    else:
        run_state, phase = 'unknown', None
    timer = run_timer_state(run)
    left = timer.get('remaining_seconds')
    state['timer'] = {'state': timer['state'] if timer['state'] in TIMER_WORDS else 'unknown',
                      'minutesRemaining': (math.ceil(left / 60) if type(left) is int
                                           and timer['state'] in ('running', 'draining') else None)}
    # Business closure is authoritative for the queue and summary, NOT for
    # the paper going out. The projection joins it to an actual outcome below.
    if phase:
        facts['activity'] = phase
    counts.update(completed=len(closed_orders), closedTasks=len(closed), parkedTasks=len(parked))
    state.update(objectives=True, closed=closed_orders, held=held, run=(run_state, set_by), current=current)


def _queue(desk, facts, counts, state):
    if state['orders'] is None:
        return
    results = {n: complete_order(desk, n) for n in state['orders']}
    ready = [n for n, r in results.items() if r == 'yes']
    counts.update(ordersWritten=len(state['orders']), ordersReady=len(ready),
                  ordersUnreadable=sum(1 for r in results.values() if r == 'unreadable'))
    if state['objectives']:
        # Intake may finish writing order.md while its native turn still owns the
        # capture. Don't print a tray sheet until the collector seals that handoff.
        pending = [n for n in ready if n not in state['closed'] and n not in state['held']
                   and n not in state['unsealed']]
        facts['workerQueue'] = {'queueId': QUEUE,
                                'pending': [{'submission': n, 'item': n, 'revision': 1} for n in pending]}
        counts['pending'] = len(pending)


def _reviews(desk, facts, counts, state):
    notes = _names(desk, 'review-pile', dirs=False)
    if notes is None:
        return
    seen, reviews = {}, []
    for name in notes:
        match = re.match(r'([0-9]+)-', name)
        group = match.group(1) if match and match.group(1) in state['known'] else 'desk'
        seen[group] = seen.get(group, 0) + 1
        reviews.append(f'r-{group}-{seen[group]}')
    facts['reviews'] = reviews
    counts['reviews'] = len(reviews)


def _unique_proof(desk, number, destination) -> bool:
    """As run_report: a reply counts as sent only with a current unique destination record whose raw
    destination copy (saved by reply.py check) is still the file it recorded."""
    destination = _dict(destination)
    path = f'output/replies/{number}-destination.eml'
    if destination.get('unique') is not True or destination.get('copy') != path:
        return False
    body = _bounded_file_bytes(desk, desk / path, MAX_DESK_FILE_BYTES)
    return body is not None and hashlib.sha256(body).hexdigest() == destination.get('sha256')


def _registered_report(desk, number, entry):
    """Exact ledger submission. A report alone cannot stand in for a required email."""
    reply_state = _dict(entry.get('reply')).get('state')
    local_only = (entry.get('route') == 'desk-drop' and reply_state in (None, 'none', 'not-requested')
                  or entry.get('route') == 'email' and reply_state in ('not-requested', 'not-possible'))
    stamp = _iso(entry.get('report_registered_at'))
    if local_only and stamp and desk_file(desk, 'report', number, entry.get('report')):
        return stamp
    return None


def _calendar_replies(desk, eligible):
    requests = _dict(_json(desk, 'output/calendar/requests.json'))
    if type(requests.get('version')) is not int or requests['version'] != 1:
        return set()
    answers = set()
    for number, entry in _dict(requests.get('orders')).items():
        if number not in eligible or _dict(entry).get('status') not in ('conflict', 'invalid'):
            continue
        reply = _dict(entry.get('reply'))
        receipt = _dict(_json(desk, f'output/calendar/replies/{number}-receipt.json', max_bytes=4096))
        if (reply.get('state') == 'sent' and receipt.get('verified') is True and receipt.get('version') == 1
                and receipt.get('order') == number and isinstance(reply.get('reply_message_id'), str)
                and receipt.get('reply_message_id') == reply['reply_message_id']
                and isinstance(reply.get('body_sha256'), str) and re.fullmatch(r'[0-9a-f]{64}', reply['body_sha256'])
                and receipt.get('body_sha256') == reply['body_sha256'] and _iso(receipt.get('at'))):
            answers.add(number)
    return answers


def _ledger(desk, facts, counts, state):
    ledger = _json(desk, 'output/receiving-ledger.json')
    if not isinstance(ledger, dict):
        return
    orders_map, shipments = _dict(ledger.get('orders')), _dict(ledger.get('shipments'))
    states = {'sent': 0, 'uncertain': 0, 'pending': 0, 'not-sent': 0, 'none': 0}
    replies, matched = {}, 0
    for number, key in orders_map.items():
        if not (isinstance(number, str) and number in state['known']):
            continue
        matched += 1
        shipment = _dict(shipments.get(key)) if isinstance(key, str) else {}
        matches = [e for e in _list(shipment.get('submissions')) if isinstance(e, dict) and e.get('order') == number]
        entry = matches[0] if len(matches) == 1 else {}
        reply = _dict(entry.get('reply'))
        receipt = reply.get('reply_message_id')
        receipt = receipt.strip().strip('<>').strip() if isinstance(receipt, str) else ''
        if reply.get('state') == 'sent' and receipt and _unique_proof(desk, number, reply.get('destination')):
            replies[number] = receipt
            states['sent'] += 1
        elif reply.get('state') in ('sent', 'accepted', 'duplicate') or (
                reply.get('state') == 'not-sent' and reply.get('release_contested')):
            states['uncertain'] += 1   # not proven unique at the destination now, or a release check contested
        elif reply.get('state') in ('pending', 'not-sent'):
            states[reply['state']] += 1
        else:
            states['none'] += 1
        if number in state['closed'] and (number in replies or _registered_report(desk, number, entry)):
            state['outcomes'].add(number)
    facts['dispatched'] = sorted(f't-{n}' for n in replies)
    state['replies'] = replies
    counts.update(ledgerOrders=matched, ledgerUnmatched=len(orders_map) - matched, shipments=len(shipments),
                  repliesSent=states['sent'], repliesUncertain=states['uncertain'],
                  repliesPending=states['pending'], repliesNotSent=states['not-sent'], repliesNone=states['none'])


def _mailpit(mailpit, facts, state):
    found = mailpit_ids(mailpit)
    state['mail']['reachable'] = found is not None
    if found is not None:
        state['mail'].update(total=found['total'], unread=found['unread'])
        if 'dispatched' in facts and state['replies'] is not None:
            delivered = sorted(f't-{n}' for n, mid in state['replies'].items() if mid in found['ids'])
            facts['delivered'] = delivered
            state['mail']['repliesFound'] = len(delivered)


INTAKE_ACTIVITY_TTL = 22  # seconds; keep the optional indication bounded to verified evidence


def _monitor(desk, state, facts):
    monitor = _json(desk, '.monitor/monitor.json')
    supervisor = _json(desk, '.monitor/supervisor.json')
    receipts = _dict(_json(desk, '.monitor/state.json')).get('receipts')
    out = state['monitor']
    if isinstance(monitor, dict):
        records = _dict(monitor.get('records'))
        attention = 0
        for role in ('worker', 'intake'):
            record = _dict(records.get(role))
            state['roles'][role] = {'execution': _word(record.get('execution'), 'execution'),
                                    'lastAction': _word(record.get('action'), 'action')}
            attention += len(_list(record.get('attention')))
        out.update(state=_word(monitor.get('state'), 'process'), attention=attention)
        at = monitor.get('at')
        if type(at) in (int, float) and math.isfinite(at):
            out['ageSeconds'] = max(0, min(10**9, int(time.time() - at)))
        intake = _dict(records.get('intake'))
        activity = _dict(intake.get('intake_activity'))
        phase, item, seen = activity.get('phase'), activity.get('item'), activity.get('at')
        now = time.time()
        if (monitor.get('state') == 'running' and monitor.get('guarded') is True
                and phase in ('reading', 'waiting', 'checked') and isinstance(item, str) and NUMBER.fullmatch(item)
                and intake.get('execution') in (('active', 'unknown') if phase == 'reading' else ('idle',))
                and type(at) in (int, float) and math.isfinite(at) and 0 <= now-at < INTAKE_ACTIVITY_TTL
                and type(seen) in (int, float) and math.isfinite(seen) and 0 <= now-seen < INTAKE_ACTIVITY_TTL
                and seen <= at
                and state['run'][0] not in ('owner-stop', 'unknown')
                and _dict(facts.get('activity')).get('phase') not in ('stopped', 'stopped.owner')
                and item in facts.get('received', ())
                and _capture(desk, item) is not None
                and (phase != 'waiting' or item in (_names(desk, 'inbox', dirs=True) or ())
                     and complete_order(desk, item) not in ('yes', 'no'))):
            flagged = any(review.startswith(f'r-{item}-') for review in facts.get('reviews', []))
            state['intake_activity'] = {'phase': 'flagged' if flagged else phase, 'item': item,
                                        'observedUntil': utc_stamp(int((seen+INTAKE_ACTIVITY_TTL)*1000))}
    if isinstance(supervisor, dict):
        out['supervisor'] = _word(supervisor.get('state'), 'process')
    if isinstance(receipts, dict):
        out['parked'] = sum(1 for r in receipts.values() if isinstance(r, dict) and r.get('parked'))


def read_desk(desk: Path, mailpit: str | None = None, *, captures: dict | None = None,
              capture_seen: set | None = None) -> tuple[dict, dict]:
    """(facts, summary). Facts use only the viewer's v2 vocabulary. Each source is read on its own:
    a missing, redirected or malformed source leaves only its own facts out (a failing step is named
    in summary['unreadable']); nothing is guessed."""
    facts, counts, unreadable = {}, {}, []
    state = {'known': set(), 'orders': None, 'objectives': False, 'closed': set(), 'held': set(),
             'outcomes': set(), 'no_work': set(), 'intake_activity': None,
             'run': ('unknown', 'unknown'), 'current': 'unknown', 'replies': None,
             'timer': {'state': 'unknown', 'minutesRemaining': None},
             'mail': {'checked': bool(mailpit), 'reachable': None, 'total': None, 'unread': None,
                      'repliesFound': None},
             'roles': {'director': 'unknown', 'continuity': 'unknown', 'worker': 'unknown', 'intake': 'unknown'},
             'monitor': {'state': 'unknown', 'ageSeconds': None, 'supervisor': 'unknown', 'attention': None,
                         'parked': None}}
    steps = [('items', lambda: _items(desk, facts, counts, state)),
             ('objectives', lambda: _objectives(desk, facts, counts, state)),
             ('orders', lambda: _queue(desk, facts, counts, state)),
             ('reviews', lambda: _reviews(desk, facts, counts, state)),
             ('ledger', lambda: _ledger(desk, facts, counts, state)),
             ('mailpit', lambda: mailpit and _mailpit(mailpit, facts, state)),
             ('monitor', lambda: _monitor(desk, state, facts))]
    for name, step in steps:
        kept_facts, kept_counts = json.dumps(facts), dict(counts)
        try:
            step()
        except Exception:  # noqa: BLE001  one bad source never takes down the others
            facts.clear()
            facts.update(json.loads(kept_facts))
            counts.clear()
            counts.update(kept_counts)
            unreadable.append(name)
    if state['objectives']:
        eligible = (state['closed'] & state['known']) - state['held'] - state['no_work']
        calendar = read_desk_calendar(desk)
        bookings = {event['order_id'] for event in calendar['events']}
        facts['completed'] = sorted(eligible & (state['outcomes'] | bookings | _calendar_replies(desk, eligible)))
    run_state, set_by = state['run']
    summary = {
        'profile': SUMMARY_PROFILE, 'controls': CONTROLS_NOTE,
        'run': {'state': run_state, 'setBy': set_by},
        'runTimer': state['timer'],
        'currentTask': state['current'] if state['objectives'] else 'unknown',
        'counts': counts, 'roles': state['roles'], 'monitor': state['monitor'], 'mailpit': state['mail'],
        'unreadable': unreadable,
    }
    if state['intake_activity']:
        summary['intakeActivity'] = state['intake_activity']
    if captures is not None:
        for number in facts.get('received', [])[-IDENTITY_WINDOW:]:
            if number in (capture_seen or set()):
                continue
            capture = _capture(desk, number)
            if capture is not None:
                captures[number] = capture
    return facts, summary


# ---------------------------------------------------------------- work list and desk files (read only)

EARLIEST_STAMP_S = 1_577_836_800  # 2020-01-01T00:00:00Z: an earlier desk stamp is a unit or clock error


def _iso(value) -> str | None:
    """A source stamp (epoch seconds, or ISO text in UTC) as YYYY-MM-DDTHH:MM:SS.mmmZ; None otherwise."""
    if type(value) in (int, float) and math.isfinite(value) and EARLIEST_STAMP_S <= value < 10**11:
        return utc_stamp(int(round(value * 1000)))
    if isinstance(value, str) and CAPTURE_STAMP.fullmatch(value):
        try:
            moment = datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            return None
        return utc_stamp(int(round(moment.timestamp() * 1000))) if moment.timestamp() >= EARLIEST_STAMP_S else None
    return None


def desk_file_pattern(kind: str, number: str) -> re.Pattern | None:
    """The only shape a desk file of this kind and item may have (desk-relative, forward slashes)."""
    n = re.escape(number)
    if re.fullmatch(r'attachment-[1-9]', kind):
        return re.compile(rf'originals/{n}/attachments/{ATTACHMENT_NAME}')
    shape = {'message': rf'(?:originals|no-work|inbox)/{n}/message\.eml',
             'ticket': rf'(?:originals|no-work)/{n}/ticket\.md',
             'order': rf'work-orders/{n}/order\.md',
             'slip': rf'work-orders/{n}/packing-slip(?:-[A-Za-z0-9_-]{{1,64}})?\.csv',
             'report': r'output/receiving-report-PO-[A-Za-z0-9_-]{1,64}\.md',
             'reply': rf'output/replies/{n}\.eml'}.get(kind)
    return re.compile(shape) if shape else None


def desk_file(desk: Path, kind: str, number: str, relative) -> Path | None:
    """The desk file, only when it has its kind's exact shape, lies in the desk with no symlink or
    junction on the way, and is a single-link regular file within the size cap."""
    pattern = desk_file_pattern(kind, number) if NUMBER.fullmatch(number or '') else None
    if pattern is None or not isinstance(relative, str) or not pattern.fullmatch(relative):
        return None
    path = desk / relative
    try:
        if not _contained(desk, path) or not regular_file(path) or not inside(path.resolve(), desk.resolve()):
            return None
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_DESK_FILE_BYTES:
            return None
    except (OSError, ValueError, RuntimeError):
        return None
    return path


def read_desk_file(desk: Path, kind: str, number: str, relative) -> bytes | None:
    """The bytes of desk_file's path, read through one handle that is checked to be the same single-link
    regular file the path check saw (no swap between the check and the read), at most the size cap."""
    path = desk_file(desk, kind, number, relative)
    if path is None:
        return None
    return _bounded_file_bytes(desk, path, MAX_DESK_FILE_BYTES)


def _bounded_file_bytes(desk: Path, path: Path, limit: int) -> bytes | None:
    """Guard both path and opened handle; refuse redirected components and multiple links."""
    try:
        seen = path.lstat()
        if (not _contained(desk, path) or not stat.S_ISREG(seen.st_mode)
                or seen.st_nlink != 1 or seen.st_size > limit):
            return None
        flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
        fd = os.open(path, flags)
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if (not _contained(desk, path) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit
                or (info.st_ino, info.st_dev) != (seen.st_ino, seen.st_dev)):
            return None
        chunks, left = [], limit + 1
        while left > 0:
            chunk = os.read(fd, min(left, 1 << 16))
            if not chunk:
                break
            chunks.append(chunk)
            left -= len(chunk)
        body = b''.join(chunks)
        return body if len(body) <= limit else None
    except OSError:
        return None
    finally:
        os.close(fd)


def read_desk_calendar(desk: Path) -> dict:
    """Project calendar/invite.py's version-1 store. Never substitute booked-looking rows from jobs or mail."""
    unavailable = {'status': 'unavailable', 'events': []}
    path = desk / 'output' / 'calendar' / 'calendar.json'
    try:
        if not desk.is_dir() or is_redirected(desk) or not _contained(desk, path):
            return unavailable
        try:
            path.lstat()
        except FileNotFoundError:
            # No calendar is written until the first booking. A non-directory ancestor is not an empty desk.
            if any(p.exists() and not p.is_dir() for p in (path.parent, path.parent.parent)):
                return unavailable
            return {'status': 'ready', 'events': []}
        body = _bounded_file_bytes(desk, path, MAX_CALENDAR_BYTES)
        if body is None:
            return unavailable
        data = json.loads(body.decode('utf-8-sig'))
        if (not isinstance(data, dict) or type(data.get('version')) is not int or data['version'] != 1
                or not isinstance(data.get('events'), list) or len(data['events']) > MAX_CALENDAR_EVENTS):
            return unavailable
        events = []
        for row in data['events']:
            if not isinstance(row, dict):
                return unavailable
            for field, limit in (('id', 128), ('title', 120), ('timezone', 128), ('order_id', 9),
                                 ('start_utc', 20), ('end_utc', 20)):
                value = row.get(field)
                if (not isinstance(value, str) or not 0 < len(value) <= limit or not value.strip()
                        or (field != 'title' and not value.isprintable())):
                    return unavailable
            title = ''.join(c for c in row['title']
                            if c in '\u200c\u200d' or unicodedata.category(c) not in ('Cc', 'Cf', 'Cs')).strip()
            start, end = row['start_utc'], row['end_utc']
            if not NUMBER.fullmatch(row['order_id']) or not all(len(t) == 20 and STAMP.fullmatch(t) for t in (start, end)):
                return unavailable
            if datetime.fromisoformat(end[:-1]) <= datetime.fromisoformat(start[:-1]):
                return unavailable
            events.append({**{k: row[k] for k in ('start_utc', 'end_utc', 'timezone', 'order_id')},
                           'title': title or 'Untitled event'})
        return {'status': 'ready', 'events': sorted(events, key=lambda e: (e['start_utc'], e['order_id']))}
    except (OSError, ValueError, RecursionError):
        return unavailable


def _receipt(receipt) -> dict:
    """A monitor wake receipt's own times: dispatched (woken) and settled, plus fixed words."""
    receipt = _dict(receipt)
    out = {}
    woken, settled = _iso(receipt.get('at')), _iso(receipt.get('settled_at'))
    if woken:
        out['wokenAt'] = woken
    if receipt.get('settled') is True and settled:
        out['settledAt'] = settled
    if receipt.get('parked'):
        out['state'] = 'parked'
    elif receipt.get('settled') is True and settled:  # settled is claimed only with its own valid time
        out['state'] = 'settled'
    elif receipt.get('started') is True:
        out['state'] = 'working'
    elif woken:
        out['state'] = 'woken'
    if type(receipt.get('attempts')) is int and receipt['attempts'] >= 0:
        out['attempts'] = min(receipt['attempts'], 10**6)
    return out


def _ledger_entries(desk: Path) -> dict:
    ledger = _json(desk, 'output/receiving-ledger.json')
    entries = {}
    if not isinstance(ledger, dict):
        return entries
    shipments = _dict(ledger.get('shipments'))
    for number, key in _dict(ledger.get('orders')).items():
        if not (isinstance(number, str) and NUMBER.fullmatch(number) and isinstance(key, str)):
            continue
        matches = [entry for entry in _list(_dict(shipments.get(key)).get('submissions'))
                   if isinstance(entry, dict) and entry.get('order') == number]
        if len(matches) == 1:
            entries[number] = matches[0]
    return entries


def _files(desk: Path, number: str, folder: str | None, entry: dict) -> dict:
    """{kind: desk-relative path} for the files of this item that exist and pass desk_file."""
    files = {}

    def offer(kind, relative):
        # A cheap listing check; desk_file checks the whole path again when the file is served.
        pattern = desk_file_pattern(kind, number)
        if kind in files or not isinstance(relative, str) or not pattern.fullmatch(relative):
            return
        try:
            info = os.lstat(desk / relative)
        except OSError:
            return
        if stat.S_ISREG(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400                 and info.st_size <= MAX_DESK_FILE_BYTES:
            files[kind] = relative

    if folder:
        offer('message', f'{folder}/{number}/message.eml')
        offer('ticket', f'{folder}/{number}/ticket.md')
    attachments = [n for n in (_names(desk, f'originals/{number}/attachments', dirs=False) or [])
                   if re.fullmatch(ATTACHMENT_NAME, n)]
    for index, name in enumerate(attachments[:9], 1):
        offer(f'attachment-{index}', f'originals/{number}/attachments/{name}')
    offer('order', f'work-orders/{number}/order.md')
    offer('slip', entry.get('slip'))
    if 'slip' not in files:  # no ledger entry yet: the one slip Intake wrote beside the order
        slips = [n for n in (_names(desk, f'work-orders/{number}', dirs=False) or []) if n.startswith('packing-slip')]
        if len(slips) == 1:
            offer('slip', f'work-orders/{number}/{slips[0]}')
    offer('report', entry.get('report'))
    offer('reply', _dict(entry.get('reply')).get('copy'))
    return files


def read_work_list(desk: Path, captures: dict | None = None, *, item_numbers=None) -> tuple[list, dict]:
    """(rows, files). One row per item number (newest first): only source-backed stamps and fixed words.
    files maps number -> {kind: desk-relative path} for the /desk-file route; it is never published."""
    captures = {} if captures is None else captures
    folders = {name: _names(desk, name, dirs=True) or [] for name in ITEM_FOLDERS}
    orders = set(n for n in (_names(desk, 'work-orders', dirs=True) or []) if NUMBER.fullmatch(n))
    numbers = {n for names in folders.values() for n in names if NUMBER.fullmatch(n)} | orders
    entries = _ledger_entries(desk)
    receipts = _dict(_dict(_json(desk, '.monitor/state.json')).get('receipts'))
    objectives = _json(desk, 'current-objectives.json')
    objectives = objectives if isinstance(objectives, dict) else {}
    closed = {order_number(_dict(t).get('order')) for t in _list(objectives.get('closed_tasks'))}
    parked = {order_number(_dict(t).get('order')) for t in _list(objectives.get('parked_tasks'))}
    task = _dict(objectives.get('current_task'))
    current = order_number(task.get('order'))
    run = _dict(objectives.get('run'))
    stopped = run.get('owner_hold') is True or (run.get('enabled') is False and
              not (idle_pause(run) and not timer_blocks_new_work(run) and task.get('state') == 'waiting'))
    rows, files = [], {}
    # Batch accounting requests its exact (bounded) item numbers; the human UI
    # retains held and active items before filling the remaining newest rows.
    if item_numbers is not None:
        selected = numbers.intersection(item_numbers)
    else:
        priority = numbers & (parked | {current})
        selected = sorted(priority, reverse=True)[:MAX_WORK_ROWS]
        selected += sorted(numbers - priority, reverse=True)[:MAX_WORK_ROWS - len(selected)]
    for number in sorted(selected, reverse=True):
        folder = next((name for name in ('originals', 'no-work', 'inbox') if number in folders[name]), None)
        row = {'number': number}
        if number not in captures:
            capture = _capture(desk, number)
            if capture is not None:
                captures[number] = capture
        capture = captures.get(number)
        if capture and _iso(capture['receivedAt']):
            row['inAt'] = _iso(capture['receivedAt'])
            row['source'] = 'email' if capture['source'] == 'mailpit' else 'desk-drop'
        for role, key in (('intake', f'intake:{number}'), ('worker', f'worker:order:{number}')):
            if key in receipts:
                row[role] = _receipt(receipts[key])
        entry = entries.get(number, {})
        reply = _dict(entry.get('reply'))
        delivered = _dict(reply.get('proven_delivery'))
        item_files = _files(desk, number, folder, entry)
        if (reply.get('state') == 'sent' and _unique_proof(desk, number, reply.get('destination'))
                and type(delivered.get('proven')) is int and delivered['proven'] >= 1 and _iso(delivered.get('at'))):
            row['outAt'], row['outBasis'] = _iso(delivered['at']), 'reply-delivered'
        elif (report_at := _registered_report(desk, number, entry)) is not None:
            row['outAt'], row['outBasis'] = report_at, 'report-registered'
        # Never display an impossible OUT-before-IN after a system clock rollback.
        if 'outAt' in row and 'inAt' in row and row['outAt'] < row['inAt']:
            row.pop('outAt')
            row.pop('outBasis')
        if folder == 'no-work':
            row['state'] = 'no-work'
        elif number in closed:
            row['state'] = 'done'
        elif number in parked:
            row['state'] = 'held'
        elif number == current:
            row['state'] = 'held' if stopped else 'waiting' if task.get('state') == 'waiting' else 'working'
        elif number in orders:
            row['state'] = 'ordered'
        else:
            row['state'] = 'received'
        row['files'] = sorted(item_files)
        files[number] = item_files
        rows.append(row)
    return rows, files


# ---------------------------------------------------------------- publication

def utc_stamp(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.') + f'{ms % 1000:03d}Z'


def assert_clean(value, path='$') -> None:
    """Refuse anything that is not an identifier, a timestamp, a number or fixed text."""
    if isinstance(value, dict):
        for key, inner in value.items():
            if not IDENT.fullmatch(str(key)):
                raise ValueError(f'unexpected key at {path}')
            assert_clean(inner, f'{path}.{key}')
    elif isinstance(value, list):
        for index, inner in enumerate(value):
            assert_clean(inner, f'{path}[{index}]')
    elif isinstance(value, str):
        if value in FIXED_TEXT:
            return
        if any(bad in value for bad in FORBIDDEN) or not (IDENT.fullmatch(value) or STAMP.fullmatch(value) or CAPTURE_STAMP.fullmatch(value)):
            raise ValueError(f'refusing non-vocabulary text at {path}')
    elif not (value is None or isinstance(value, (bool, int, float))):
        raise ValueError(f'unexpected value at {path}')


class Publisher:
    """Covering snapshots and a bounded tail of newly observed receipt occurrences.

    Heartbeats retain the same packets, so a second reader or summary request cannot
    consume an arrival before the Viewer polls. Cold readers reconstruct quietly.
    """

    def __init__(self, run: str = DEFAULT_RUN, seq: int = 0, facts: dict | None = None, last_ms: int = 0):
        self.run, self.seq, self.facts, self.last_ms = run, seq, facts, last_ms
        self.base_run = re.sub(r'-r[0-9]+$', '', run)
        self.high = {k: set(facts[k]) for k in CUMULATIVE if facts and k in facts}
        self.queue_seen = {e['submission'] for e in (facts or {}).get('workerQueue', {}).get('pending', [])}
        self.queue_now = set(self.queue_seen)
        self.restarted = False
        self.window_floor = None
        self.window_closed = None
        self.late_outcomes = set()
        self.packets = ([{'kind': 'snapshot', 'seq': seq, 'facts': json.loads(json.dumps(facts))}]
                        if facts is not None else [])

    @classmethod
    def resume(cls, previous, run: str):
        """Continue a prior --out file's run and sequence when it is ours and well formed."""
        try:
            packet = previous['packets'][-1]
            if (previous['profile'] == PROFILE and previous['producer'] == PRODUCER and
                    previous['scope'] == scope_for(previous['scope']['run']) and
                    re.fullmatch(re.escape(run) + r'(-r[0-9]+)?', previous['scope']['run']) and
                    packet['kind'] == 'snapshot' and isinstance(packet['facts'], dict)):
                last = int(datetime.fromisoformat(previous['generatedAt'].replace('Z', '+00:00')).timestamp() * 1000)
                publisher = cls(previous['scope']['run'], int(packet['seq']), packet['facts'], last)
                packets = previous['packets']
                if (1 <= len(packets) <= MAX_PUBLICATION_PACKETS and packets[0]['kind'] == 'snapshot'
                        and all(type(row.get('seq')) is int for row in packets)
                        and all(a['seq'] < b['seq'] for a, b in zip(packets, packets[1:]))):
                    assert_clean(packets)
                    publisher.packets = json.loads(json.dumps(packets))
                    publisher._trim_tail()
                return publisher
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            pass
        return cls(run)

    def _next_run(self) -> str:
        """A restart suffix that is new even for two restarts in the same second."""
        previous = re.search(r'-r([0-9]+)$', self.run)
        stamp = max(time.time_ns() // 1_000_000, int(previous.group(1)) + 1 if previous else 0)
        return f'{self.base_run}-r{stamp}'

    def _regressed(self, facts: dict) -> bool:
        for key in CUMULATIVE:
            if key in facts and key in self.high and not self.high[key] <= set(facts[key]):
                return True
        pending = {e['submission'] for e in facts.get('workerQueue', {}).get('pending', [])}
        exited = self.queue_seen - self.queue_now
        return 'workerQueue' in facts and bool(pending & exited)

    def _trim_tail(self) -> None:
        # A packet-count limit alone can exceed the reader's history budget
        # when each full snapshot contains many completed items. Retain whole
        # checkpoint intervals and bound their aggregate evidence and bytes.
        def members(packet):
            values = packet.get('facts', {})
            return (sum(len(value) for value in values.values() if isinstance(value, list))
                    + len(values.get('workerQueue', {}).get('pending', [])))
        while len(self.packets) > 1 and (
                len(self.packets) > MAX_PUBLICATION_PACKETS or
                sum(members(packet) for packet in self.packets) > MAX_PUBLICATION_MEMBERS or
                len(json.dumps(self.packets).encode()) > MAX_PUBLICATION_BYTES):
            start = next(i for i, packet in enumerate(self.packets[1:], 1)
                         if packet['kind'] == 'snapshot')
            self.packets = self.packets[start:]

    def _window(self, facts):
        """Keep exact full-desk counts, bounded recent named evidence, and complete queue/review
        facets or none. Never claim that a prefix represents the whole queue. Leave room for
        multiple reducer namespaces (item, submission, transfer, review) and retained history."""
        ids = {v.removeprefix('t-') for k in CUMULATIVE for v in facts.get(k, [])}
        floor = self.window_floor
        if floor and ids and max(ids) < floor:  # emptied/replaced source
            floor = None
        recent = sorted(n for n in ids if floor is None or n >= floor)
        if len(recent) > IDENTITY_WINDOW:
            floor = recent[-WINDOW_RESTART_KEEP]
        if floor != self.window_floor:
            self.late_outcomes.clear()
        self.window_floor = floor
        compact = dict(facts)
        totals = {k: len(facts[k]) for k in ('received', 'completed') if k in facts}
        if floor is not None:
            closed = set(facts.get('completed', []))
            if self.window_closed is not None:
                self.late_outcomes.update(n for n in closed - self.window_closed if n < floor)
            self.late_outcomes.intersection_update(closed)
            if len(self.late_outcomes) > WINDOW_RESTART_KEEP:
                self.late_outcomes = set(sorted(self.late_outcomes)[-WINDOW_RESTART_KEEP:])
            for k in CUMULATIVE:
                if k in facts:
                    compact[k] = [v for v in facts[k] if v.removeprefix('t-') >= floor or
                                  (k == 'completed' and v in self.late_outcomes)]
        if 'completed' in facts:
            self.window_closed = set(facts['completed'])
        if len(facts.get('workerQueue', {}).get('pending', [])) > IDENTITY_WINDOW:
            compact.pop('workerQueue')
        if len(facts.get('reviews', [])) > IDENTITY_WINDOW // 2:
            compact.pop('reviews')
        return compact, totals if floor is not None else None

    def publish(self, facts: dict, now_ms: int | None = None, *, captures: dict | None = None) -> dict:
        facts, totals = self._window(facts)
        if facts != self.facts:
            additions = (set(facts.get('received', [])) - self.high.get('received', set())
                         if self.facts is not None and 'received' in self.high else set())
            if self.facts is not None and self._regressed(facts):
                self.run, self.seq, self.high, self.queue_seen = self._next_run(), 0, {}, set()
                self.restarted = True
                self.packets, additions = [], set()
            for number in sorted(additions):
                self.seq += 1
                event = {'kind': 'event', 'seq': self.seq, 'type': 'received', 'item': number}
                capture = (captures or {}).get(number)
                if capture is not None:
                    event['capture'] = capture
                self.packets.append(event)
            self.seq += 1
            self.facts = json.loads(json.dumps(facts))
            self.packets.append({'kind': 'snapshot', 'seq': self.seq, 'facts': self.facts})
            self._trim_tail()
            for key in CUMULATIVE:
                if key in facts:
                    self.high[key] = self.high.get(key, set()) | set(facts[key])
            if 'workerQueue' in facts:
                self.queue_now = {e['submission'] for e in facts['workerQueue']['pending']}
                self.queue_seen |= self.queue_now
        now_ms = max(int(time.time() * 1000) if now_ms is None else now_ms, self.last_ms + 1)
        self.last_ms = now_ms
        publication = {'profile': PROFILE, 'provenance': 'producer', 'producer': PRODUCER,
                       'generatedAt': utc_stamp(now_ms), 'expiresAt': utc_stamp(now_ms + LIFETIME_S * 1000),
                       'recheckpoint': True, 'version': VERSION, 'scope': scope_for(self.run),
                       'packets': json.loads(json.dumps(self.packets))}
        if totals:
            publication['deskTotals'] = totals
        assert_clean(publication)
        return publication


def scope_for(run: str) -> dict:
    return {'source': SOURCE, 'run': run, 'worker': WORKER, 'queue': QUEUE}


def source_settings(run: str) -> dict:
    """The viewer's observation-source.json for this producer and run."""
    return {'enabled': True, 'endpoint': ENDPOINT, 'provenance': 'producer', 'producer': PRODUCER,
            'version': VERSION, 'scope': scope_for(run)}


# ---------------------------------------------------------------- guards and output

def inside(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


def check_mailpit(url: str | None) -> str | None:
    if not url:
        return None
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or '').strip('[]')
    if parts.scheme != 'http' or host not in LOOPBACK or parts.path not in ('', '/') or parts.query:
        raise ValueError('--mailpit must be http://127.0.0.1:PORT or http://[::1]:PORT')
    return url.rstrip('/')


def check_bind(host: str) -> str:
    try:
        address = ipaddress.ip_address(host.strip('[]'))
    except ValueError:
        raise ValueError('--host must be a numeric loopback address (127.0.0.1 or ::1)') from None
    if str(address) not in LOOPBACK:
        raise ValueError('refusing a non-loopback bind; use 127.0.0.1 or ::1')
    return str(address)


def write_atomic(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, indent=1, sort_keys=False) + '\n'
    handle, temp = tempfile.mkstemp(prefix='.desk-view-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            stream.write(text)
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


# ---------------------------------------------------------------- loopback server

CONTENT_TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
                 '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
                 '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg',
                 '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml',
                 '.md': 'text/plain; charset=utf-8', '.txt': 'text/plain; charset=utf-8',
                 '.ico': 'image/x-icon', '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg'}


class DeskView:
    """Shared, cached state for the server: one rebuild per CACHE_S at most."""

    def __init__(self, desk: Path, mailpit: str | None, run: str):
        self.desk, self.mailpit = desk, mailpit
        # A reconnect must distinguish replacing the desk from restarting its
        # server. Never expose its filesystem path; a replacement directory at
        # the same pathname is a different desk. CLI file exports keep --run.
        info = desk.stat()
        identity = f'{os.path.normcase(str(desk.resolve()))}|{info.st_dev}|{info.st_ino}|{getattr(info, "st_birthtime_ns", "")}'
        stable = hashlib.sha256(identity.encode()).hexdigest()[:24]
        self.publisher = Publisher(f'hd-{stable}-g{secrets.token_hex(8)}')
        self.lock = threading.Lock()
        self.built_at, self.texts = 0.0, None
        self.files, self.work_captures, self.work_at, self.work_text = {}, {}, 0.0, None

    def _work_list(self, generated_at: str) -> bytes:
        """The work list, or an empty one marked unreadable; it never takes the other routes down."""
        try:
            rows, self.files = read_work_list(self.desk, self.work_captures)
            work = {'profile': WORK_LIST_PROFILE, 'generatedAt': generated_at, 'rows': rows, 'unreadable': False}
            assert_clean(work)
        except Exception:  # noqa: BLE001  an unreadable desk is never served as invented rows
            self.files = {}
            work = {'profile': WORK_LIST_PROFILE, 'generatedAt': generated_at, 'rows': [], 'unreadable': True}
        return json.dumps(work).encode()

    def desk_file(self, number: str, kind: str) -> tuple[bytes, str] | None:
        """(bytes, suffix) of a file the current work list published, checked again and read through one
        handle when served. A listing younger than WORK_LIST_S is reused, so file requests do not rebuild
        the desk under the lock."""
        with self.lock:
            fresh = self.work_text is not None and time.monotonic() - self.work_at <= WORK_LIST_S
        if not fresh:
            self.current()
        with self.lock:
            relative = self.files.get(number, {}).get(kind)
        body = read_desk_file(self.desk, kind, number, relative) if relative else None
        return None if body is None else (body, Path(relative).suffix.lower())

    def current(self) -> dict:
        with self.lock:
            if self.texts is None or time.monotonic() - self.built_at > CACHE_S:
                captures = {}
                facts, summary = read_desk(self.desk, self.mailpit,
                                           captures=captures if self.publisher.facts is not None else None,
                                           capture_seen=self.publisher.high.get('received'))
                publication = self.publisher.publish(facts, captures=captures)
                if summary.get('intakeActivity'):
                    publication['intakeActivity'] = summary['intakeActivity']
                summary['generatedAt'] = publication['generatedAt']
                summary['viewerRun'] = self.publisher.run
                assert_clean(summary)
                self.texts = {ENDPOINT: json.dumps(publication).encode(),
                              SUMMARY_ENDPOINT: json.dumps(summary).encode(),
                              SETUP_PATH: json.dumps(source_settings(self.publisher.run)).encode()}
                self.built_at = time.monotonic()
                if self.work_text is None or self.built_at - self.work_at > WORK_LIST_S:  # the slower listing
                    self.work_text, self.work_at = self._work_list(publication['generatedAt']), self.built_at
                self.texts[WORK_LIST_ENDPOINT] = self.work_text
            return self.texts


def make_handler(view: DeskView, viewer: Path, port_ref: list, control=None, *, latest=None):
    control_error = getattr(control, 'Error', Exception)

    class Handler(http.server.BaseHTTPRequestHandler):
        server_version = 'desk-view'
        timeout = 10  # seconds per connection; a stalled client cannot hold a thread
        sys_version = ''

        def log_message(self, *args):
            pass

        def _send(self, status: int, body: bytes = b'', ctype: str = 'text/plain; charset=utf-8', extra=()):
            self.send_response(status)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            for key, value in extra:
                self.send_header(key, value)
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        def do_GET(self):
            host = (self.headers.get('Host') or '').lower()
            if host not in (f'127.0.0.1:{port_ref[0]}', f'[::1]:{port_ref[0]}'):
                return self._send(421, b'loopback host only')
            path = urllib.parse.urlsplit(self.path).path
            if path == CALENDAR_ENDPOINT:
                calendar = read_desk_calendar(view.desk)
                return self._send(200, json.dumps(calendar).encode(), 'application/json',
                                  extra=[('Cross-Origin-Resource-Policy', 'same-origin')])
            if path == '/':
                return self._send(302, extra=[('Location', '/prototype/')])
            if path == '/favicon.ico':  # the desk icon, so the Viewer window is not shown with a globe
                icon = Path(__file__).resolve().parent / 'desk.ico'
                return self._send(200, icon.read_bytes(), 'image/x-icon') if icon.is_file() else self._send(404, b'not found')
            if path == '/sandbox/state':  # the Viewer's desk controls; absent unless served with --control
                if control is None:
                    return self._send(404, b'not found')
                state = dict(control.state(), token=control.token)
                return self._send(200, json.dumps(state).encode(), 'application/json')
            if path in (ENDPOINT, SUMMARY_ENDPOINT, SETUP_PATH, WORK_LIST_ENDPOINT):
                try:
                    body = view.current()[path]
                except Exception:  # an unreadable desk is never served as invented state
                    return self._send(503, b'desk view unavailable')
                return self._send(200, body, 'application/json')
            if path.startswith('/desk-file/'):  # matched on the raw path: no decoding, no client path segments
                match = DESK_FILE_ROUTE.fullmatch(path)
                try:
                    found = view.desk_file(*match.groups()) if match else None
                except Exception:  # noqa: BLE001  unreadable is simply not found
                    found = None
                if found is None or len(found[0]) > MAX_DESK_FILE_BYTES:
                    return self._send(404, b'not found')
                body, suffix = found
                ctype = DESK_FILE_TYPES.get(suffix, 'text/plain; charset=utf-8')
                # A PDF is handed to the browser as a download, never rendered in the desk's origin.
                disposition = 'attachment; filename="attachment.pdf"' if ctype == 'application/pdf' else 'inline'
                headers = [('Content-Disposition', disposition), ('Cross-Origin-Resource-Policy', 'same-origin')]
                if ctype.startswith('text/'):
                    headers.append(('Content-Security-Policy', "default-src 'none'; sandbox"))
                return self._send(200, body, ctype, extra=headers)
            if latest is not None:
                try:
                    body, kind, headers = latest.response(path, source_config=lambda: view.current()[SETUP_PATH],
                                                          shared_music=music_overlay)
                except FileNotFoundError:
                    return self._send(404, b'not found')
                except (OSError, ValueError):
                    return self._send(503, b'viewer release unavailable')
                return self._send(200, body, kind, headers)
            relative = urllib.parse.unquote(path).lstrip('/')
            if path.endswith('/'):
                relative += 'index.html'
            parts = Path(relative).parts
            if (any(p.startswith('.') or p in ('', '..') for p in parts) or '\\' in relative or ':' in relative
                    or not parts or parts[0] not in SERVED_TOPS or NOT_SERVED_PARTS & set(parts)
                    or relative.endswith('.test.mjs') or Path(relative).suffix.lower() not in SERVED_SUFFIXES):
                return self._send(404, b'not found')
            target = (viewer / relative).resolve()
            if not inside(target, viewer) or not target.is_file():
                return self._send(404, b'not found')
            ctype = CONTENT_TYPES.get(target.suffix.lower(), 'application/octet-stream')
            return self._send(200, target.read_bytes(), ctype)

        do_HEAD = do_GET

        def _refuse(self):
            self._send(405, b'read-only', extra=[('Allow', 'GET, HEAD')])

        def _answer(self, status: int, ok: bool, message: str):
            return self._send(status, json.dumps({'ok': ok, 'message': message}).encode(), 'application/json')

        def do_POST(self):
            """Start, Stop and Send more work, only with --control. The page must send the token from
            /sandbox/state in X-Desk-Control (a custom header: another site cannot send it without a CORS
            preflight, which is refused) and, when the browser names one, this server's own Origin."""
            path = urllib.parse.urlsplit(self.path).path
            if control is None or path not in ('/sandbox/run', '/sandbox/work'):
                return self._refuse()
            host = (self.headers.get('Host') or '').lower()
            origin = self.headers.get('Origin')
            if host not in (f'127.0.0.1:{port_ref[0]}', f'[::1]:{port_ref[0]}') or (origin and origin.lower() != f'http://{host}'):
                return self._send(421, b'loopback host only')
            if not secrets.compare_digest(self.headers.get('X-Desk-Control') or '', control.token):
                return self._send(403, b'missing or wrong control token')
            try:
                length = int(self.headers.get('Content-Length') or 0)
                if not 0 < length <= 1024:
                    raise ValueError('body')
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError('body')
            except ValueError:
                return self._send(400, b'expected a small JSON object')
            try:
                if path == '/sandbox/run':
                    action = body.get('action')
                    if action == 'start-demo-test':
                        message = control.start_fresh_demo_test()
                    elif action not in ('start', 'stop'):
                        return self._send(400, b'action must be start or stop')
                    else:
                        message = control.start() if action == 'start' else control.stop()
                else:
                    count = body.get('count')
                    if type(count) is not int:
                        return self._send(400, b'count must be a whole number')
                    # demo desks only (desk_control checks): {"rate": 1-4} input-rate mode, {"test": true} test job
                    message = control.send_work(count, **{k: body[k] for k in ('rate', 'test', 'calendar') if k in body})
            except control_error as error:
                status = getattr(error, 'status', 409)
                return self._answer(status if status in (403, 409, 503) else 409, False, str(error))
            except Exception as error:  # reported to the page, never hidden
                return self._answer(500, False, f'{type(error).__name__}: {error}')
            return self._answer(200, True, message)

        do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _refuse

    return Handler


class _Server6(http.server.ThreadingHTTPServer):
    address_family = socket.AF_INET6


def make_server(desk: Path, viewer: Path, host: str, port: int, mailpit: str | None, control=None, *, latest=None):
    host = check_bind(host)
    viewer = viewer.resolve()
    if latest is None and not (viewer / 'prototype' / 'index.html').is_file():
        raise ValueError(f'viewer folder has no prototype/index.html: {viewer}')
    if inside(viewer, desk) or inside(desk, viewer):
        raise ValueError('refusing to serve a viewer folder that contains, or lies inside, the desk')
    if latest is None and (viewer / 'viewer-release.json').exists():
        latest = FixedViewer(viewer)
        latest.audit()
    view = DeskView(desk, mailpit, f'view-{int(time.time())}')
    port_ref = [port]
    cls = _Server6 if ':' in host else http.server.ThreadingHTTPServer
    server = cls((host, port), make_handler(view, viewer, port_ref, control, latest=latest))
    server.daemon_threads = True
    port_ref[0] = server.server_address[1]
    return server, view


# ---------------------------------------------------------------- command line

def serve_open_preview(server, url, *, idle_seconds=120, clock=time.monotonic, opener=None):
    """Only the opt-in, OS-port, read-only preview. Exit two minutes after the last connection."""
    if opener is None:
        import webbrowser
        opener = webbrowser.open
    last = clock()
    accept = server.get_request
    def observed_connection():
        nonlocal last
        result = accept()
        last = clock()
        return result
    server.get_request = observed_connection
    server.timeout = 1
    opener(url)
    while clock() - last < idle_seconds:
        server.handle_request()

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True, help='desk root (read only)')
    parser.add_argument('--mailpit', help='Mailpit HTTP base on loopback, e.g. http://127.0.0.1:57395')
    parser.add_argument('--out', help='write the observation publication here (outside the desk)')
    parser.add_argument('--summary-out', help='write the fixed-vocabulary desk summary here (outside the desk)')
    parser.add_argument('--run', default=DEFAULT_RUN, help='scope run ID for --out (default desk-view)')
    parser.add_argument('--serve', action='store_true', help='serve the viewer plus live JSON on loopback')
    parser.add_argument('--open-preview', action='store_true',
                        help='open a read-only preview in a browser; requires --serve --port 0 without --control')
    viewers = parser.add_mutually_exclusive_group()
    viewers.add_argument('--viewer', help='viewer folder holding prototype/ (default: the repo visualizer/)')
    viewers.add_argument('--viewer-current', type=Path, help='shared release root and current.json for normal viewing')
    parser.add_argument('--host', default='127.0.0.1', help='127.0.0.1 (default) or ::1; nothing else')
    parser.add_argument('--port', type=int, default=8765, help='0 picks a free port')
    parser.add_argument('--control', action='store_true',
                        help='with --serve: the Viewer Start, Stop and Send more work buttons (tools/desk_control.py)')
    args = parser.parse_args(argv)
    if args.open_preview and (not args.serve or args.control or args.port != 0):
        parser.error('--open-preview requires --serve --port 0 and never enables desk controls')

    desk = Path(args.root).expanduser().resolve()
    if not desk.is_dir():
        print(f'desk root is not a directory: {args.root}', file=sys.stderr)
        return 2
    try:
        mailpit = check_mailpit(args.mailpit)
        if not IDENT.fullmatch(args.run) or re.search(r'-r[0-9]+$', args.run):
            raise ValueError('--run must be a plain identifier')
        outs = [Path(p).resolve() for p in (args.out, args.summary_out) if p]
        for out in outs:
            if inside(out, desk):
                raise ValueError(f'refusing to write inside the desk: {shown_path(out, desk)}')
        if args.serve:
            check_bind(args.host)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2

    if args.serve:
        try:
            latest = CurrentViewer(args.viewer_current) if args.viewer_current else None
            viewer = (latest.root if latest is not None else Path(args.viewer) if args.viewer else
                      Path(__file__).resolve().parents[1] / 'visualizer')
            control = None
            if args.control:
                import desk_control
                control = desk_control.Control(desk)
            server, _ = make_server(desk, viewer, args.host, args.port, mailpit, control, latest=latest)
        except (ValueError, OSError) as error:
            print(error, file=sys.stderr)
            return 2
        host, port = server.server_address[:2]
        shown = f'[{host}]' if ':' in host else host
        print(f'desk view ({"with Start, Stop and Send more work" if control else "read only"}) on http://{shown}:{port}/  ->  /prototype/ , {ENDPOINT} , {SUMMARY_ENDPOINT}')
        print(CONTROLS_NOTE)
        try:
            if args.open_preview:
                serve_open_preview(server, f'http://{shown}:{port}/prototype/')
            else:
                server.serve_forever(poll_interval=0.5)
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    captures = {}
    facts, summary = read_desk(desk, mailpit, captures=captures)
    previous = None
    if args.out and Path(args.out).resolve().is_file():
        try:
            previous = json.loads(Path(args.out).resolve().read_text(encoding='utf-8'))
        except (OSError, ValueError):
            previous = None
    publisher = Publisher.resume(previous, args.run) if args.out else Publisher(args.run)
    publication = publisher.publish(facts, captures=captures)
    summary['generatedAt'] = publication['generatedAt']
    summary['viewerRun'] = publisher.run
    assert_clean(summary)
    if publisher.restarted:
        print(f'cumulative desk facts went backwards; started run {publisher.run}. Update the viewer\'s '
              'observation-source.json scope (or use --serve, which does this itself).', file=sys.stderr)
    if args.out:
        write_atomic(Path(args.out).resolve(), publication)
        print(f'wrote {shown_path(Path(args.out).resolve(), desk)} (seq {publisher.seq}, run {publisher.run})')
    if args.summary_out:
        write_atomic(Path(args.summary_out).resolve(), summary)
        print(f'wrote {shown_path(Path(args.summary_out).resolve(), desk)}')
    if not args.out and not args.summary_out:
        print(json.dumps(publication, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
