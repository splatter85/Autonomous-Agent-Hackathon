"""Redacted diagnostics for one receiving-desk run: one folder to copy back from a test PC.

  python -B setup\\diagnose.py --desk C:\\aw-desk --out C:\\aw-diag [--setup-log FILE ...]
      [--route native|assisted|scripted] [--observed NOTE ...] [--assisted NOTE ...] [--watched-trigger-to-result]

Writes OUT\\diagnostics.json and OUT\\diagnostics.md, plus three files derived from the desk, all redacted:
monitor-status.json (an allowlisted subset of the monitor's state files), start-report.json (an allowlisted subset)
and run-report.csv (made by tools/run_report.py). It is read only toward the desk and Hermes: no starts, no stops, no sends, no writes
into the desk. Probes are `--version`-style reads and one loopback GET to the Mailpit API named in mail.json.

Exit codes: 0 the bundle was written (it may be mostly UNKNOWN: that is an answer, not a failure); 2 bad
arguments (for example --out inside the desk); 3 the privacy self-check removed a file (do not copy the folder);
1 an unexpected Python error, with a traceback (no bundle can be trusted).

run-report.csv is the tools/run_report.py output as it is, redacted; its fixed columns are received_utc, item_id,
sender_kind, intake_decision, order_id, output_paths, reply_status, reply_receipt, reply_copy_path, original_path.
start-report.json and monitor-status.json are allowlisted subsets, not copies. The only desk file read for content
beyond records is each captured message.eml, scanned locally for the purchase order id; no body text is output.

A value that cannot be derived is the string UNKNOWN; nothing is estimated. Everything written is redacted
(home path, user name, key-like values, Bearer and sk- strings, long key/token runs), and a final self-check
fails loudly, removing the leaking file, if the user name or home path still appears anywhere in OUT.
"""
from __future__ import annotations

import argparse
import csv
import getpass
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
UNKNOWN = 'UNKNOWN'
PO = 'PO-OP3-761'
REPORT_REL = f'output/receiving-report-{PO}.md'
FAIL_PATTERN = re.compile(r'SETUP FAILED|START FAILED|Traceback|ERROR')
MAX_FAIL_LINES = 200
EXIT_PATTERN = re.compile(r'\b(?:exit(?:ed)?(?: with)?(?: code)?|errorlevel)\s*[:=]?\s*(-?\d+)', re.I)
ISO_PATTERN = re.compile(r'\b(\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:?\d\d)?)')


# --- redaction -----------------------------------------------------------------------------------------

_SECRET_NAME = (r'(?:[A-Za-z][A-Za-z0-9_]*_(?:KEY|TOKEN|SECRET|PASSWORD|CREDENTIALS|PASSPHRASE|AUTH|AUTHORIZATION|APIKEY)'
                r'|PASSWORD|PASSPHRASE|AUTHORIZATION|AUTH|SECRET|APIKEY|TOKEN|CREDENTIALS)')
_KEY_VALUE = re.compile(
    rf'(?P<name>\b{_SECRET_NAME}\b)(?P<q>["\']?)(?P<sep>\s*[=:]\s*)'
    r'(?:(?P<qq>["\'])(?P<val>[^"\'\r\n]*)(?P=qq)?|(?P<val2>[^\s"\',;}\]]+))', re.I)
_SK = re.compile(r'\bsk-[A-Za-z0-9_\-]{6,}')
_BEARER = re.compile(r'\bBearer\s+[A-Za-z0-9._~+/=\-]+', re.I)
_RUN = r'[A-Za-z0-9+/=_\-]{40,}'
_WORD_THEN_RUN = re.compile(rf'(?P<w>\b(?:key|token)\b)(?P<s>\W{{0,8}})(?P<r>{_RUN})', re.I)
_RUN_THEN_WORD = re.compile(rf'(?P<r>{_RUN})(?P<s>\W{{0,8}})(?P<w>\b(?:key|token)\b)', re.I)


def _key_value(match):
    quote = match['qq'] or ''
    if match['q'] and not quote:  # JSON: keep the value a string
        quote = '"'
    return f'{match["name"]}{match["q"]}{match["sep"]}{quote}<redacted>{quote}'


