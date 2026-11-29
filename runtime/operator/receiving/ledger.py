"""Shipment ledger: match related orders by purchase order + shipment ID; spot duplicates and revisions.

Model-free. The ledger is one JSON file, output/receiving-ledger.json, in the desk's output folder.

  python -B ledger.py --root DESK register --order 000003 --slip work-orders/000003/packing-slip.csv \
      --po PO-1 --shipment SH-1 --route email [--sender ADDRESS --message-id '<id@host>']
  python -B ledger.py --root DESK register --order 000004 ... --route desk-drop
  python -B ledger.py --root DESK current --po PO-1
  python -B ledger.py --root DESK show --order 000003

For email, the reply target comes only from the order's own labelled lines, `From:` and
`Message-ID:` (and `Subject:` if present). An address merely mentioned in the order's text is never
used. --sender and --message-id, when given, must match those lines exactly.

register prints one JSON result. "status" is new, revision, duplicate, stale or already-registered.
A submission is a duplicate only when its lines equal the shipment's current slip; different lines
from a later order are a revision, even when they repeat an earlier, superseded slip. "work" says
whether the receiving report must be (re)written; "reply" is "send" only for new or revised
information that arrived by email. Re-running register for the same order is a no-op.
Purchase order and shipment IDs match regardless of case and spacing.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from email.utils import parseaddr
from pathlib import Path

from desk import (LEDGER, DeskError, complete_order_text, desk_root, fingerprint, inside, norm_id, order_field,
                  parse_columns, read_table, slip_lines, write_json)

ROUTES = ('email', 'desk-drop')


def load(root: Path) -> dict:
    path = inside(root, LEDGER, write=True)
    if not path.exists():
        return {'version': 2, 'shipments': {}, 'orders': {}}
    ledger = json.loads(path.read_text(encoding='utf-8'))
    if ledger.get('version') != 2:
        raise DeskError(f'{LEDGER} is not a version 2 ledger; do not mix ledger versions')
    return ledger


def save(root: Path, ledger: dict) -> None:
    write_json(inside(root, LEDGER, write=True), ledger)


def shipment_key(po: str, shipment: str) -> str:
    return json.dumps([norm_id(po), norm_id(shipment)])


def find(ledger: dict, order: str) -> tuple[dict, dict]:
    key = ledger['orders'].get(order)
    if key is None:
        raise DeskError(f'order {order} is not in the ledger; register it first')
    record = ledger['shipments'][key]
    (entry,) = [e for e in record['submissions'] if e['order'] == order]
    return record, entry


def _single_line(label: str, value: str) -> str:
    if value is None or not value.strip() or re.search(r'[\r\n\x00]', value):
        raise DeskError(f'{label} must be one non-empty line')
    return value.strip()


def reply_target(text: str, order: str) -> dict:
    """The original sender, Message-ID and subject, from the order's labelled lines only."""
    raw_from, raw_id = order_field(text, 'From'), order_field(text, 'Message-ID')
    if not raw_from or not raw_id:
        raise DeskError(f'order {order} has no labelled From: and Message-ID: lines, so the original sender '
                        'and thread are unknown; ask Intake once, then record a dependency')
    address = parseaddr(raw_from)[1]
    if not re.fullmatch(r'[^@\s<>]+@[^@\s<>]+', address or ''):
        raise DeskError(f'order {order} From: line holds no single address: {raw_from!r}')
    message_id = raw_id if raw_id.startswith('<') else f'<{raw_id}>'
    if not re.fullmatch(r'<[^<>\s@]+@[^<>\s@]+>', message_id):
        raise DeskError(f'order {order} Message-ID: line must look like <local@domain>: {raw_id!r}')
    subject = order_field(text, 'Subject')
    return {'to': address, 'message_id': message_id, 'subject': _single_line('subject', subject) if subject else None}


def _result(record: dict, entry: dict, status: str | None = None) -> dict:
    work = entry['status'] in ('new', 'revision')
    return {'status': status or entry['status'], 'order': entry['order'], 'route': entry['route'],
            'po': record['po'], 'shipment': record['shipment'], 'current': record['current'],
            'supersedes': entry.get('supersedes'), 'duplicate_of': entry.get('duplicate_of'),
            'work': work, 'reply': 'send' if work and entry['route'] == 'email' else 'none',
            'issues': entry['issues']}


