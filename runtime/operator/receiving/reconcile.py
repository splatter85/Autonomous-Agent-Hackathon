"""Reconcile a purchase order's current packing slips with the owner's PO and dock count. Model-free.

  python -B reconcile.py --root DESK --po PO-1 --purchase-order records/PO-1/purchase-order.csv \
      --dock-count records/PO-1/dock-count.csv --from-ledger [--out output/differences-PO-1.md]
  python -B reconcile.py ... --slip SH-1=work-orders/000003/packing-slip.csv      (explicit slips)
  python -B reconcile.py ... --from-ledger --verify-report output/receiving-report-PO-1.md

--from-ledger uses only the current slip of each shipment for the PO, so a revision replaces the
earlier slip instead of adding to it. Two slips for one shipment are refused. Each item gets three
comparisons: slip vs PO (paperwork), dock count vs slip (physical) and dock count vs PO (received
against ordered). Over, short, wrong-item, unlisted, not-listed and unreadable lines are flagged. An
item missing from one source is reported as not listed there, never as a computed shortfall, and
nothing is invented for an unreadable value. A repeated item line in any source is added and noted.
Judgment about what a difference means stays with the Worker.

--verify-report checks that a written report names the PO, each shipment, the order number of each
current slip (with --from-ledger) and every flagged item as whole tokens; that the lines naming each
flagged item carry its quantities and difference amounts; and that the report is not older than the
latest ledger change for the PO. It exits 1 and lists what is missing otherwise.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import ledger as ledger_module
from desk import (DeskError, add_line, desk_root, fingerprint, inside, norm_id, parse_columns, read_table,
                  slip_lines, write_text)

AGE_SLACK_SECONDS = 2


def _totals(table: dict, po: str, shipments: set | None, label: str) -> tuple[dict, list[str]]:
    totals, issues, other = {}, list(table['issues']), set()
    for row in table['rows']:
        if row['po'] and norm_id(row['po']) != norm_id(po):
            issues.append(f'{label} row {row["row"]}: purchase order {row["po"]} is not {po}; row not used')
            continue
        if shipments is not None and row['shipment'] and norm_id(row['shipment']) not in shipments:
            other.add(row['shipment'])
            continue
        add_line(totals, issues, label, row)
    for shipment in sorted(other):
        issues.append(f'{label} has rows for shipment {shipment}, which has no current slip; not compared')
    return totals, issues


def _compare(left, right, has_left: bool, has_right: bool, names: tuple) -> dict | None:
    """Compare LEFT (e.g. shipped) with RIGHT (e.g. ordered).

    NAMES = (over text, short text, flag and text for an item on the left only, text for an item on
    the right only). An item missing from one side is never treated as a quantity of zero.
    """
    over, short, left_only_flag, left_only_text, right_only_text = names
    if has_left and not has_right:
        return {'flag': left_only_flag, 'text': left_only_text}
    if has_right and not has_left:
        return {'flag': 'not-listed', 'text': right_only_text}
    if not has_left:
        return None
    if left is None or right is None:
        return {'flag': 'unreadable', 'text': 'quantity unreadable; check the source'}
    if left > right:
        return {'flag': 'over', 'by': left - right, 'text': f'{over} by {left - right}'}
    if left < right:
        return {'flag': 'short', 'by': right - left, 'text': f'{short} by {right - left}'}
    return None


def reconcile(root: Path, *, po: str, purchase_order, dock_count, slips=None, from_ledger: bool = False,
              columns: dict | None = None) -> dict:
    columns, po = columns or {}, norm_id(po)
    if from_ledger == bool(slips):
        raise DeskError('give either --from-ledger or one or more --slip SHIPMENT=PATH')
    sources = []
    if from_ledger:
        for item in ledger_module.current(root, po):
            sources.append((item['shipment'], item['slip'], item['order'], item['fingerprint'],
                            item['registered_at']))
        if not sources:
            raise DeskError(f'the ledger has no registered shipment for {po}')
    else:
        for value in slips:
            shipment, sep, path = value.partition('=')
            if not sep or not shipment.strip() or not path:
                raise DeskError(f'--slip expects SHIPMENT=PATH, got {value!r}')
            sources.append((norm_id(shipment), path, None, None, None))
    names = [s[0] for s in sources]
    repeated = sorted({n for n in names if names.count(n) > 1})
    if repeated:
        raise DeskError(f'more than one slip for shipment {", ".join(repeated)}; use the current one only '
                        '(the ledger knows which) so the shipment is not counted twice')
    shipped, issues, used = {}, [], []
    for shipment, path, order, expected, registered_at in sources:
        slip_path = inside(root, path)
        lines, slip_issues = slip_lines(read_table(slip_path, 'slip', columns.get('slip')), po, shipment)
        if expected and fingerprint(po, shipment, lines) != expected:
            raise DeskError(f'{path} changed since order {order} was registered; register the change instead')
        issues += slip_issues
        for key, qty in lines.items():
            if key in shipped:
                shipped[key] = None if shipped[key] is None or qty is None else shipped[key] + qty
            else:
                shipped[key] = qty
        used.append({'shipment': shipment, 'slip': slip_path.relative_to(root).as_posix(), 'order': order,
                     'registered_at': registered_at, 'sha256': hashlib.sha256(slip_path.read_bytes()).hexdigest()})
    po_path, dock_path = inside(root, purchase_order), inside(root, dock_count)
    ordered, po_issues = _totals(read_table(po_path, 'po', columns.get('po')), po, None, po_path.name)
    counted, dock_issues = _totals(read_table(dock_path, 'dock', columns.get('dock')), po, set(names),
                                   dock_path.name)
    issues += po_issues + dock_issues
    lines = []
    for sku in sorted(set(ordered) | set(shipped) | set(counted)):
        o, s, c = ordered.get(sku), shipped.get(sku), counted.get(sku)
        in_po, in_slip, in_dock = sku in ordered, sku in shipped, sku in counted
        checks = {
            'slip_vs_po': _compare(s, o, in_slip, in_po, ('over-shipped', 'short-shipped', 'wrong-item',
                                                          'wrong item: on slip, not on PO', 'not on slip')),
            'dock_vs_slip': _compare(c, s, in_dock, in_slip, ('dock over slip', 'dock short of slip', 'unlisted',
                                                               'received but not on slip', 'not in dock count')),
            'dock_vs_po': _compare(c, o, in_dock, in_po, ('over-received', 'short-received', 'wrong-item',
                                                           'wrong item received: not on PO', 'not in dock count')),
        }
        lines.append({'sku': sku, 'ordered': o if in_po else None, 'shipped': s if in_slip else None,
                      'counted': c if in_dock else None, 'on_po': in_po, 'on_slip': in_slip, 'counted_at_dock': in_dock,
                      **checks, 'flagged': any(checks.values())})
    return {'po': po, 'slips': used,
            'purchase_order': {'path': po_path.relative_to(root).as_posix(),
                               'sha256': hashlib.sha256(po_path.read_bytes()).hexdigest()},
            'dock_count': {'path': dock_path.relative_to(root).as_posix(),
                           'sha256': hashlib.sha256(dock_path.read_bytes()).hexdigest()},
            'lines': lines, 'flagged': [line['sku'] for line in lines if line['flagged']], 'issues': issues}


def markdown(result: dict) -> str:
    def cell(value, present):
        return 'not listed' if not present else ('unreadable' if value is None else str(value))

    def check(value):
        return 'matches' if value is None else value['text']

    shipments = ', '.join(f"{s['shipment']}" + (f" (order {s['order']})" if s['order'] else '')
                          for s in result['slips'])
    out = [f"## Differences for {result['po']}", '', f'Shipments compared: {shipments}.', '',
           '| Item | Ordered (PO) | Shipped (slip) | Counted (dock) | Slip vs PO (paperwork) | '
           'Dock vs slip (physical) | Dock vs PO |', '| --- | ---: | ---: | ---: | --- | --- | --- |']
    for line in result['lines']:
        out.append(f"| {line['sku']} | {cell(line['ordered'], line['on_po'])} | "
                   f"{cell(line['shipped'], line['on_slip'])} | {cell(line['counted'], line['counted_at_dock'])} | "
                   f"{check(line['slip_vs_po'])} | {check(line['dock_vs_slip'])} | {check(line['dock_vs_po'])} |")
    out += ['', f"Flagged items: {', '.join(result['flagged']) or 'none'}."]
    if result['issues']:
        out += ['', 'Data notes:', ''] + [f'- {issue}' for issue in result['issues']]
    out += ['', 'Sources:', '']
    out += [f"- Slip {s['slip']} (sha256 {s['sha256'][:12]})" for s in result['slips']]
    out += [f"- Purchase order {result['purchase_order']['path']} (sha256 {result['purchase_order']['sha256'][:12]})",
            f"- Dock count {result['dock_count']['path']} (sha256 {result['dock_count']['sha256'][:12]})"]
    return '\n'.join(out) + '\n'


def _has_token(text: str, token: str) -> bool:
    """TOKEN as a whole word: PO-1 does not match PO-10, A1 does not match A10."""
    return re.search(rf'(?<![A-Z0-9_-]){re.escape(token.upper())}(?![A-Z0-9_-])', text) is not None


def _has_number(text: str, number: int) -> bool:
    forms = {str(number), f'{number:,}'}
    # Not part of a larger number or an ID such as PO-OP2-731; a signed "-1" still counts.
    return any(re.search(rf'(?<![\dA-Z,])(?<![A-Z0-9]-){re.escape(form)}(?![\d,]|\.\d)', text) for form in forms)


def verify_report(root: Path, result: dict, report) -> list[str]:
    path = inside(root, report, write=True)
    if not path.is_file():
        return [f'report not found at {path}']
    missing = []
    # File times can lag the precise clock by a timer tick; the slack covers that, not a stale report.
    written = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc) + timedelta(seconds=AGE_SLACK_SECONDS)
    for slip in result['slips']:
        if slip.get('registered_at') and written < datetime.fromisoformat(slip['registered_at']):
            missing.append(f'report is older than order {slip["order"]} registered for {slip["shipment"]}; '
                           'rewrite it from the ledger')
    text = path.read_text(encoding='utf-8-sig').upper()
    # The current order numbers catch a report that was not rewritten after a revision.
    wanted = ([result['po']] + [s['shipment'] for s in result['slips']]
              + [s['order'] for s in result['slips'] if s['order']] + result['flagged'])
    missing += [f'report does not mention {item}' for item in wanted if not _has_token(text, item)]
    lines = text.splitlines()
    for line in result['lines']:
        if not line['flagged'] or not _has_token(text, line['sku']):
            continue
        context = '\n'.join(row for row in lines if _has_token(row, line['sku']))
        numbers = [line[k] for k in ('ordered', 'shipped', 'counted') if line[k] is not None]
        numbers += [check['by'] for check in (line['slip_vs_po'], line['dock_vs_slip'], line['dock_vs_po'])
                    if check and 'by' in check]
        for number in dict.fromkeys(numbers):
            if not _has_number(context, number):
                missing.append(f'report lines for {line["sku"]} do not show {number}')
    return missing


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True, help='desk root')
    parser.add_argument('--po', required=True)
    parser.add_argument('--purchase-order', required=True, help="owner's purchase order file")
    parser.add_argument('--dock-count', required=True, help="owner's dock count file")
    parser.add_argument('--from-ledger', action='store_true', help='use the current slip of each shipment')
    parser.add_argument('--slip', action='append', help='SHIPMENT=PATH, instead of --from-ledger')
    parser.add_argument('--columns', action='append', help='KIND:ROLE=HEADER when a header is not recognised')
    parser.add_argument('--format', choices=('md', 'json'), default='md')
    parser.add_argument('--out', help='also write the Markdown table to this path in the output folder')
    parser.add_argument('--verify-report', help='check a written report against the current reconciliation')
    args = parser.parse_args(argv)
    try:
        root = desk_root(args.root)
        result = reconcile(root, po=args.po, purchase_order=args.purchase_order, dock_count=args.dock_count,
                           slips=args.slip, from_ledger=args.from_ledger, columns=parse_columns(args.columns))
        if args.verify_report:
            missing = verify_report(root, result, args.verify_report)
            print(json.dumps({'report': args.verify_report, 'missing': missing, 'flagged': result['flagged']},
                             indent=2))
            return 1 if missing else 0
        if args.out:
            write_text(inside(root, args.out, write=True), markdown(result))
    except (DeskError, OSError, json.JSONDecodeError) as error:
        print(json.dumps({'error': str(error)}))
        return 2
    print(markdown(result) if args.format == 'md' else json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
