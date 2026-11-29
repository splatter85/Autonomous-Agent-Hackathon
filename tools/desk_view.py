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
text, order text, PO or shipment numbers, reply text, session IDs or anything from originals/.
originals/, no-work/ and inbox/ are listed by folder name only; sender-records/ is only counted.
Mailpit (loopback only) is read with list GETs; only Message-IDs are compared, then discarded.
A missing or unreadable source leaves its fact out, which the viewer shows as unavailable.

STOP and start are not available from the page. They are signed owner commands
(runtime/ethos/owner_controls.py sign-control, or the Worker chat), never a browser button.
"""
from __future__ import annotations

import argparse
import http.server
import ipaddress
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'runtime' / 'ethos'))
from local_files import has_complete_order, order_header  # noqa: E402  (stdlib-only module)

PROFILE = 'agent-visualizer.observation-publication.v1'
SUMMARY_PROFILE = 'hermes-desk-view.summary.v1'
PRODUCER = 'hermes-desk-view'
VERSION = 2
SOURCE, WORKER, QUEUE = 'hermes-desk', 'worker', 'receiving'
DEFAULT_RUN = 'desk-view'
ENDPOINT, SUMMARY_ENDPOINT = '/observations.json', '/desk-summary.json'
SETUP_PATH = '/prototype/observation-source.json'
LIFETIME_S = 60
CACHE_S = 1.0
CONTROLS_NOTE = ('STOP and start are signed owner commands (owner_controls.py sign-control or the '
                 'Worker chat). This page cannot send them.')
LOOPBACK = ('127.0.0.1', '::1')
ITEM_FOLDERS = ('inbox', 'originals', 'no-work')
CUMULATIVE = ('received', 'completed', 'dispatched', 'delivered')
IDENT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}')
NUMBER = re.compile(r'[0-9]{6,}')
STAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z')
ORDER_PATH = re.compile(r'(?:^|[/\\])work-orders[/\\]([0-9]{6,})[/\\]order\.md$')
FIXED_TEXT = {PROFILE, SUMMARY_PROFILE, CONTROLS_NOTE}
FORBIDDEN = ('@', 'AGW-CANARY', '\\')
VOCAB = {
    'execution': {'idle', 'running', 'busy', 'waiting', 'interrupted', 'failed', 'unknown'},
    'action': {'wait', 'wake', 'resume', 'notify', 'park', 'submit', 'skip'},
    'process': {'running', 'stopped', 'starting', 'restarting', 'exhausted', 'conflict'},
    'task': {'open', 'waiting'},
}


# ---------------------------------------------------------------- desk reading (read only)

def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None


def _names(folder: Path, dirs: bool):
    """Entry names only (never opened); None when the folder is missing or unreadable."""
    try:
        with os.scandir(folder) as entries:
            return sorted(e.name for e in entries
                          if (e.is_dir(follow_symlinks=False) if dirs else e.is_file(follow_symlinks=False)))
    except OSError:
        return None


def _word(value, kind: str) -> str:
    return value if isinstance(value, str) and value in VOCAB[kind] else ('unknown' if value is None else 'other')


def order_number(value) -> str | None:
    text = str(value or '').strip()
    if NUMBER.fullmatch(text):
        return text
    match = ORDER_PATH.search(text)
    return match.group(1) if match else None


def mailpit_ids(base: str, timeout: float = 2.0) -> dict | None:
    """{'total','unread','ids'} from Mailpit's message list (GET only; nothing is marked read)."""
    ids, start, total, unread = set(), 0, None, None
    try:
        while True:
            url = f'{base.rstrip("/")}/api/v1/messages?start={start}&limit=250'
            with urllib.request.urlopen(url, timeout=timeout) as response:
                page = json.loads(response.read(8_000_000))
            total, unread = int(page.get('total') or 0), int(page.get('unread') or 0)
            messages = page.get('messages') or []
            for message in messages:
                mid = str((message or {}).get('MessageID') or '').strip().strip('<>').strip()
                if mid:
                    ids.add(mid)
            start += len(messages)
            if not messages or start >= total or start >= 10_000:
                break
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    return {'total': total, 'unread': unread, 'ids': ids}