def register(root: Path, *, order: str, slip, po: str, shipment: str, route: str, sender: str | None = None,
             message_id: str | None = None, columns: dict | None = None, now: str | None = None) -> dict:
    po, shipment = norm_id(_single_line('purchase order', po)), norm_id(_single_line('shipment ID', shipment))
    if route not in ROUTES:
        raise DeskError(f'route must be one of {ROUTES}')
    text = complete_order_text(root, order)
    reply = None
    if route == 'email':
        reply = dict(reply_target(text, order), state='none')
        if sender is not None and sender.strip().lower() != reply['to'].lower():
            raise DeskError(f'order {order} From: is {reply["to"]}, not {sender}; only the original sender is answered')
        if message_id is not None and f'<{message_id.strip().strip("<>")}>' != reply['message_id']:
            raise DeskError(f'order {order} Message-ID: is {reply["message_id"]}, not {message_id}')
    elif sender or message_id:
        raise DeskError('a desk drop has no sender to reply to; its result goes to the output folder')
    slip_path = inside(root, slip)
    lines, issues = slip_lines(read_table(slip_path, 'slip', (columns or {}).get('slip')), po, shipment)
    if not lines:
        raise DeskError(f'{slip_path.name} has no lines for {po} / {shipment}')
    digest = fingerprint(po, shipment, lines)
    ledger = load(root)
    if order in ledger['orders']:
        record, entry = find(ledger, order)
        if entry['fingerprint'] != digest or (record['po'], record['shipment']) != (po, shipment):
            raise DeskError(f'order {order} is already registered with different content; check the order')
        return _result(record, entry, 'already-registered')
    record = ledger['shipments'].setdefault(shipment_key(po, shipment), {'po': po, 'shipment': shipment,
                                                                         'current': None, 'submissions': []})
    entry = {'order': order, 'route': route, 'slip': slip_path.relative_to(root).as_posix(),
             'fingerprint': digest, 'lines': lines, 'issues': issues, 'reply': reply,
             'registered_at': now or datetime.now(timezone.utc).isoformat()}
    current = next((e for e in record['submissions'] if e['order'] == record['current']), None)
    if current is None:
        entry['status'] = 'new'
        record['current'] = order
    elif current['fingerprint'] == digest:
        entry['status'] = 'duplicate'
        entry['duplicate_of'] = current['order']
    elif int(order) < int(current['order']):
        entry['status'] = 'stale'
    else:
        entry['status'] = 'revision'
        entry['supersedes'] = current['order']
        record['current'] = order
    record['submissions'].append(entry)
    ledger['orders'][order] = shipment_key(po, shipment)
    save(root, ledger)
    return _result(record, entry)


def current(root: Path, po: str) -> list[dict]:
    ledger = load(root)
    out = []
    for record in ledger['shipments'].values():
        if record['po'] != norm_id(po):
            continue
        (entry,) = [e for e in record['submissions'] if e['order'] == record['current']]
        out.append({'po': record['po'], 'shipment': record['shipment'], 'order': entry['order'],
                    'slip': entry['slip'], 'fingerprint': entry['fingerprint'],
                    'registered_at': entry['registered_at'],
                    'superseded': [e['order'] for e in record['submissions']
                                   if e['status'] in ('new', 'revision') and e['order'] != entry['order']]})
    return sorted(out, key=lambda item: item['shipment'])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True, help='desk root')
    commands = parser.add_subparsers(dest='command', required=True)
    reg = commands.add_parser('register')
    reg.add_argument('--order', required=True)
    reg.add_argument('--slip', required=True, help='packing slip copied into the order folder (CSV or Markdown table)')
    reg.add_argument('--po', required=True)
    reg.add_argument('--shipment', required=True)
    reg.add_argument('--route', required=True, choices=ROUTES)
    reg.add_argument('--sender', help="optional cross-check against the order's From: line")
    reg.add_argument('--message-id', help="optional cross-check against the order's Message-ID: line")
    reg.add_argument('--columns', action='append', help='KIND:ROLE=HEADER when a header is not recognised')
    cur = commands.add_parser('current')
    cur.add_argument('--po', required=True)
    show = commands.add_parser('show')
    show.add_argument('--order', required=True)
    args = parser.parse_args(argv)
    try:
        root = desk_root(args.root)
        if args.command == 'register':
            result = register(root, order=args.order, slip=args.slip, po=args.po, shipment=args.shipment,
                              route=args.route, sender=args.sender, message_id=args.message_id,
                              columns=parse_columns(args.columns))
        elif args.command == 'current':
            result = current(root, args.po)
        else:
            record, entry = find(load(root), args.order)
            result = dict(entry, po=record['po'], shipment=record['shipment'], current=record['current'])
    except (DeskError, OSError, json.JSONDecodeError) as error:
        print(json.dumps({'error': str(error)}))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
