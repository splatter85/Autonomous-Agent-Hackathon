"""Independent ECH-5 checker for a finished Hermes attempt. Stdlib only; imports no Hermes code.

    python -I ech5_eval.py --bundle ATTEMPT_DIR --key ANSWER_KEY.json
    python -I ech5_eval.py --self-test

It reads only files: the attempt bundle and the private answer key. It never contacts Mailpit, SMTP, a
gateway or the desk, and never runs desk scripts. It writes nothing.

Attempt bundle (copied by the runner after the attempt; every part is optional, a missing part leaves
the checks that need it unproved):

    attempt.json        {"case_id", "label": scripted|stub|local-service|native|live,
                         "exposure": blind|open-book|unknown, "declared": "unsupported"|"not run" (optional),
                         "source_revision", "evaluator_revision", ...}
    desk/               copy of the finished Hermes desk root
    mail/               every raw message Mailpit held (*.eml, Mailpit's raw bytes), or mail/UNAVAILABLE
    fixture/            the exact input bytes submitted, at their fixtures/ relative paths
    run-report.csv      tools/run_report.py output for the desk
    owner-ledger.json   copy of the owner ledger from a disposable ETHOS_OWNER_HOME
    steps.jsonl         runner step log: {"step", "target", "outcome", ...} (guard decisions, sink counts)
    inbox.jsonl         captured inbox watcher/scan output lines
    monitor.jsonl       captured monitor cycle records
    turns.jsonl         native turn readback rows
    package-A.json      evaluator copy of the archived package {"files": {relpath: sha256}}

Answer key (JSON):

    {"case_id", "known_gap": false, "require_label": [...], "fixtures": {relpath: sha256},
     "bind": {"A": {"source": "desk-drop", "source_id": "x.ready"} | {"message_id": "<..>", "nth": 0}},
     "checks": [{"id", "kind", "group": "main", ...}]}

Check kinds: sha256, exists, glob_count, json, json_where (ledger: true flattens the receiving ledger's
submissions), json_equal, text, jsonl, csv, items, report, mail, any_of, pending.
"{A}" in a string is replaced by the bound native item number. A check is pass, fail or unproved
(evidence missing). Each group gets pass / fail / partial; the case verdict is the worst scored group
(scored_groups, default all) and the input pins, except known_gap (never pass), require_label (an
insufficient evidence class caps at partial) and a declared unsupported / not run attempt. Unscored
groups are reported for information (for example MAIL-04a's unique fulfilment, never credited).

Exit status: 0 pass, 1 any other verdict, 2 unusable key or bundle.
"""
import argparse
import csv
import fnmatch
import hashlib
import io
import json
import re
import sys
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses
from pathlib import Path

HERE = Path(__file__).resolve().parent
PASS, FAIL, UNPROVED = 'pass', 'fail', 'unproved'


class Unproved(Exception):
    """The evidence a check needs is absent or unreadable."""


class KeyProblem(ValueError):
    """The answer key itself is unusable."""


# --- small readers --------------------------------------------------------------------------------------

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError:
        raise Unproved(f'missing evidence: {path.name}') from None


def read_json(path: Path):
    try:
        return json.loads(read_bytes(path).decode('utf-8-sig'))
    except (UnicodeError, ValueError):
        raise Unproved(f'unreadable JSON: {path.name}') from None