def read_desk(desk: Path, mailpit: str | None = None) -> tuple[dict, dict]:
    """(facts, summary). Facts use only the viewer's v2 vocabulary; an unknown fact is omitted."""
    facts, counts = {}, {}
    folders = {name: _names(desk / name, dirs=True) for name in ITEM_FOLDERS}
    if any(v is not None for v in folders.values()):
        received = sorted({n for names in folders.values() if names for n in names if NUMBER.fullmatch(n)})
        facts['received'] = received
        counts['received'] = len(received)
    for name, key in (('inbox', 'inboxWaiting'), ('no-work', 'noWork')):
        names = folders[name]
        counts[key] = None if names is None else sum(1 for n in names if NUMBER.fullmatch(n))
    senders = _names(desk / 'sender-records', dirs=False)
    counts['senderRecords'] = None if senders is None else len(senders)

    objectives = _json(desk / 'current-objectives.json')
    if not (isinstance(objectives, dict) and objectives.get('schema') == 'ethos.current-objectives.v1'):
        objectives = None
    run_state, set_by, current = 'unknown', 'unknown', None
    closed_orders, held_orders = set(), set()
    if objectives is not None:
        closed = [t for t in objectives.get('closed_tasks') or [] if isinstance(t, dict)]
        parked = [t for t in objectives.get('parked_tasks') or [] if isinstance(t, dict)]
        closed_orders = {n for n in (order_number(t.get('order')) for t in closed) if n}
        held_orders = {n for n in (order_number(t.get('order')) for t in parked) if n}
        facts['completed'] = sorted(closed_orders)
        counts.update(completed=len(closed_orders), closedTasks=len(closed), parkedTasks=len(parked))
        run = objectives.get('run') if isinstance(objectives.get('run'), dict) else {}
        who = str(run.get('set_by') or '')
        set_by = next((p for p in ('owner', 'role', 'monitor', 'setup', 'local-operator')
                       if who == p or who.startswith(p + ':')), 'other' if who else 'unknown')
        task = objectives.get('current_task') if isinstance(objectives.get('current_task'), dict) else None
        item = order_number(task.get('order')) if task else None
        if task:
            current = {'item': item, 'state': _word(task.get('state'), 'task')}
            if item:
                held_orders.add(item)
        if run.get('owner_hold') is True or (run.get('enabled') is False and set_by == 'owner'):
            run_state, phase = 'owner-stop', {'phase': 'stopped.owner', 'item': None}
        elif run.get('enabled') is False:
            run_state, phase = 'off', {'phase': 'stopped', 'item': None}
        elif run.get('enabled') is True:
            run_state = 'on'
            if task:
                phase = {'phase': 'waiting' if task.get('state') == 'waiting' else 'working', 'item': item}
            else:
                phase = {'phase': 'idle', 'item': None}
        else:
            phase = None
        if phase:
            facts['activity'] = phase

    orders = _names(desk / 'work-orders', dirs=True)
    if orders is not None:
        numbers = [n for n in orders if NUMBER.fullmatch(n)]
        complete_yes, unreadable = [], 0
        for number in numbers:
            path = desk / 'work-orders' / number / 'order.md'
            try:
                if not path.is_file():
                    continue
                answer, _ = order_header(path, number)
                if answer == 'yes' and has_complete_order(path):
                    complete_yes.append(number)
            except OSError:
                unreadable += 1
        counts.update(ordersWritten=len(numbers), ordersReady=len(complete_yes), ordersUnreadable=unreadable)
        if objectives is not None:
            pending = [n for n in complete_yes if n not in closed_orders and n not in held_orders]
            facts['workerQueue'] = {'queueId': QUEUE,
                                    'pending': [{'submission': n, 'item': n, 'revision': 1} for n in pending]}
            counts['pending'] = len(pending)

    notes = _names(desk / 'review-pile', dirs=False)
    if notes is not None:
        seen, reviews = {}, []
        for name in notes:
            match = re.match(r'([0-9]{6,})-', name)
            group = match.group(1) if match else 'desk'
            seen[group] = seen.get(group, 0) + 1
            reviews.append(f'r-{group}-{seen[group]}')
        facts['reviews'] = reviews
        counts['reviews'] = len(reviews)

    ledger = _json(desk / 'output' / 'receiving-ledger.json')
    replies = {}  # item number -> normalized reply Message-ID (sent with a receipt)
    if isinstance(ledger, dict):
        orders_map = ledger.get('orders') if isinstance(ledger.get('orders'), dict) else {}
        shipments = ledger.get('shipments') if isinstance(ledger.get('shipments'), dict) else {}
        states = {'sent': 0, 'uncertain': 0, 'pending': 0, 'not-sent': 0, 'none': 0}
        for number, key in orders_map.items():
            if not NUMBER.fullmatch(str(number)):
                continue
            entry = next((e for e in ((shipments.get(key) or {}).get('submissions') or [])
                          if isinstance(e, dict) and e.get('order') == number), None)
            reply = (entry or {}).get('reply') if isinstance((entry or {}).get('reply'), dict) else {}
            state, receipt = reply.get('state'), str(reply.get('reply_message_id') or '').strip().strip('<>').strip()
            if state == 'sent' and receipt:
                replies[number] = receipt
                states['sent'] += 1
            elif state == 'sent':
                states['uncertain'] += 1
            elif state in ('pending', 'not-sent'):
                states[state] += 1
            else:
                states['none'] += 1
        facts['dispatched'] = sorted(f't-{n}' for n in replies)
        counts.update(ledgerOrders=sum(1 for n in orders_map if NUMBER.fullmatch(str(n))),
                      shipments=len(shipments), repliesSent=states['sent'],
                      repliesUncertain=states['uncertain'], repliesPending=states['pending'],
                      repliesNotSent=states['not-sent'], repliesNone=states['none'])

    mail = {'checked': bool(mailpit), 'reachable': None, 'total': None, 'unread': None, 'repliesFound': None}
    if mailpit:
        found = mailpit_ids(mailpit)
        mail['reachable'] = found is not None
        if found is not None:
            mail.update(total=found['total'], unread=found['unread'])
            if 'dispatched' in facts:
                delivered = sorted(f't-{n}' for n, mid in replies.items() if mid in found['ids'])
                facts['delivered'] = delivered
                mail['repliesFound'] = len(delivered)

    monitor = _json(desk / '.monitor' / 'monitor.json')
    supervisor = _json(desk / '.monitor' / 'supervisor.json')
    state = _json(desk / '.monitor' / 'state.json')
    roles = {'director': 'unknown', 'continuity': 'unknown'}
    attention = None
    if isinstance(monitor, dict):
        records = monitor.get('records') if isinstance(monitor.get('records'), dict) else {}
        attention = 0
        for role in ('worker', 'intake'):
            record = records.get(role) if isinstance(records.get(role), dict) else {}
            roles[role] = {'execution': _word(record.get('execution'), 'execution'),
                           'lastAction': _word(record.get('action'), 'action')}
            attention += len(record.get('attention') or []) if isinstance(record.get('attention'), list) else 0
    else:
        roles.update(worker='unknown', intake='unknown')
    receipts = state.get('receipts') if isinstance(state, dict) and isinstance(state.get('receipts'), dict) else None
    age = None
    if isinstance(monitor, dict) and isinstance(monitor.get('at'), (int, float)):
        age = max(0, int(time.time() - monitor['at']))
    summary = {
        'profile': SUMMARY_PROFILE, 'controls': CONTROLS_NOTE,
        'run': {'state': run_state, 'setBy': set_by},
        'currentTask': current if objectives is not None else 'unknown',
        'counts': counts, 'roles': roles,
        'monitor': {'state': _word(monitor.get('state'), 'process') if isinstance(monitor, dict) else 'unknown',
                    'ageSeconds': age,
                    'supervisor': (_word(supervisor.get('state'), 'process')
                                   if isinstance(supervisor, dict) else 'unknown'),
                    'attention': attention,
                    'parked': (None if receipts is None else
                               sum(1 for r in receipts.values() if isinstance(r, dict) and r.get('parked')))},
        'mailpit': mail,
    }
    return facts, summary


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
        if any(bad in value for bad in FORBIDDEN) or not (IDENT.fullmatch(value) or STAMP.fullmatch(value)):
            raise ValueError(f'refusing non-vocabulary text at {path}')
    elif not (value is None or isinstance(value, (bool, int, float))):
        raise ValueError(f'unexpected value at {path}')