class Redactor:
    def __init__(self, home=None, users=None):
        home = Path(home) if home else Path.home()
        names = {home.name}
        names.update(users if users is not None else (os.environ.get('USERNAME'), os.environ.get('USER'), _login()))
        self.users = sorted({n for n in names if n and len(n) >= 2}, key=len, reverse=True)
        raw = str(home)
        forms = {raw, raw.replace('\\', '/'), raw.replace('\\', '\\\\'), raw.replace('/', '\\')}
        drive = re.match(r'^([A-Za-z]):[\\/](.*)$', raw)
        if drive:  # the MSYS spelling, /c/Users/name
            forms.add('/' + drive[1].lower() + '/' + drive[2].replace('\\', '/'))
        self.home_forms = sorted(forms, key=len, reverse=True)
        self._home = re.compile('|'.join(re.escape(f) for f in self.home_forms), re.I)
        self._user = re.compile(r'(?<![A-Za-z0-9])(?:' + '|'.join(re.escape(u) for u in self.users) + r')(?![A-Za-z0-9])',
                                re.I) if self.users else None

    def text(self, text: str) -> str:
        text = _KEY_VALUE.sub(_key_value, text)
        text = _BEARER.sub('Bearer <redacted>', text)
        text = _SK.sub('<redacted>', text)
        text = _WORD_THEN_RUN.sub(lambda m: f'{m["w"]}{m["s"]}<redacted>', text)
        text = _RUN_THEN_WORD.sub(lambda m: f'<redacted>{m["s"]}{m["w"]}', text)
        text = self._home.sub('<home>', text)
        if self._user:
            text = self._user.sub('<user>', text)
        return text

    def leaks(self, text: str) -> list[str]:
        found = [f for f in self.home_forms if re.search(re.escape(f), text, re.I)]
        if self._user and self._user.search(text):
            found.append('user name')
        return found


def _login() -> str | None:
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001 - no login name is fine
        return None


# --- small readers -------------------------------------------------------------------------------------

def read_dict(path: Path) -> dict:
    data = read_json(path)
    return data if isinstance(data, dict) else {}


def read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None


