"""Shipment ledger: match related orders by purchase order + shipment ID; spot duplicates and revisions.

Model-free. The ledger is one JSON file, output/receiving-ledger.json, in the desk's output folder.

  python -B ledger.py --root DESK register --order 000003 --slip work-orders/000003/packing-slip.csv \
      --po PO-1 --shipment SH-1 --route email --sender supplier@example.test.invalid \
      --message-id '<id@example.test.invalid>' --subject 'Shipment SH-1'
  python -B ledger.py --root DESK register --order 000004 ... --route desk-drop
  python -B ledger.py --root DESK current --po PO-1
  python -B ledger.py --root DESK show --order 000003

register prints one JSON result. "status" is new, revision, duplicate, stale or already-registered;
"work" says whether the receiving report must be (re)written; "reply" is "send" only for new or
revised information that arrived by email. Re-running register for the same order is a no-op.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from desk import (LEDGER, DeskError, complete_order_text, desk_root, fingerprint, inside, parse_columns,
                  read_table, slip_lines, write_json)

ROUTES = ('email', 'desk-drop')


def load(root: Path) -> dict:
    path = inside(root, LEDGER, write=True)
    if not path.exists():
        return {'version': 1, 'shipments': {}, 'orders': {}}
    return json.loads(path.read_text(encoding='utf-8'))


def save(root: Path, ledger: dict) -> None:
    write_json(inside(root, LEDGER, write=True), ledger)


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


def _result(record: dict, entry: dict, status: str | None = None) -> dict:
    work = entry['status'] in ('new', 'revision')
    return {'status': status or entry['status'], 'order': entry['order'], 'route': entry['route'],
            'po': record['po'], 'shipment': record['shipment'], 'current': record['current'],
            'supersedes': entry.get('supersedes'), 'duplicate_of': entry.get('duplicate_of'),
            'work': work, 'reply': 'send' if work and entry['route'] == 'email' else 'none',
            'issues': entry['issues']}


def register(root: Path, *, order: str, slip, po: str, shipment: str, route: str, sender: str | None = None,
             message_id: str | None = None, subject: str | None = None, columns: dict | None = None,
             now: str | None = None) -> dict:
    po, shipment = _single_line('purchase order', po), _single_line('shipment ID', shipment)
    if route not in ROUTES:
        raise DeskError(f'route must be one of {ROUTES}')
    text = complete_order_text(root, order)
    reply = None
    if route == 'email':
        sender = _single_line('sender', sender)
        message_id = _single_line('message ID', message_id)
        if not re.fullmatch(r'<[^<>\s]+@[^<>\s]+>', message_id):
            raise DeskError(f'message ID must look like <local@domain>: {message_id}')
        if sender.lower() not in text.lower():
            raise DeskError(f'sender {sender} does not appear in order {order}; use the From address the order gives')
        if message_id.strip('<>') not in text:
            raise DeskError(f'message ID {message_id} does not appear in order {order}')
        reply = {'to': sender, 'message_id': message_id,
                 'subject': _single_line('subject', subject) if subject else None, 'state': 'none'}
    elif sender or message_id or subject:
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
    key = f'{po}|{shipment}'
    record = ledger['shipments'].setdefault(key, {'po': po, 'shipment': shipment, 'current': None,
                                                   'submissions': []})
    entry = {'order': order, 'route': route, 'slip': slip_path.relative_to(root).as_posix(),
             'fingerprint': digest, 'lines': lines, 'issues': issues, 'reply': reply,
             'registered_at': now or datetime.now(timezone.utc).isoformat(timespec='seconds')}
    same = [e for e in record['submissions'] if e['fingerprint'] == digest]
    if record['current'] is None:
        entry['status'] = 'new'
        record['current'] = order
    elif same:
        entry['status'] = 'duplicate'
        entry['duplicate_of'] = same[0]['order']
    elif int(order) < int(record['current']):
        entry['status'] = 'stale'
    else:
        entry['status'] = 'revision'
        entry['supersedes'] = record['current']
        record['current'] = order
    record['submissions'].append(entry)
    ledger['orders'][order] = key
    save(root, ledger)
    return _result(record, entry)


def current(root: Path, po: str) -> list[dict]:
    ledger = load(root)
    out = []
    for record in ledger['shipments'].values():
        if record['po'] != po:
            continue
        (entry,) = [e for e in record['submissions'] if e['order'] == record['current']]
        out.append({'po': po, 'shipment': record['shipment'], 'order': entry['order'], 'slip': entry['slip'],
                    'fingerprint': entry['fingerprint'],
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
    reg.add_argument('--sender')
    reg.add_argument('--message-id')
    reg.add_argument('--subject')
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
                              subject=args.subject, columns=parse_columns(args.columns))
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