class Publisher:
    """Snapshot-only publisher. seq rises only when the facts change; a regression starts a new run."""

    def __init__(self, run: str = DEFAULT_RUN, seq: int = 0, facts: dict | None = None, last_ms: int = 0):
        self.run, self.seq, self.facts, self.last_ms = run, seq, facts, last_ms
        self.base_run = run.split('-r', 1)[0] if re.search(r'-r[0-9]+$', run) else run
        self.high = {k: set(facts[k]) for k in CUMULATIVE if facts and k in facts}
        self.queue_seen = {e['submission'] for e in (facts or {}).get('workerQueue', {}).get('pending', [])}
        self.queue_now = set(self.queue_seen)
        self.restarted = False

    @classmethod
    def resume(cls, previous, run: str):
        """Continue a prior --out file's run and sequence when it is ours and well formed."""
        try:
            packet = previous['packets'][0]
            if (previous['profile'] == PROFILE and previous['producer'] == PRODUCER and
                    previous['scope'] == scope_for(previous['scope']['run']) and
                    previous['scope']['run'] == run and packet['kind'] == 'snapshot'):
                last = int(datetime.fromisoformat(previous['generatedAt'].replace('Z', '+00:00')).timestamp() * 1000)
                return cls(run, int(packet['seq']), packet['facts'], last)
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            pass
        return cls(run)

    def _regressed(self, facts: dict) -> bool:
        for key in CUMULATIVE:
            if key in facts and key in self.high and not self.high[key] <= set(facts[key]):
                return True
        pending = {e['submission'] for e in facts.get('workerQueue', {}).get('pending', [])}
        exited = self.queue_seen - self.queue_now
        return 'workerQueue' in facts and bool(pending & exited)

    def publish(self, facts: dict, now_ms: int | None = None) -> dict:
        if facts != self.facts:
            if self.facts is not None and self._regressed(facts):
                self.run, self.seq, self.high, self.queue_seen = f'{self.base_run}-r{int(time.time())}', 0, {}, set()
                self.restarted = True
            self.seq += 1
            self.facts = json.loads(json.dumps(facts))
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
                       'packets': [{'kind': 'snapshot', 'seq': self.seq, 'facts': self.facts}]}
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
        self.publisher = Publisher(run)
        self.lock = threading.Lock()
        self.built_at, self.texts = 0.0, None

    def current(self) -> dict:
        with self.lock:
            if self.texts is None or time.monotonic() - self.built_at > CACHE_S:
                facts, summary = read_desk(self.desk, self.mailpit)
                publication = self.publisher.publish(facts)
                summary['generatedAt'] = publication['generatedAt']
                summary['viewerRun'] = self.publisher.run
                assert_clean(summary)
                self.texts = {ENDPOINT: json.dumps(publication).encode(),
                              SUMMARY_ENDPOINT: json.dumps(summary).encode(),
                              SETUP_PATH: json.dumps(source_settings(self.publisher.run)).encode()}
                self.built_at = time.monotonic()
            return self.texts


