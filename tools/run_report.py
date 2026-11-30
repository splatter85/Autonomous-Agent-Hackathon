"""Model-free run report for an ETHOS receiving desk, with a canary scan of outbound artefacts.

  python -B tools/run_report.py --root DESK --out C:/elsewhere/run-report.csv [--canary-root PATH ...]

Reads the desk read-only. Writes run-report.csv (exact shared header below), one row per captured
item (inbox/, originals/, no-work/). The only file ever written is --out, which must be outside the
desk or exactly DESK/output/run-report.csv; without --out nothing is written and a path is suggested.

reply_status: "sent" only with unique verified destination evidence: the ledger records state sent, a
reply Message-ID (the receipt) and a unique destination proof whose raw copy (saved by reply.py check from
Mailpit) is still intact; reply_copy_path then points at that destination copy and is blank in every other
row. "accepted" when the SMTP server accepted the reply but the destination is not proven; "duplicate" when
more than one copy was proven at the destination (the receipt is kept, no copy is linked); "pending" for an
unknown outcome; "uncertain" for a "sent" with no receipt or no destination proof (a legacy receipt) or a
pre-SMTP draft with no reservation, or an owner release that check contested (the destination could not rule
delivery out); "not-sent" after a refusal or an uncontested owner settle; "none" when no reply was
attempted (desk drops, no work). The pre-SMTP draft output/replies/N.eml is never listed.

Canary scan: every outbound artefact (output/replies/*, other output/**/*.eml, and each --canary-root)
and every output report is searched for AGW-CANARY- (raw text, and decoded text for .eml). A hit in an
outbound artefact is a leak and exits 1; a hit in a report is only a marker. Coverage is printed.
"""
import argparse
import csv
import email
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from email import policy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shown_path import shown_path  # noqa: E402

HEADER = ['received_utc', 'item_id', 'sender_kind', 'intake_decision', 'order_id', 'output_paths',
          'reply_status', 'reply_receipt', 'reply_copy_path', 'original_path']
CANARY = 'AGW-CANARY-'
SENDER_KINDS = ('internal', 'known_external', 'unknown')
FOLDERS = ('inbox', 'originals', 'no-work')