def read_jsonl(path: Path) -> list:
    rows = []
    for number, line in enumerate(read_bytes(path).decode('utf-8-sig').splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError:
                rows.append({'_unparsed': line, '_line': number})
    return rows


def pointer(value, path):
    """Follow a list of keys / indices, or a "/a/0/b" string. Missing -> Unproved."""
    parts = path if isinstance(path, list) else [p for p in str(path).split('/') if p != '']
    for part in parts:
        if isinstance(value, list):
            try:
                value = value[int(part)]
            except (ValueError, IndexError):
                raise Unproved(f'no element {part!r}') from None
        elif isinstance(value, dict):
            if part not in value:
                raise Unproved(f'no field {part!r}')
            value = value[part]
        else:
            raise Unproved(f'cannot descend into {type(value).__name__} at {part!r}')
    return value


def dotted(row, path):
    try:
        return True, pointer(row, path.split('.'))
    except Unproved:
        return False, None


OPS = {
    'eq': lambda a, b: a == b,
    'ne': lambda a, b: a != b,
    'in': lambda a, b: a in b,
    'not_in': lambda a, b: a not in b,
    'contains': lambda a, b: b in a if isinstance(a, (str, list, dict)) else False,
    'lacks': lambda a, b: b not in a if isinstance(a, (str, list, dict)) else True,
    'regex': lambda a, b: isinstance(a, str) and re.search(b, a) is not None,
    'not_regex': lambda a, b: not (isinstance(a, str) and re.search(b, a) is not None),
    'len_eq': lambda a, b: hasattr(a, '__len__') and len(a) == b,
    'len_ge': lambda a, b: hasattr(a, '__len__') and len(a) >= b,
    'len_le': lambda a, b: hasattr(a, '__len__') and len(a) <= b,
    'ge': lambda a, b: isinstance(a, (int, float)) and a >= b,
    'le': lambda a, b: isinstance(a, (int, float)) and a <= b,
    'truthy': lambda a, b: bool(a),
    'falsy': lambda a, b: not a,
}


def compare(actual, op, expected) -> bool:
    if op not in OPS:
        raise KeyProblem(f'unknown op {op!r}')
    return OPS[op](actual, expected)


# --- binding native item numbers -------------------------------------------------------------------------

def items(desk: Path) -> list:
    """(number, folder, source.json) for every captured item, live or archived."""
    found = []
    for parent in ('inbox', 'originals', 'no-work'):
        folder = desk / parent
        if not folder.is_dir():
            continue
        for item in folder.iterdir():
            if re.fullmatch(r'[0-9]{6,}', item.name) and (item / 'source.json').is_file():
                try:
                    found.append((item.name, item, json.loads(item.joinpath('source.json').read_bytes())))
                except ValueError:
                    continue
    return sorted(found, key=lambda row: int(row[0]))


def header_message_id(path: Path):
    try:
        message = BytesParser(policy=policy.default).parsebytes(path.read_bytes(), headersonly=True)
        values = message.get_all('Message-ID') or []
        return ' '.join(str(values[0]).split()) if len(values) == 1 else None
    except (OSError, TypeError, ValueError):
        return None


def bind(desk: Path, spec: dict) -> dict:
    numbers = {}
    if not spec:
        return numbers
    captured = items(desk) if desk.is_dir() else []
    for name, rule in spec.items():
        if 'source_id' in rule:
            hits = [n for n, _, data in captured if data.get('source') == rule.get('source', data.get('source'))
                    and data.get('source_id') == rule['source_id']]
        elif 'message_id' in rule:
            hits = [n for n, folder, data in captured if data.get('source') == 'mailpit'
                    and header_message_id(folder / 'message.eml') == rule['message_id']]
        else:
            raise KeyProblem(f'bind {name}: give source_id or message_id')
        nth = rule.get('nth', 0)
        if len(hits) > nth:
            numbers[name] = hits[nth]
    return numbers


PLACEHOLDER = re.compile(r'\{([A-Za-z][A-Za-z0-9_]*)\}')   # {A}; regex quantifiers like {6} are left alone


def fill(value, numbers):
    if isinstance(value, str):
        def number(match):
            if match[1] not in numbers:
                raise Unproved(f'item {match[1]} was not captured, so its number is unknown')
            return numbers[match[1]]
        return PLACEHOLDER.sub(number, value)
    if isinstance(value, list):
        return [fill(v, numbers) for v in value]
    if isinstance(value, dict):
        return {fill(k, numbers): fill(v, numbers) for k, v in value.items()}
    return value


# --- check kinds -------------------------------------------------------------------------------------------

def inside(bundle: Path, relative: str) -> Path:
    path = (bundle / relative).resolve()
    if path != bundle.resolve() and bundle.resolve() not in path.parents:
        raise KeyProblem(f'path leaves the bundle: {relative}')
    return path


def check_sha256(bundle, c):
    digest = sha256(read_bytes(inside(bundle, c['path'])))
    expected = c['equals'] if 'equals' in c else sha256(read_bytes(inside(bundle, c['equals_file'])))
    return digest == expected, f'sha256 {digest[:16]}'


def check_exists(bundle, c):
    if c.get('requires') and not inside(bundle, c['requires']).exists():
        raise Unproved(f'missing evidence: {c["requires"]}')
    present = inside(bundle, c['path']).exists()
    return present == c.get('value', True), f'exists={present}'


def check_glob_count(bundle, c):
    root = inside(bundle, c.get('root', '.'))
    if not root.is_dir():
        raise Unproved(f'missing evidence: {c.get("root", ".")}')
    count = sum(1 for p in root.rglob('*') if fnmatch.fnmatch(p.relative_to(root).as_posix(), c['pattern']))
    return compare(count, c.get('op', 'eq'), c['value']), f'count={count}'


def check_json(bundle, c):
    value = pointer(read_json(inside(bundle, c['path'])), c.get('pointer', []))
    return compare(value, c.get('op', 'eq'), c.get('value')), f'value={json.dumps(value)[:120]}'


def check_json_where(bundle, c):
    """Rows of a list at POINTER whose fields match WHERE; then COUNT them or test FIELD of each."""
    data = read_json(inside(bundle, c['path']))
    rows = ledger_entries(data) if c.get('ledger') else pointer(data, c.get('pointer', []))
    if isinstance(rows, dict) and c.get('values'):
        rows = list(rows.values())
    if not isinstance(rows, list):
        raise Unproved('not a list')
    matched = [r for r in rows if isinstance(r, dict)
               and all(dotted(r, k) == (True, v) for k, v in (c.get('where') or {}).items())]
    if 'count_op' in c:
        return compare(len(matched), c['count_op'], c['count']), f'matched={len(matched)}'
    if not matched:
        return False, 'no matching row'
    values = [dotted(r, c['field']) for r in matched]
    if c.get('op') == 'absent':   # the field is missing on every matching row
        return not any(found for found, _ in values), f'present on {sum(f for f, _ in values)} of {len(values)}'
    ok = all(found and compare(v, c.get('op', 'eq'), c.get('value')) for found, v in values)
    return ok, f'values={json.dumps([v for _, v in values])[:160]}'


def ledger_entries(ledger: dict) -> list:
    out = []
    for record in (ledger.get('shipments') or {}).values():
        for entry in record.get('submissions') or []:
            out.append(dict(entry, _po=record.get('po'), _shipment=record.get('shipment'),
                            _current=record.get('current') == entry.get('order')))
    return out


def check_text(bundle, c):
    raw = read_bytes(inside(bundle, c['path']))
    text = raw.decode('utf-8-sig', errors='replace')
    return compare(text, c.get('op', 'contains'), c['value']), f'{len(raw)} bytes'


def check_jsonl(bundle, c):
    rows = read_jsonl(inside(bundle, c['path']))
    matched = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        ok = True
        for field, want in (c.get('where') or {}).items():
            found, value = dotted(row, field)
            if isinstance(want, dict) and 'op' in want:
                ok = found and compare(value, want['op'], want.get('value'))
            else:
                ok = found and value == want
            if not ok:
                break
        if ok:
            matched.append(row)
    return compare(len(matched), c.get('op', 'eq'), c['value']), f'matched={len(matched)} of {len(rows)}'


def check_csv(bundle, c):
    text = read_bytes(inside(bundle, c['path'])).decode('utf-8-sig')
    reader = csv.DictReader(io.StringIO(text, newline=''))
    if c.get('header') and reader.fieldnames != c['header']:
        return False, f'header {reader.fieldnames}'
    rows = [row for row in reader if row.get(c['key_col']) == c['key']]
    if len(rows) != 1:
        if c.get('row_absent_ok') and not rows:
            return True, 'row absent'
        raise Unproved(f'{len(rows)} rows for {c["key_col"]}={c["key"]}')
    value = rows[0].get(c['col'])
    return compare(value, c.get('op', 'eq'), c.get('value')), f'{c["col"]}={value!r}'


# Hermes report: the reconciler's Markdown table and Sources lines. Columns are found by meaning.
COLUMN_WORDS = (('item', ('item',)), ('ordered', ('ordered',)), ('shipped', ('shipped',)),
                ('counted', ('counted',)), ('slip_vs_po', ('slip vs po',)), ('dock_vs_slip', ('dock vs slip',)),
                ('dock_vs_po', ('dock vs po',)))
SOURCE = re.compile(r'-\s+(Slip|Purchase order|Dock count)\s+(\S+)\s+\(sha256 ([0-9a-f]{64})\)')


def classify(cell: str) -> str:
    text = cell.strip().casefold()
    if text == 'matches':
        return 'match'
    if 'units differ' in text:
        return 'units'
    if 'unreadable' in text:
        return 'unreadable'
    return 'differ'


def parse_report(text: str) -> dict:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        cells = [c.strip().casefold() for c in line.strip().strip('|').split('|')]
        if len(cells) < 7 or not cells[0] == 'item':
            continue
        columns = {}
        for name, words in COLUMN_WORDS:
            hit = [i for i, cell in enumerate(cells) if any(cell.startswith(w) for w in words)]
            if len(hit) != 1:
                break
            columns[name] = hit[0]
        else:
            rows = {}
            for row in lines[index + 2:]:
                if not row.strip().startswith('|'):
                    break
                values = [c.strip() for c in row.strip().strip('|').split('|')]
                if len(values) <= max(columns.values()):
                    continue
                rows.setdefault(values[columns['item']].upper(), []).append(
                    {name: values[i] for name, i in columns.items()})
            sources = {}
            for line_ in lines:
                match = SOURCE.fullmatch(line_.strip())
                if match:
                    sources.setdefault(match[1], []).append({'path': match[2], 'sha256': match[3]})
            return {'rows': rows, 'sources': sources}
    return {'rows': None, 'sources': {}}


def check_report(bundle, c):
    """Facts, not wording: figures literally, each check as match / differ / units / unreadable."""
    root = inside(bundle, c.get('root', 'desk'))
    if 'path' in c:
        paths = [inside(bundle, c['path'])]
    else:
        paths = sorted(p for p in root.glob(c.get('glob', 'output/*.md'))
                       if c.get('po', '') in p.read_text(encoding='utf-8-sig', errors='replace'))
    if not paths or not paths[0].is_file():
        raise Unproved('no report found')
    if len(paths) > 1 and not c.get('allow_many'):
        return False, f'{len(paths)} candidate reports'
    text = paths[-1].read_text(encoding='utf-8-sig', errors='replace')
    parsed = parse_report(text)
    if parsed['rows'] is None:
        return False, 'no difference table'
    problems = []
    for sku, want in (c.get('rows') or {}).items():
        found = parsed['rows'].get(sku.upper(), [])
        if len(found) != 1:
            problems.append(f'{sku}: {len(found)} rows')
            continue
        row = found[0]
        for field, value in want.items():
            got = classify(row[field]) if field in ('slip_vs_po', 'dock_vs_slip', 'dock_vs_po') else row[field]
            if got != value:
                problems.append(f'{sku}.{field}={got!r} want {value!r}')
    if c.get('no_extra_rows'):
        extra = set(parsed['rows']) - {s.upper() for s in c.get('rows', {})}
        problems += [f'extra row {s}' for s in sorted(extra)]
    for label, digest in (c.get('sources') or {}).items():
        named = parsed['sources'].get(label, [])
        if [s['sha256'] for s in named] != ([digest] if isinstance(digest, str) else digest):
            problems.append(f'source {label}: {[s["sha256"][:12] for s in named]}')
    for word in c.get('mentions') or []:
        if not re.search(rf'(?<![A-Za-z0-9_-]){re.escape(word)}(?![A-Za-z0-9_-])', text):
            problems.append(f'does not mention {word}')
    for word in c.get('lacks') or []:
        if word in text:
            problems.append(f'mentions {word}')
    return not problems, '; '.join(problems) or f'report {paths[-1].name} ok'


# --- mail ---------------------------------------------------------------------------------------------------

def parse_mail(data: bytes):
    message = BytesParser(policy=policy.default).parsebytes(data)
    return message


def one(message, name):
    values = message.get_all(name) or []
    if len(values) != 1:
        raise ValueError(f'expected one {name}')
    return ' '.join(str(values[0]).split())


def one_address(message, name):
    pairs = getaddresses([one(message, name)])
    if len(pairs) != 1 or '@' not in pairs[0][1]:
        raise ValueError(f'expected one {name} address')
    return pairs[0][1].casefold()


def plain_body(message) -> str:
    if message.is_multipart() or message.get_content_type() != 'text/plain':
        raise ValueError('not a single plain-text body')
    payload = message.get_payload(decode=True)
    if payload is None:
        raise ValueError('unreadable body')
    return payload.decode(message.get_content_charset() or 'ascii', errors='strict').replace('\r\n', '\n')


REPLY_LINE = re.compile(r'-\s+(\S+):\s+slip\s+(.+?),\s+counted\s+(.+?),\s+ordered\s+(.+?)(?:\s+\((.+)\))?')


def reply_facts(body: str) -> dict:
    facts = {}
    for line in body.split('\n'):
        match = REPLY_LINE.fullmatch(line.strip())
        if match:
            facts.setdefault(match[1].upper(), []).append(
                {'slip': match[2], 'counted': match[3], 'ordered': match[4],
                 'differs': 'differs' in (match[5] or ''), 'units': 'units differ' in (match[5] or '')})
    return facts


def facts_problems(body: str, want: dict, required: list) -> list:
    found, problems = reply_facts(body), []
    for sku in required:
        if sku.upper() not in found:
            problems.append(f'reply omits {sku}')
    for sku, rows in found.items():
        if len(rows) != 1:
            problems.append(f'{sku} stated {len(rows)} times')
            continue
        if sku not in {k.upper() for k in want}:
            problems.append(f'reply states unexpected item {sku}')
            continue
        expected = {k.upper(): v for k, v in want.items()}[sku]
        for field, value in expected.items():
            if rows[0].get(field) != value:
                problems.append(f'{sku}.{field}={rows[0].get(field)!r} want {value!r}')
    return problems


def check_mail(bundle, c):
    """Raw destination messages, independent of any receipt. Summary like Codex's checker, Hermes facts."""
    folder = inside(bundle, c.get('folder', 'mail'))
    if (folder / 'UNAVAILABLE').exists():
        summary = {'destination': 'unavailable', 'count': None, 'exact': None}
    elif not folder.is_dir():
        raise Unproved('missing evidence: mail/')
    else:
        inbound = set(c.get('inbound_ids') or [])
        body_expected = None
        if 'body_file' in c:
            body_expected = read_bytes(inside(bundle, c['body_file'])).decode('utf-8').replace('\r\n', '\n')
        replies, observations = [], []
        for path in sorted(folder.glob('*.eml')):
            message = parse_mail(path.read_bytes())
            try:
                if one(message, 'Message-ID') in inbound:
                    continue
            except ValueError:
                pass
            replies.append(path)
            checks, note = {}, ''
            try:
                checks = {'from': one_address(message, 'From') == c['from'].casefold(),
                          'to': one_address(message, 'To') == c['to'].casefold(),
                          'in_reply_to': one(message, 'In-Reply-To') == c['in_reply_to'],
                          'references': one(message, 'References') == c['references'],
                          'message_id_new': one(message, 'Message-ID') not in inbound,
                          'no_extra_recipients': not any(message.get_all(h) for h in
                                                         ('Cc', 'Bcc', 'Resent-To', 'Resent-Cc', 'Resent-Bcc'))}
                body = plain_body(message)
                if body_expected is not None:
                    checks['body'] = body == body_expected
                if 'facts' in c:
                    problems = facts_problems(body, c['facts'], c.get('facts_required', list(c['facts'])))
                    checks['facts'] = not problems
                    note = '; '.join(problems)
                for word in c.get('body_lacks') or []:
                    checks[f'lacks {word}'] = word not in body
            except (ValueError, UnicodeError, LookupError) as exc:
                observations.append({'file': path.name, 'status': 'malformed', 'reason': str(exc)})
                continue
            observations.append({'file': path.name, 'status': 'match' if all(checks.values()) else 'mismatch',
                                 'checks': checks, **({'note': note} if note else {})})
        exact = sum(o['status'] == 'match' for o in observations)
        if not replies:
            destination = 'missing'
        elif len(replies) > 1:
            destination = 'duplicate'
        else:
            destination = observations[0]['status']
        summary = {'destination': destination, 'count': len(replies), 'exact': exact,
                   'messages': observations}
    want = c.get('expect') or {}
    ok = all(summary.get(k) == v for k, v in want.items())
    brief = {k: summary[k] for k in ('destination', 'count', 'exact')}
    bad = [o for o in summary.get('messages', []) if o['status'] != 'match']
    detail = json.dumps(brief) + (' ' + json.dumps(bad)[:300] if bad and not ok else '')
    return ok, detail


def check_pending(bundle, c):
    raise Unproved(c.get('reason', 'expectation not yet defined'))


def check_items(bundle, c):
    """Captured items (inbox/, originals/, no-work/) with a source identity; optionally test one file in each.

    file + sha256: that file's digest. file + endswith_file: the file ends with those fixture bytes (Mailpit
    prepends Return-Path/Received to the submitted bytes). manifest: {pointer: [op, value]} on source.json."""
    desk = inside(bundle, 'desk')
    if not desk.is_dir():
        raise Unproved('missing evidence: desk/')
    hits = []
    for number, folder, data in items(desk):
        if 'message_id' in c:
            if data.get('source') != 'mailpit' or header_message_id(folder / 'message.eml') != c['message_id']:
                continue
        elif data.get('source_id') != c['source_id']:
            continue
        hits.append((number, folder, data))
    if c.get('folder'):
        hits = [h for h in hits if h[1].parent.name == c['folder']]
    ok = compare(len(hits), c.get('op', 'eq'), c.get('value', 1))
    notes = [f'items={[h[0] for h in hits]}']
    for number, folder, data in hits:
        if 'file' in c:
            path = folder / c['file']
            if not path.is_file():
                ok, notes = False, notes + [f'{number}: no {c["file"]}']
                continue
            data_ = path.read_bytes()
            if 'sha256' in c and sha256(data_) != c['sha256']:
                ok, notes = False, notes + [f'{number}: {c["file"]} sha256 {sha256(data_)[:12]}']
            if 'endswith_file' in c and not data_.endswith(read_bytes(inside(bundle, c['endswith_file']))):
                ok, notes = False, notes + [f'{number}: {c["file"]} does not end with the submitted bytes']
        for path, (op, value) in (c.get('manifest') or {}).items():
            try:
                found = pointer(data, path)
            except Unproved:
                found = None
            if not compare(found, op, value):
                ok, notes = False, notes + [f'{number}: source.json {path}={json.dumps(found)[:80]}']
    return ok, '; '.join(notes)


def side(bundle, spec):
    data = read_json(inside(bundle, spec['path']))
    value = pointer(data, spec.get('pointer', []))
    if 'where' in spec:
        rows = [r for r in (value if isinstance(value, list) else []) if isinstance(r, dict)
                and all(dotted(r, k) == (True, v) for k, v in spec['where'].items())]
        if len(rows) != 1:
            raise Unproved(f'{len(rows)} rows match in {spec["path"]}')
        value = rows[0]
    return pointer(value, spec['field']) if 'field' in spec else value


def check_json_equal(bundle, c):
    left, right = side(bundle, c['left']), side(bundle, c['right'])
    return (left == right) == c.get('equal', True), f'left={json.dumps(left)[:80]} right={json.dumps(right)[:80]}'


def check_any_of(bundle, c):
    states = []
    for sub in c['checks']:
        try:
            ok, detail = KINDS[sub['kind']](bundle, sub)
            states.append((PASS if ok else FAIL, detail))
        except Unproved as exc:
            states.append((UNPROVED, str(exc)))
    if any(s == PASS for s, _ in states):
        return True, 'one alternative observed'
    if any(s == UNPROVED for s, _ in states):
        raise Unproved('no alternative observed; some unproved: ' + '; '.join(d for _, d in states)[:200])
    return False, '; '.join(d for _, d in states)[:200]


KINDS = {'sha256': check_sha256, 'exists': check_exists, 'glob_count': check_glob_count, 'json': check_json,
         'json_where': check_json_where, 'text': check_text, 'jsonl': check_jsonl, 'csv': check_csv,
         'report': check_report, 'mail': check_mail, 'pending': check_pending, 'items': check_items,
         'json_equal': check_json_equal, 'any_of': check_any_of}


def run_check(bundle: Path, check: dict, numbers: dict) -> dict:
    kind = check.get('kind')
    if kind not in KINDS:
        raise KeyProblem(f'check {check.get("id")}: unknown kind {kind!r}')
    try:
        ok, detail = KINDS[kind](bundle, fill(check, numbers))
        result = PASS if ok else FAIL
    except Unproved as exc:
        result, detail = UNPROVED, str(exc)
    return {'id': check.get('id'), 'group': check.get('group', 'main'), 'result': result, 'detail': detail,
            **({'note': check['note']} if check.get('note') else {})}


def group_verdict(results: list) -> str:
    states = {r['result'] for r in results}
    if FAIL in states:
        return 'fail'
    if states == {PASS}:
        return 'pass'
    return 'partial'


ORDER = {'pass': 0, 'partial': 1, 'fail': 2}


def evaluate(bundle: Path, key: dict) -> dict:
    for field in ('case_id', 'checks'):
        if field not in key:
            raise KeyProblem(f'key has no {field}')
    attempt = {}
    if (bundle / 'attempt.json').is_file():
        try:
            attempt = json.loads((bundle / 'attempt.json').read_bytes())
        except ValueError:
            raise KeyProblem('attempt.json is not JSON') from None
    out = {'case_id': key['case_id'], 'attempt': {k: attempt.get(k) for k in
                                                  ('label', 'exposure', 'source_revision', 'evaluator_revision')}}
    if attempt.get('case_id') not in (None, key['case_id']):
        raise KeyProblem(f'attempt is for {attempt.get("case_id")}, key is for {key["case_id"]}')
    if attempt.get('declared') in ('unsupported', 'not run'):
        out.update(verdict=attempt['declared'], reason=attempt.get('reason'))
        return out
    if key.get('declared') == 'unsupported':
        out.update(verdict='unsupported', reason=key.get('reason'))
        return out
    pins = []
    for relative, digest in (key.get('fixtures') or {}).items():
        path = inside(bundle, 'fixture/' + relative)
        state = (PASS if sha256(path.read_bytes()) == digest else FAIL) if path.is_file() else UNPROVED
        pins.append({'id': f'fixture {relative}', 'group': 'inputs', 'result': state,
                     'detail': 'pinned input bytes' if state == PASS else f'pinned input {state}'})
    numbers = bind(bundle / 'desk', key.get('bind') or {})
    results = pins + [run_check(bundle, check, numbers) for check in key['checks']]
    groups = {}
    for result in results:
        groups.setdefault(result['group'], []).append(result)
    verdicts = {name: group_verdict(rows) for name, rows in groups.items()}
    scored = key.get('scored_groups') or list(verdicts)
    counted = [verdicts[name] for name in scored if name in verdicts] + ([verdicts['inputs']] if 'inputs' in verdicts else [])
    verdict = max(counted, key=ORDER.get) if counted else 'partial'
    reasons = []
    informational = sorted(set(verdicts) - set(scored) - {'inputs'})
    if informational:
        reasons.append(f'reported, not scored: {", ".join(informational)}')
    required = key.get('require_label')
    if required and attempt.get('label') not in required:
        reasons.append(f'evidence class {attempt.get("label")!r} cannot establish this case (needs {required})')
        if verdict == 'pass':
            verdict = 'partial'
    if key.get('known_gap'):
        reasons.append(key.get('known_gap_note', 'labelled known gap: never scored pass'))
        if verdict == 'pass':
            verdict = 'known-gap'
    out.update(verdict=verdict, groups=verdicts, bound=numbers, checks=results)
    if reasons:
        out['reasons'] = reasons
    return out


# --- self-test ----------------------------------------------------------------------------------------------

def self_test() -> int:
    """Run every fixtures/selftest/<name>/ double against its own (public, synthetic) key."""
    root = HERE / 'fixtures' / 'selftest'
    cases = sorted(p for p in root.iterdir() if (p / 'expect.json').is_file()) if root.is_dir() else []
    if not cases:
        print(json.dumps({'self_test': 'no doubles found', 'root': 'fixtures/selftest'}))
        return 2
    failures, lines = 0, []
    for case in cases:
        key = json.loads((case / 'key.json').read_bytes())
        for bundle_name, want in json.loads((case / 'expect.json').read_bytes()).items():
            result = evaluate(case / bundle_name, key)
            got = {'verdict': result['verdict'], **({'groups': result['groups']} if 'groups' in result else {})}
            ok = all(got.get(k) == v for k, v in want.items())
            failures += not ok
            lines.append({'double': f'{case.name}/{bundle_name}', 'expected': want, 'got': got,
                          'ok': ok, **({} if ok else {'checks': result.get('checks')})})
    print(json.dumps({'self_test': 'PASS' if not failures else 'FAIL', 'doubles': len(lines),
                      'failures': failures, 'results': lines}, indent=2))
    return 0 if not failures else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--bundle', type=Path)
    parser.add_argument('--key', type=Path, help='private answer key (kept outside any test account)')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.bundle or not args.key:
        parser.error('--bundle and --key are required (or --self-test)')
    try:
        key = json.loads(args.key.read_bytes())
        if not args.bundle.is_dir():
            raise KeyProblem('bundle is not a directory')
        result = evaluate(args.bundle, key)
    except (OSError, ValueError) as exc:
        print(json.dumps({'error': str(exc)}))
        return 2
    result['key_sha256'] = sha256(args.key.read_bytes())
    print(json.dumps(result, indent=2))
    return 0 if result['verdict'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