def make_handler(view: DeskView, viewer: Path, port_ref: list):
    class Handler(http.server.BaseHTTPRequestHandler):
        server_version = 'desk-view'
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
            if path == '/':
                return self._send(302, extra=[('Location', '/prototype/')])
            if path in (ENDPOINT, SUMMARY_ENDPOINT, SETUP_PATH):
                try:
                    body = view.current()[path]
                except Exception:  # an unreadable desk is never served as invented state
                    return self._send(503, b'desk view unavailable')
                return self._send(200, body, 'application/json')
            relative = urllib.parse.unquote(path).lstrip('/')
            if path.endswith('/'):
                relative += 'index.html'
            parts = Path(relative).parts
            if any(p.startswith('.') or p in ('', '..') for p in parts) or '\\' in relative or ':' in relative:
                return self._send(404, b'not found')
            target = (viewer / relative).resolve()
            if not inside(target, viewer) or not target.is_file():
                return self._send(404, b'not found')
            ctype = CONTENT_TYPES.get(target.suffix.lower(), 'application/octet-stream')
            return self._send(200, target.read_bytes(), ctype)

        do_HEAD = do_GET

        def _refuse(self):
            self._send(405, b'read-only', extra=[('Allow', 'GET, HEAD')])

        do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _refuse

    return Handler