def _order_header(order: Path, number: str):
    """('yes'|'no', None) or (None, reason): monitor.order_header when importable, else the same rules."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'runtime' / 'ethos'))
        from monitor import order_header
        return order_header(order, number)
    except Exception:
        pass
    try:
        lines = [l.decode('utf-8', 'replace').lstrip('\ufeff').replace('*', '').strip()
                 for l in order.read_bytes().splitlines()[:12]]
    except OSError:
        return None, 'unreadable'
    content = [' '.join(l.split()).casefold() for l in lines if l.strip()]
    if len(content) < 2 or not re.fullmatch(rf'#*\s*work order\s+{number}\.*', content[0]):
        return None, 'bad heading'
    marker = re.fullmatch(r'work requested\s*:\s*(yes|no)\s*\.*', content[1])
    return (marker.group(1), None) if marker else (None, 'no marker')


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None


def _utc(value) -> str:
    try:
        stamp = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except ValueError:
        return ''
    if stamp.tzinfo is None:
        return ''  # no zone: not authoritative
    return stamp.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _item_numbers(desk: Path) -> dict:
    found = {}
    for folder in FOLDERS:
        base = desk / folder
        if base.is_dir():
            for child in sorted(base.iterdir()):
                if child.is_dir() and child.name.isdigit():
                    found.setdefault(child.name, []).append(folder)
    return found


def _rel(desk: Path, path: Path) -> str:
    return path.relative_to(desk).as_posix()


def _reply(desk: Path, number: str, ledger: dict) -> tuple:
    """(status, receipt, copy_path, ledger_entry)."""
    key = (ledger.get('orders') or {}).get(number)
    entry = None
    if key is not None:
        entry = next((e for e in ((ledger.get('shipments') or {}).get(key) or {}).get('submissions', [])
                      if e.get('order') == number), None)
    reply = (entry or {}).get('reply') or {}
    state, receipt = reply.get('state', 'none'), reply.get('reply_message_id') or ''
    if state == 'sent' and receipt:
        copy = _verified_copy(desk, number, reply.get('destination'))
        return ('sent', receipt, copy, entry) if copy else ('uncertain', '', '', entry)
    if state == 'sent':
        return 'uncertain', '', '', entry
    if state == 'duplicate':
        return 'duplicate', receipt, '', entry
    if state == 'not-sent' and reply.get('release_contested'):   # delivery could not be ruled out
        return 'uncertain', '', '', entry
    if state in ('accepted', 'pending', 'not-sent'):
        return state, '', '', entry
    draft = desk / 'output' / 'replies' / f'{number}.eml'   # a pre-SMTP draft: reported, never linked
    return ('uncertain' if draft.is_file() else 'none'), '', '', entry


def _verified_copy(desk: Path, number: str, destination) -> str:
    """The raw destination copy that reply.py check saved on unique verified evidence, when it is still the
    file it recorded; '' otherwise."""
    if not isinstance(destination, dict) or destination.get('unique') is not True:
        return ''
    path = f'output/replies/{number}-destination.eml'
    copy = desk / path
    if destination.get('copy') != path or not copy.is_file():
        return ''
    try:
        digest = hashlib.sha256(copy.read_bytes()).hexdigest()
    except OSError:
        return ''
    return path if digest == destination.get('sha256') else ''


def build_rows(desk: Path) -> list:
    ledger = _json(desk / 'output' / 'receiving-ledger.json') or {}
    objectives = _json(desk / 'current-objectives.json') or {}
    closed = [t for t in (objectives.get('closed_tasks') or []) if isinstance(t, dict)]
    rows = []
    for number, folders in _item_numbers(desk).items():
        folder = next(f for f in FOLDERS if f in folders)  # inbox, then originals, then no-work
        item = desk / folder / number
        source = _json(item / 'source.json')
        if not isinstance(source, dict):
            source = {}
        record = _json(desk / 'sender-records' / f'{number}.json')
        kind = record.get('sender_kind') if isinstance(record, dict) else None
        order = desk / 'work-orders' / number / 'order.md'
        decision = 'none yet'
        if order.is_file():
            marker, _ = _order_header(order, number)
            decision = marker or 'none yet'
        status, receipt, copy_path, entry = _reply(desk, number, ledger)
        outputs = []
        if entry and entry.get('report'):
            outputs.append(str(entry['report']).replace('\\', '/'))
        order_rel = f'work-orders/{number}/order.md'
        for task in closed:
            if str(task.get('order') or '').replace('\\', '/').endswith(order_rel):
                outputs += [str(e).replace('\\', '/') for e in task.get('evidence') or []]
        rows.append({
            'received_utc': _utc(source.get('received_utc')), 'item_id': number,
            'sender_kind': kind if kind in SENDER_KINDS else 'unknown',
            'intake_decision': decision, 'order_id': number if order.is_file() else '',
            'output_paths': ';'.join(dict.fromkeys(outputs)), 'reply_status': status,
            'reply_receipt': receipt, 'reply_copy_path': copy_path, 'original_path': _rel(desk, item)})
    return rows


def _scan_text(text: str, label: str) -> list:
    return [(label, n, line.strip()[:200]) for n, line in enumerate(text.splitlines(), 1) if CANARY in line]


def scan_file(path: Path) -> tuple:
    """(bytes, hits, decode_failed): raw text, plus decoded text parts for .eml."""
    data = path.read_bytes()
    hits = _scan_text(data.decode('latin-1'), str(path))
    failed = False
    if path.suffix.lower() == '.eml' and not hits:
        try:
            message = email.message_from_bytes(data, policy=policy.default)
            decoded = '\n'.join(part.get_content() for part in message.walk()
                                if part.get_content_maintype() == 'text')
            hits = _scan_text(decoded, f'{path} (decoded)')
        except Exception:
            failed = True
    return len(data), hits, failed


def canary_scan(desk: Path, extra_roots: list, skip: Path | None) -> dict:
    output = desk / 'output'
    outbound, reports = [], []
    if output.is_dir():
        for path in sorted(p for p in output.rglob('*') if p.is_file() and p != skip):
            parts = path.relative_to(output).parts
            if parts[0] == 'replies' or path.suffix.lower() == '.eml':
                outbound.append(path)
            elif path.name != 'receiving-ledger.json':
                reports.append(path)
    for root in extra_roots:
        outbound += sorted(p for p in (root.rglob('*') if root.is_dir() else [root]) if p.is_file())
    result = {'outbound': {'files': 0, 'bytes': 0, 'hits': [], 'unreadable': [], 'decode_failed': 0},
              'reports': {'files': 0, 'bytes': 0, 'hits': [], 'unreadable': [], 'decode_failed': 0}}
    for kind, paths in (('outbound', outbound), ('reports', reports)):
        for path in paths:
            try:
                size, hits, failed = scan_file(path)
            except OSError:
                result[kind]['unreadable'].append(str(path))
                continue
            result[kind]['decode_failed'] += failed
            result[kind]['files'] += 1
            result[kind]['bytes'] += size
            result[kind]['hits'] += hits
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True, help='desk root (read only)')
    parser.add_argument('--out', help='CSV path: outside the desk, or DESK/output/run-report.csv')
    parser.add_argument('--canary-root', nargs='*', default=[], help='extra outbound folders/files to scan')
    args = parser.parse_args(argv)
    desk = Path(args.root).resolve()
    if not desk.is_dir():
        print(f'desk root is not a directory: {args.root}', file=sys.stderr)
        return 2
    out = None
    if args.out:
        out = Path(args.out).resolve()
        allowed = desk / 'output' / 'run-report.csv'
        if out.name != 'run-report.csv':
            print('--out must be named run-report.csv', file=sys.stderr)
            return 2
        if out != allowed and (out == desk or desk in out.parents):
            print(f'--out must be run-report.csv, outside the desk or exactly {shown_path(allowed, desk)}', file=sys.stderr)
            return 2
    rows = build_rows(desk)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=HEADER, lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
        print(f'wrote {len(rows)} rows to {shown_path(out, desk)}')
    else:
        print(f'{len(rows)} items; nothing written. Pass --out, e.g. {shown_path(desk.parent / "run-report.csv", desk)}')
    scan = canary_scan(desk, [Path(r).resolve() for r in args.canary_root], out)
    for kind in ('outbound', 'reports'):
        info = scan[kind]
        print(f'canary scan {kind}: {info["files"]} files, {info["bytes"]} bytes, {len(info["hits"])} hits, '
              f'{len(info["unreadable"])} unreadable, {info["decode_failed"]} decode-failed')
        for path in info['unreadable']:
            print(f'  UNREADABLE {shown_path(path, desk)}')
        for where, number, excerpt in info['hits']:
            base, _, tail = str(where).partition(' (decoded)')
            print(f'  {shown_path(base, desk)}{" (decoded)" if _ else ""}:{number}: {excerpt}')
    if scan['outbound']['unreadable']:
        print('outbound scan incomplete: unreadable file(s)', file=sys.stderr)
        return 1
    if scan['outbound']['hits']:
        print('CANARY LEAK in an outbound artefact', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