def iso(epoch) -> str:
    try:
        return datetime.fromtimestamp(float(epoch), timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    except (TypeError, ValueError, OverflowError, OSError):
        return UNKNOWN


def parse_time(value) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    try:
        stamp = datetime.fromisoformat(str(value).replace('Z', '+00:00').replace(' ', 'T', 1))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        return None  # no zone: not authoritative
    return stamp.timestamp()


def seconds(start, end):
    return round(end - start, 1) if start is not None and end is not None and end >= start else UNKNOWN


def probe(cmd, timeout=20) -> str:
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace',
                              timeout=timeout, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return UNKNOWN
    out = (done.stdout or '').strip()
    return out.splitlines()[0].strip() if done.returncode == 0 and out else UNKNOWN


def versions() -> dict:
    os_build = UNKNOWN
    try:
        os_build = f'{platform.system()} {platform.release()} build {sys.getwindowsversion().build}'
    except AttributeError:
        os_build = platform.platform() or UNKNOWN
    docker = probe(['docker', 'version', '--format', 'client {{.Client.Version}} server {{.Server.Version}}'])
    if docker == UNKNOWN:
        docker = probe(['docker', 'version', '--format', 'client {{.Client.Version}}'])
    return {'python': sys.version.split()[0], 'hermes': probe(['hermes', '--version']), 'docker': docker,
            'git': probe(['git', '--version']), 'os_build': os_build}


def long_paths_enabled():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\FileSystem') as key:
            return bool(winreg.QueryValueEx(key, 'LongPathsEnabled')[0])
    except (ImportError, OSError):
        return UNKNOWN


def prerequisites() -> dict:
    try:
        sys.path.insert(0, str(REPO / 'setup'))
        import bootstrap
        todo = bootstrap.preflight(no_mailpit=False)
    except Exception as exc:  # noqa: BLE001 - diagnostics must never fail on this
        return {'preflight_missing': UNKNOWN, 'preflight_error': type(exc).__name__,
                'long_paths_enabled': long_paths_enabled()}
    return {'preflight_missing': todo, 'long_paths_enabled': long_paths_enabled()}


def source() -> dict:
    return {'commit': probe(['git', '-C', str(REPO), 'rev-parse', 'HEAD']), 'harness': 'hermes',
            'attempt_id': uuid.uuid4().hex}


# --- logs ----------------------------------------------------------------------------------------------

CATEGORIES = (('model-key', r'api key|model key|provider|unauthori[sz]ed|\b401\b|hermes model'),
              ('packages', r'packages?\b|\bpip\b|requirements'),
              ('mailpit', r'mailpit|smtp'),
              ('docker', r'docker'),
              ('enrollment', r'enroll|owner key|owner ledger|owner controls|readback|role-bindings|session'),
              ('hermes', r'hermes'),
              ('python', r'python'),
              ('desk', r'\bdesk\b'))
STEP_LINE = re.compile(r'^\s*\[(?:start\s+)?\d+/\d+\]\s*(.+)$', re.I)
STEP_NAME = re.compile(r'step "([^"]*)"', re.I)


def classify(text: str) -> str | None:
    for name, pattern in CATEGORIES:
        if re.search(pattern, text, re.I):
            return name
    return None


def log_info(path: Path) -> dict:
    """What one setup log says, without any of its text: sha256, exit code, (category, phase) per failure."""
    info = {'log': Path(path).name, 'sha256': UNKNOWN, 'exit_code': UNKNOWN, 'failures': [],
            'failure_count': 0, 'span_seconds': UNKNOWN}
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return info
    info['sha256'] = hashlib.sha256(raw).hexdigest()
    stamps, phase, codes = [], UNKNOWN, []
    for line in raw.decode('utf-8', 'replace').splitlines():
        codes += [int(code) for code in EXIT_PATTERN.findall(line)]
        step = STEP_LINE.match(line)
        if step:
            phase = classify(step[1]) or 'other'
        if FAIL_PATTERN.search(line):
            info['failure_count'] += 1
            named = STEP_NAME.search(line)
            if named:
                where = classify(named[1]) or 'other'
                category = where
            else:
                where = phase
                category = classify(line) or 'other'
            if len(info['failures']) < MAX_FAIL_LINES:
                info['failures'].append({'category': category, 'phase': where})
        found = ISO_PATTERN.search(line)
        if found and parse_time(found[1]) is not None:
            stamps.append(parse_time(found[1]))
    if codes:
        info['exit_code'] = codes[-1]
    if len(stamps) >= 2:
        info['span_seconds'] = seconds(stamps[0], stamps[-1])
    return info


# --- desk records --------------------------------------------------------------------------------------

def sample_item(desk: Path):
    """(folder, number) of the sample email's captured item, else the first captured item, else None."""
    first = None
    for folder in ('inbox', 'originals', 'no-work'):
        try:
            items = sorted(p for p in (desk / folder).iterdir() if p.is_dir() and p.name.isdigit())
        except OSError:
            continue
        for item in items:
            first = first or (folder, item.name)
            try:
                if PO in (item / 'message.eml').read_text(encoding='utf-8', errors='replace'):
                    return folder, item.name
            except OSError:
                continue
    return first


def ledger_entry(desk: Path, number: str):
    ledger = read_dict(desk / 'output' / 'receiving-ledger.json')
    try:
        key = (ledger.get('orders') or {}).get(number)
        return next((e for e in ((ledger.get('shipments') or {}).get(key) or {}).get('submissions', [])
                     if e.get('order') == number), None)
    except (AttributeError, TypeError):
        return None


def inside(desk: Path, rel) -> Path | None:
    try:
        path = (desk / str(rel)).resolve()
        path.relative_to(desk.resolve())
        return path
    except (ValueError, OSError):
        return None


def mailpit_counts(desk: Path) -> dict:
    mail = read_json(desk / 'mail.json')
    base = str(mail.get('mailpit_http', '')) if isinstance(mail, dict) else ''
    out = {'total': UNKNOWN, 'from_desk_mailbox': UNKNOWN}
    if not re.match(r'^http://(127\.0\.0\.1|localhost|\[::1\]):\d+/?$', base):
        return out  # only a loopback Mailpit is ever contacted
    base = base.rstrip('/')

    def get(path):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # loopback only: never via a proxy
        with opener.open(base + path, timeout=5) as reply:
            return json.loads(reply.read().decode('utf-8', 'replace'))
    try:
        out['total'] = get('/api/v1/messages?limit=1').get('total', UNKNOWN)
        out['from_desk_mailbox'] = get('/api/v1/search?query=from%3Areceiving-desk%40agentware.local&limit=1'
                                       ).get('messages_count', UNKNOWN)
    except (OSError, ValueError, AttributeError):
        pass
    return out


def stop_state(desk: Path) -> dict:
    run = read_dict(desk / 'current-objectives.json').get('run')
    if not isinstance(run, dict):
        return {'state': UNKNOWN}
    held = run.get('owner_hold') is True
    return {'state': 'stopped (owner hold)' if held else ('run on' if run.get('enabled') else 'run off'),
            'run_enabled': run.get('enabled'), 'owner_hold': run.get('owner_hold'), 'set_by': run.get('set_by'),
            'at': iso(run['at']) if run.get('at') else UNKNOWN}


def task_close_time(desk: Path, number: str):
    record = read_dict(desk / 'current-objectives.json')
    tasks = record.get('closed_tasks')
    for task in tasks if isinstance(tasks, list) else []:
        if isinstance(task, dict) and str(task.get('order') or '').replace('\\', '/').endswith(
                f'work-orders/{number}/order.md'):
            for key in ('closed_at', 'closed_utc', 'at'):
                if parse_time(task.get(key)) is not None:
                    return parse_time(task[key]), True
            return None, True
    return None, False


def jsonl_span(path: Path):
    """(first, last) epoch of a monitor.jsonl whose lines carry a timestamp; else (None, None)."""
    stamps = []
    try:
        for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                for key in ('at', 'ts', 'time', 'timestamp', 'time_utc'):
                    if parse_time(row.get(key)) is not None:
                        stamps.append(parse_time(row[key]))
                        break
    except OSError:
        pass
    return (stamps[0], stamps[-1]) if len(stamps) >= 2 else (None, None)


def timings(desk: Path, logs: list) -> dict:
    out = {'setup_seconds': UNKNOWN, 'check_seconds': UNKNOWN, 'start_to_ready_seconds': UNKNOWN,
           'trigger_utc': UNKNOWN, 'report_saved_utc': UNKNOWN, 'reply_destination_utc': UNKNOWN,
           'task_closed_utc': UNKNOWN, 'report_file_mtime_utc_hint': UNKNOWN, 'trigger_to_report_seconds': UNKNOWN,
           'trigger_to_reply_seconds': UNKNOWN, 'trigger_to_task_close_seconds': UNKNOWN,
           'reply_state': UNKNOWN, 'stop': stop_state(desk)}
    for info in logs:
        name = info['log'].lower()
        for field, word in (('setup_seconds', 'setup'), ('check_seconds', 'check')):
            if word in name and out[field] == UNKNOWN and info['span_seconds'] != UNKNOWN:
                out[field] = info['span_seconds']
    start = read_dict(desk / '.start' / 'start-report.json')
    if start:
        out['start_to_ready_seconds'] = seconds(parse_time(start.get('started_at')),
                                                parse_time(start.get('finished_at')))
    for name in ('monitor.jsonl', '.start/monitor.jsonl'):
        first, last = jsonl_span(desk / name)
        if first is not None and out['start_to_ready_seconds'] == UNKNOWN:
            out['monitor_jsonl_span_seconds'] = seconds(first, last)
    item = sample_item(desk)
    if not item:
        return out
    folder, number = item
    trigger = parse_time(read_dict(desk / folder / number / 'source.json').get('received_utc'))
    out['trigger_utc'] = iso(trigger) if trigger is not None else UNKNOWN
    entry = ledger_entry(desk, number)
    report = inside(desk, (entry or {}).get('report') or REPORT_REL)
    saved = None  # a recorded timestamp only; a file time is kept apart, as a hint
    for key in ('report_saved_at', 'report_at', 'reported_at', 'report_utc'):
        saved = parse_time((entry or {}).get(key))
        if saved is not None:
            break
    out['report_saved_utc'] = iso(saved) if saved is not None else UNKNOWN
    try:
        out['report_file_mtime_utc_hint'] = iso(report.stat().st_mtime) if report and report.is_file() else UNKNOWN
    except OSError:
        pass
    reply = (entry or {}).get('reply') or {}
    out['reply_state'] = reply.get('state', UNKNOWN)
    dest = parse_time((reply.get('proven_delivery') or {}).get('at'))
    out['reply_destination_utc'] = iso(dest) if dest is not None else UNKNOWN
    closed, found = task_close_time(desk, number)
    out['task_closed_utc'] = iso(closed) if closed is not None else UNKNOWN
    out['task_close_recorded'] = found
    out['trigger_to_report_seconds'] = seconds(trigger, saved)
    out['trigger_to_reply_seconds'] = seconds(trigger, dest)
    out['trigger_to_task_close_seconds'] = seconds(trigger, closed)
    return out


def one_threaded_reply(desk: Path, rows):
    """True or False only on the existing checkers' proof, else UNKNOWN. run_report's unique-destination verdict
    for the item decides ('sent' is one proven copy; 'duplicate' or 'not-sent' is proven not one), and the
    read-only `setup/sample.py --check` must agree the sample finished before True is given."""
    item = sample_item(desk)
    result = {'value': UNKNOWN, 'sample_check_exit': UNKNOWN, 'run_report_reply_status': UNKNOWN}
    if not item or not isinstance(rows, list):
        return result
    row = next((r for r in rows if r.get('item_id') == item[1]), None)
    status = (row or {}).get('reply_status') or UNKNOWN
    result['run_report_reply_status'] = status
    try:
        done = subprocess.run([sys.executable, '-B', str(REPO / 'setup' / 'sample.py'), '--desk', str(desk), '--check'],
                              capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL, cwd=str(REPO))
        result['sample_check_exit'] = done.returncode
    except (OSError, subprocess.SubprocessError):
        return result
    if status == 'sent' and result['sample_check_exit'] == 0:
        result['value'] = True
    elif status in ('duplicate', 'not-sent'):
        result['value'] = False
    return result


def outcome(desk: Path, csv_rows) -> dict:
    out = {'report_present': False, 'report_sha256': UNKNOWN, 'ledger_reply_state': UNKNOWN,
           'ledger_destination_count': UNKNOWN, 'mailpit': mailpit_counts(desk),
           'one_threaded_reply': one_threaded_reply(desk, csv_rows), 'run_report_rows': csv_rows}
    item = sample_item(desk)
    entry = ledger_entry(desk, item[1]) if item else None
    report = inside(desk, (entry or {}).get('report') or REPORT_REL)
    try:
        if report and report.is_file():
            out['report_present'] = True
            out['report_sha256'] = hashlib.sha256(report.read_bytes()).hexdigest()
    except OSError:
        pass
    if entry:
        reply = entry.get('reply') or {}
        out['ledger_reply_state'] = reply.get('state', UNKNOWN)
        count = (reply.get('destination') or {}).get('count')
        out['ledger_destination_count'] = count if count is not None else UNKNOWN
    return out


# --- the folder ----------------------------------------------------------------------------------------

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_redacted(red: Redactor, out: Path, name: str, text: str) -> Path:
    target = out / name
    target.write_text(red.text(text), encoding='utf-8', newline='\n')
    return target


START_FIELDS = ('schema', 'permissions', 'started_at', 'finished_at', 'steps', 'ready', 'ready_with_warnings')
RUN_FIELDS = ('enabled', 'owner_hold', 'set_by', 'at')
MONITOR_FIELDS = ('state', 'pid', 'started_at', 'updated_at', 'heartbeat', 'restarts', 'child_pid')


def scalars(source, names) -> dict:
    """Only the named fields, and only when they are plain short values."""
    out = {}
    for name in names:
        if not isinstance(source, dict) or name not in source:
            continue
        value = source[name]
        if isinstance(value, (bool, int, float)) or value is None:
            out[name] = value
        elif isinstance(value, str):
            out[name] = value[:80]
    return out


def start_summary(desk: Path):
    """An allowlisted subset of start-report.json; owner key path, readback, replies and the rest are never copied."""
    start = read_dict(desk / '.start' / 'start-report.json')
    if not start:
        return None
    out = scalars(start, START_FIELDS)
    if isinstance(start.get('steps'), list):
        out['steps'] = [str(x)[:80] for x in start['steps'][:20]]
    for key in ('run_before', 'run_after', 'run_final'):
        if isinstance(start.get(key), dict):
            out[key] = scalars(start[key], RUN_FIELDS)
    if isinstance(start.get('access_problems'), dict):
        out['access_problem_roles'] = sorted(str(r)[:20] for r, text in start['access_problems'].items() if text)
    out['note'] = 'allowlisted subset of start-report.json'
    return out


def monitor_status(desk: Path) -> dict:
    """An allowlisted subset of the monitor's own state files, read directly (monitor.py --status would create
    its folder in the desk); process locks are not probed."""
    base = desk / '.monitor'
    supervisor, child = read_dict(base / 'supervisor.json'), read_dict(base / 'monitor.json')
    records = child.get('records')
    return {'supervisor': scalars(supervisor, MONITOR_FIELDS) if supervisor else UNKNOWN,
            'monitor': dict(scalars(child, MONITOR_FIELDS), record_count=len(records) if isinstance(records, dict) else UNKNOWN)
            if child else UNKNOWN, 'stop_flag': (base / 'stop.flag').exists(),
            'note': 'allowlisted subset of the state files; process locks are not probed'}


def run_the_report(desk: Path, red: Redactor, out: Path):
    """Run tools/run_report.py into a scratch folder, then keep a redacted copy. -> (rows, exit note)."""
    scratch = Path(tempfile.mkdtemp(prefix='aw-diag-'))
    try:
        target = scratch / 'run-report.csv'
        try:
            done = subprocess.run([sys.executable, '-B', str(REPO / 'tools' / 'run_report.py'), '--root', str(desk),
                                   '--out', str(target)], capture_output=True, text=True, timeout=120,
                                  stdin=subprocess.DEVNULL, cwd=str(REPO))
            note = f'run_report exit {done.returncode}'
        except (OSError, subprocess.SubprocessError) as exc:
            return UNKNOWN, f'run_report failed to run: {type(exc).__name__}'
        if not target.is_file():
            return UNKNOWN, note + '; no CSV written'
        text = target.read_text(encoding='utf-8')
        write_redacted(red, out, 'run-report.csv', text)
        rows = list(csv.DictReader(io.StringIO(red.text(text))))
        return rows, note
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def self_check(red: Redactor, out: Path) -> list:
    """Files in OUT that still hold the user name or home path; each is removed. -> [(file, what)]."""
    bad = []
    for path in sorted(p for p in out.rglob('*') if p.is_file()):
        try:
            text = path.read_bytes().decode('utf-8', 'replace') + path.name
        except OSError:
            continue
        what = red.leaks(text)
        if what:
            bad.append((path.name, what))
            path.unlink()
    return bad


def build(desk: Path, out: Path, setup_logs=(), assisted=(), red: Redactor | None = None, route=UNKNOWN,
          observed=(), watched=False) -> tuple[dict, list]:
    red = red or Redactor()
    desk, out = Path(desk), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    logs = [log_info(Path(p)) for p in setup_logs]
    copied = []
    summary = start_summary(desk)
    if summary is not None:
        copied.append(write_redacted(red, out, 'start-report.json', json.dumps(summary, indent=1)))
    copied.append(write_redacted(red, out, 'monitor-status.json', json.dumps(monitor_status(desk), indent=1)))
    rows, note = run_the_report(desk, red, out) if desk.is_dir() else (UNKNOWN, 'no desk')
    if (out / 'run-report.csv').is_file():
        copied.append(out / 'run-report.csv')
    data = {'schema': 'agentware.diagnostics.v1', 'generated_utc': iso(datetime.now(timezone.utc).timestamp()),
            'source': source(), 'versions': versions(), 'prerequisites': prerequisites(),
            'timings': timings(desk, logs), 'outcome': dict(outcome(desk, rows), run_report_note=note),
            'route_observed': route,
            'observation': {'covered': list(observed), 'assistance': list(assisted)},
            'unattended': ((not assisted) if watched else UNKNOWN) if route == 'native' else
            (False if route in ('assisted', 'scripted') else UNKNOWN),
            'failures': {'setup_logs': [{k: v for k, v in i.items() if k != 'span_seconds'} for i in logs]},
            'evidence_hashes': {p.name: sha256(p) for p in copied}}
    (out / 'diagnostics.json').write_text(red.text(json.dumps(data, indent=2, ensure_ascii=False)),
                                          encoding='utf-8', newline='\n')
    data = json.loads((out / 'diagnostics.json').read_text(encoding='utf-8'))
    (out / 'diagnostics.md').write_text(red.text(markdown(data)), encoding='utf-8', newline='\n')
    return data, self_check(red, out)


def markdown(d: dict) -> str:
    t, o, v = d['timings'], d['outcome'], d['versions']
    lines = ['# Diagnostics', '',
             f'- Attempt: `{d["source"]["attempt_id"]}`; harness {d["source"]["harness"]}; commit `{d["source"]["commit"]}`',
             f'- Route observed: {d["route_observed"]}; unattended: {d["unattended"]}',
             f'- Observation covered: {d["observation"]["covered"] or UNKNOWN}',
             f'- Assistance given: {d["observation"]["assistance"] or "none recorded"}', '', '## Versions', '']
    lines += [f'- {k}: {val}' for k, val in v.items()]
    p = d['prerequisites']
    lines += ['', '## Prerequisites', '', f'- Missing (preflight): {p["preflight_missing"]}',
              f'- LongPathsEnabled: {p["long_paths_enabled"]}', '', '## Timings', '']
    for key in ('setup_seconds', 'check_seconds', 'start_to_ready_seconds', 'trigger_utc', 'report_saved_utc',
                'reply_destination_utc', 'task_closed_utc', 'trigger_to_report_seconds', 'trigger_to_reply_seconds',
                'trigger_to_task_close_seconds'):
        lines.append(f'- {key}: {t[key]}')
    lines += [f'- STOP state: {t["stop"]["state"]}', '', '## Outcome', '',
              f'- Report present: {o["report_present"]} (sha256 {o["report_sha256"]})',
              f'- Ledger reply state: {o["ledger_reply_state"]}; ledger destination count: {o["ledger_destination_count"]}',
              f'- One threaded reply (checker proof only): {o["one_threaded_reply"]["value"]} '
              f'(sample check exit {o["one_threaded_reply"]["sample_check_exit"]}, '
              f'run_report reply_status {o["one_threaded_reply"]["run_report_reply_status"]})',
              f'- Mailpit messages: {o["mailpit"]["total"]} total, {o["mailpit"]["from_desk_mailbox"]} from the desk mailbox',
              f'- run-report: {o["run_report_note"]}']
    if isinstance(o['run_report_rows'], list):
        lines += [f'  - item {r.get("item_id")}: decision {r.get("intake_decision")}, reply {r.get("reply_status")}'
                  for r in o['run_report_rows']]
    lines += ['', '## Failures', '']
    logs = d['failures']['setup_logs']
    if not logs:
        lines.append('- no setup logs given')
    for log in logs:
        lines.append(f'- {log["log"]} (sha256 {log["sha256"]}): exit code {log["exit_code"]}, '
                     f'{log["failure_count"]} failure line(s)')
        lines += [f'  - category {f["category"]}, phase {f["phase"]}' for f in log['failures'][:10]]
    lines += ['', '## Evidence hashes', ''] + [f'- {k}: {h}' for k, h in d['evidence_hashes'].items()]
    return '\n'.join(lines) + '\n'


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--desk', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--setup-log', action='append', default=[], type=Path, help='a setup/start output log (repeatable)')
    ap.add_argument('--route', choices=('native', 'assisted', 'scripted'), default=UNKNOWN,
                    help='route_observed: how the watcher saw the run go (default UNKNOWN)')
    ap.add_argument('--observed', action='append', default=[], metavar='NOTE', help='what the watcher covered (repeatable)')
    ap.add_argument('--assisted', action='append', default=[], metavar='NOTE',
                    help='any assistance given, and why (repeatable)')
    ap.add_argument('--watched-trigger-to-result', action='store_true',
                    help='the watcher positively observed the whole interval from trigger to result; without '
                         'this, unattended is UNKNOWN')
    args = ap.parse_args(argv)
    desk, out = args.desk.resolve(), args.out.resolve()
    if out == desk or desk in out.parents or out in desk.parents:
        print('--out must be a folder outside the desk (and not contain it)', file=sys.stderr)
        return 2
    data, leaks = build(desk, out, args.setup_log, args.assisted, route=args.route,
                         observed=args.observed, watched=args.watched_trigger_to_result)
    if leaks:
        for name, what in leaks:
            print(f'DIAGNOSTICS LEAK CHECK FAILED: {name} still held {what}; the file was removed.', file=sys.stderr)
        print('Do not copy this folder back until the leak is fixed.', file=sys.stderr)
        return 3
    print(f'wrote {out / "diagnostics.json"} and {out / "diagnostics.md"} (self-check clean)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