class _Server6(http.server.ThreadingHTTPServer):
    address_family = socket.AF_INET6


def make_server(desk: Path, viewer: Path, host: str, port: int, mailpit: str | None):
    host = check_bind(host)
    viewer = viewer.resolve()
    if not (viewer / 'prototype' / 'index.html').is_file():
        raise ValueError(f'viewer folder has no prototype/index.html: {viewer}')
    if inside(viewer, desk) or inside(desk, viewer):
        raise ValueError('refusing to serve a viewer folder that contains, or lies inside, the desk')
    view = DeskView(desk, mailpit, f'view-{int(time.time())}')
    port_ref = [port]
    cls = _Server6 if ':' in host else http.server.ThreadingHTTPServer
    server = cls((host, port), make_handler(view, viewer, port_ref))
    server.daemon_threads = True
    port_ref[0] = server.server_address[1]
    return server, view


# ---------------------------------------------------------------- command line

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True, help='desk root (read only)')
    parser.add_argument('--mailpit', help='Mailpit HTTP base on loopback, e.g. http://127.0.0.1:57395')
    parser.add_argument('--out', help='write the observation publication here (outside the desk)')
    parser.add_argument('--summary-out', help='write the fixed-vocabulary desk summary here (outside the desk)')
    parser.add_argument('--run', default=DEFAULT_RUN, help='scope run ID for --out (default desk-view)')
    parser.add_argument('--serve', action='store_true', help='serve the viewer plus live JSON on loopback')
    parser.add_argument('--viewer', help='viewer folder holding prototype/ (default: the repo visualizer/)')
    parser.add_argument('--host', default='127.0.0.1', help='127.0.0.1 (default) or ::1; nothing else')
    parser.add_argument('--port', type=int, default=8765, help='0 picks a free port')
    args = parser.parse_args(argv)

    desk = Path(args.root).resolve()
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
                raise ValueError(f'refusing to write inside the desk: {out}')
        if args.serve:
            check_bind(args.host)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2

    if args.serve:
        viewer = Path(args.viewer) if args.viewer else Path(__file__).resolve().parents[1] / 'visualizer'
        try:
            server, _ = make_server(desk, viewer, args.host, args.port, mailpit)
        except (ValueError, OSError) as error:
            print(error, file=sys.stderr)
            return 2
        host, port = server.server_address[:2]
        shown = f'[{host}]' if ':' in host else host
        print(f'desk view (read only) on http://{shown}:{port}/  ->  /prototype/ , {ENDPOINT} , {SUMMARY_ENDPOINT}')
        print(CONTROLS_NOTE)
        try:
            server.serve_forever(poll_interval=0.5)
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    facts, summary = read_desk(desk, mailpit)
    publisher = Publisher.resume(_json(Path(args.out).resolve()), args.run) if args.out else Publisher(args.run)
    publication = publisher.publish(facts)
    summary['generatedAt'] = publication['generatedAt']
    summary['viewerRun'] = publisher.run
    assert_clean(summary)
    if publisher.restarted:
        print(f'cumulative desk facts went backwards; started run {publisher.run}. Update the viewer\'s '
              'observation-source.json scope (or use --serve, which does this itself).', file=sys.stderr)
    if args.out:
        write_atomic(Path(args.out).resolve(), publication)
        print(f'wrote {Path(args.out).resolve()} (seq {publisher.seq}, run {publisher.run})')
    if args.summary_out:
        write_atomic(Path(args.summary_out).resolve(), summary)
        print(f'wrote {Path(args.summary_out).resolve()}')
    if not args.out and not args.summary_out:
        print(json.dumps(publication, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
