"""Reconcile a purchase order's current packing slips with the owner's PO and dock count. Model-free.

  python -B reconcile.py --root DESK --po PO-1 --purchase-order records/PO-1/purchase-order.csv \
      --dock-count records/PO-1/dock-count.csv --from-ledger [--out output/receiving-report-PO-1.md]
  python -B reconcile.py ... --slip SH-1=work-orders/000003/packing-slip.csv      (explicit slips)
  python -B reconcile.py --root DESK --po PO-1 --from-ledger --verify-report output/receiving-report-PO-1.md

--from-ledger uses only the current slip of each shipment for the PO, so a revision replaces the
earlier slip instead of adding to it. Two slips for one shipment are refused. Each item gets three
comparisons: slip vs PO (paperwork), dock count vs slip (physical) and dock count vs PO (received
against ordered). Over, short, wrong-item, unlisted, not-listed and unreadable lines are flagged. An
item missing from one source is reported as not listed there, never as a computed shortfall, and
nothing is invented for an unreadable value. A repeated item line in any source is added and noted.
Each line also carries the units its sources write (a uom/unit column), as written and never converted.
Two sources that give different units are never compared: the check reads "units differ; not compared"
and the item is flagged for the owner. Repeated lines in different units are never added ("mixed
units"). Judgment about what a difference means stays with the Worker.

The Markdown section this prints (or writes with --out) is machine-checkable: its table has one row
per item and its Sources lines carry the full SHA-256 of every file used. Keep that section unchanged
in the report. --verify-report reads the report's Sources lines, checks each digest against the file
as it is now and against the ledger's current slips, recomputes the comparison from those sources and
compares every table row cell by cell (ordered, shipped, counted and the three checks, including
"not listed" and "unreadable"). It also checks the PO, shipments and current order numbers are named.
On success it records the report in the ledger for the current orders. It exits 1 and lists every
problem otherwise.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import ledger as ledger_module
import receiving_core
from desk import (DeskError, add_line, desk_root, fingerprint, inside, norm_id, parse_columns, read_table,
                  sha256_file, sku_key, slip_lines, unit_set, units_agree, write_text)

TABLE_HEADER = ['Item', 'Ordered (PO)', 'Shipped (slip)', 'Counted (dock)', 'Slip vs PO (paperwork)',
                'Dock vs slip (physical)', 'Dock vs PO']
SOURCE_LINE = re.compile(r'- (Slip|Purchase order|Dock count) (\S+) \(sha256 ([0-9a-f]{64})\)')


def _totals(table: dict, po: str, shipments: set | None, label: str,
            units: dict | None = None, rows: dict | None = None) -> tuple[dict, list[str]]:
    totals, issues, other = {}, list(table['issues']), set()
    for row in table['rows']:
        if row['po'] and norm_id(row['po']) != norm_id(po):
            issues.append(f'{label} row {row["row"]}: purchase order {row["po"]} is not {po}; row not used')
            continue
        if shipments is not None and row['shipment'] and norm_id(row['shipment']) not in shipments:
            other.add(row['shipment'])
            continue
        if rows is not None:
            rows[sku_key(row['sku'])] = rows.get(sku_key(row['sku']), 0) + 1
        add_line(totals, issues, label, row, units)
    for shipment in sorted(other):
        issues.append(f'{label} has rows for shipment {shipment}, which has no current slip; not compared')
    return totals, issues


UNITS_DIFFER = 'units differ; not compared'


def _compare(left, right, has_left: bool, has_right: bool, names: tuple, same_units: bool = True) -> dict | None:
    """Compare LEFT (e.g. shipped) with RIGHT (e.g. ordered).

    NAMES = (over text, short text, flag and text for an item on the left only, text for an item on
    the right only). An item missing from one side is never treated as a quantity of zero. When the
    two sides give different units (SAME_UNITS false) nothing is compared, subtracted or converted:
    the line is flagged "units" for the owner.
    """
    over, short, left_only_flag, left_only_text, right_only_text = names
    if has_left and not has_right:
        return {'flag': left_only_flag, 'text': left_only_text}
    if has_right and not has_left:
        return {'flag': 'not-listed', 'text': right_only_text}
    if not has_left:
        return None
    if not same_units:
        return {'flag': 'units', 'text': UNITS_DIFFER}
    if left is None or right is None:
        return {'flag': 'unreadable', 'text': 'quantity unreadable; check the source'}
    if left > right:
        return {'flag': 'over', 'by': left - right, 'text': f'{over} by {left - right}'}
    if left < right:
        return {'flag': 'short', 'by': right - left, 'text': f'{short} by {right - left}'}
    return None


# Hermes wording per check: (over text, short text, left-only flag, left-only text, right-only text)
CHECK_NAMES = {
    'slip_vs_po': ('over-shipped', 'short-shipped', 'wrong-item', 'wrong item: on slip, not on PO', 'not on slip'),
    'dock_vs_slip': ('dock over slip', 'dock short of slip', 'unlisted', 'received but not on slip',
                     'not in dock count'),
    'dock_vs_po': ('over-received', 'short-received', 'wrong-item', 'wrong item received: not on PO',
                   'not in dock count'),
}


def _old_checks(o, s, c, in_po, in_slip, in_dock, given) -> dict:
    """The original comparisons; kept for items the shared core does not cover (see receiving_core.in_scope)."""
    return {
        'slip_vs_po': _compare(s, o, in_slip, in_po, CHECK_NAMES['slip_vs_po'],
                               units_agree(given['slip'], given['po'])),
        'dock_vs_slip': _compare(c, s, in_dock, in_slip, CHECK_NAMES['dock_vs_slip'],
                                 units_agree(given['dock'], given['slip'])),
        'dock_vs_po': _compare(c, o, in_dock, in_po, CHECK_NAMES['dock_vs_po'],
                               units_agree(given['dock'], given['po'])),
    }


def _core_scope(o, s, c, present, given, rows, single: bool = False) -> bool:
    """First slice of the ECH-9 core. SINGLE: exactly one shipment source and no known superseded entry for
    the PO (direct --slip input has no revision history, so it cannot detect revisions). Each present source has
    one row and a readable quantity, and the stored units are either omitted everywhere, or all three rows are
    present and each unit is exactly the literal 'each' (no case or space normalisation). Anything else stays on
    _compare."""
    if not single:
        return False
    sources = [(q, source) for q, source, here in zip((o, s, c), ('po', 'slip', 'dock'), present) if here]
    if any(q is None or rows[source] != 1 for q, source in sources):
        return False
    kinds = [tuple(given[source]) for _, source in sources]
    if not any(kinds):
        return True
    return len(sources) == 3 and all(kind == ('each',) for kind in kinds)


def _core_checks(o, s, c, present) -> dict:
    """The three comparisons through receiving_core.compare_pair, mapped to Hermes flags and wording."""
    q = [value if here else None for value, here in zip((o, s, c), present)]
    pairs = {'slip_vs_po': (q[1], q[0]), 'dock_vs_slip': (q[2], q[1]), 'dock_vs_po': (q[2], q[0])}
    out = {}
    for check, (left, right) in pairs.items():
        over, short, left_flag, left_text, right_text = CHECK_NAMES[check]
        result = receiving_core.compare_pair(left, right)
        if result is None:
            out[check] = None
            continue
        flag, by = result
        if flag == 'left-only':
            out[check] = {'flag': left_flag, 'text': left_text}
        elif flag == 'right-only':
            out[check] = {'flag': 'not-listed', 'text': right_text}
        else:
            out[check] = {'flag': flag, 'by': by, 'text': f"{over if flag == 'over' else short} by {by}"}
    return out


def reconcile(root: Path, *, po: str, purchase_order, dock_count, slips=None, from_ledger: bool = False,
              columns: dict | None = None) -> dict:
    columns, po = columns or {}, norm_id(po)
    if from_ledger == bool(slips):
        raise DeskError('give either --from-ledger or one or more --slip SHIPMENT=PATH')
    sources, known_revision = [], False   # only --from-ledger has revision history
    if from_ledger:
        current = ledger_module.current(root, po)
        known_revision = any(item['superseded'] for item in current)
        for item in current:
            sources.append((item['shipment'], item['slip'], item['order'], item['fingerprint'],
                            item['fingerprint_has_units']))
        if not sources:
            raise DeskError(f'the ledger has no registered shipment for {po}')
    else:
        for value in slips:
            shipment, sep, path = value.partition('=')
            if not sep or not shipment.strip() or not path:
                raise DeskError(f'--slip expects SHIPMENT=PATH, got {value!r}')
            sources.append((norm_id(shipment), path, None, None, True))
    names = [s[0] for s in sources]
    repeated = sorted({n for n in names if names.count(n) > 1})
    if repeated:
        raise DeskError(f'more than one slip for shipment {", ".join(repeated)}; use the current one only '
                        '(the ledger knows which) so the shipment is not counted twice')
    shipped, issues, used = {}, [], []
    units = {'slip': {}, 'po': {}, 'dock': {}}  # {source: {sku: [unit as written]}}; never converted
    rows = {'slip': {}, 'po': {}, 'dock': {}}  # {source: {sku: rows the source has}}; scope for the core
    for shipment, path, order, expected, with_units in sources:
        slip_path = inside(root, path)
        slip_units = {}
        lines, slip_issues, raw = slip_lines(read_table(slip_path, 'slip', columns.get('slip')), po, shipment,
                                             slip_units)
        if expected and fingerprint(po, shipment, lines, raw, slip_units if with_units else None) != expected:
            raise DeskError(f'{path} changed since order {order} was registered; register the change instead')
        issues += slip_issues
        for key, cells in raw.items():
            rows['slip'][key] = rows['slip'].get(key, 0) + len(cells)
        for key, found in slip_units.items():
            known = units['slip'].setdefault(key, [])
            known += [unit for unit in found if unit not in known]
        for key, qty in lines.items():
            if key in shipped and len(unit_set(units['slip'].get(key))) > 1:
                issues.append(f'{key} is on more than one slip in different units; not added')
                shipped[key] = None
            elif key in shipped:
                shipped[key] = None if shipped[key] is None or qty is None else shipped[key] + qty
            else:
                shipped[key] = qty
        used.append({'shipment': shipment, 'slip': slip_path.relative_to(root).as_posix(), 'order': order,
                     'sha256': sha256_file(slip_path)})
    po_path, dock_path = inside(root, purchase_order), inside(root, dock_count)
    ordered, po_issues = _totals(read_table(po_path, 'po', columns.get('po')), po, None, po_path.name,
                                 units['po'], rows['po'])
    counted, dock_issues = _totals(read_table(dock_path, 'dock', columns.get('dock')), po, set(names),
                                   dock_path.name, units['dock'], rows['dock'])
    issues += po_issues + dock_issues
    lines = []
    for sku in sorted(set(ordered) | set(shipped) | set(counted)):
        o, s, c = ordered.get(sku), shipped.get(sku), counted.get(sku)
        in_po, in_slip, in_dock = sku in ordered, sku in shipped, sku in counted
        given = {source: found.get(sku, []) for source, found in units.items()}
        rows_here = {k: v.get(sku, 0) for k, v in rows.items()}
        if _core_scope(o, s, c, (in_po, in_slip, in_dock), given, rows_here,
                       single=len(sources) == 1 and not known_revision):
            checks = _core_checks(o, s, c, (in_po, in_slip, in_dock))
        else:
            checks = _old_checks(o, s, c, in_po, in_slip, in_dock, given)
        lines.append({'sku': sku, 'ordered': o if in_po else None, 'shipped': s if in_slip else None,
                      'counted': c if in_dock else None, 'on_po': in_po, 'on_slip': in_slip, 'counted_at_dock': in_dock,
                      'units': given, **checks, 'flagged': any(checks.values())})
    return {'po': po, 'slips': used,
            'purchase_order': {'path': po_path.relative_to(root).as_posix(), 'sha256': sha256_file(po_path)},
            'dock_count': {'path': dock_path.relative_to(root).as_posix(), 'sha256': sha256_file(dock_path)},
            'lines': lines, 'flagged': [line['sku'] for line in lines if line['flagged']], 'issues': issues}


def _row_cells(line: dict) -> list[str]:
    def cell(value, present, source):
        if not present:
            return 'not listed'
        if value is None:   # lines in different units are never added; otherwise the quantity is unreadable
            return 'mixed units' if len(unit_set(line['units'][source])) > 1 else 'unreadable'
        return str(value)

    def check(value):
        return 'matches' if value is None else value['text']

    return [line['sku'], cell(line['ordered'], line['on_po'], 'po'), cell(line['shipped'], line['on_slip'], 'slip'),
            cell(line['counted'], line['counted_at_dock'], 'dock'), check(line['slip_vs_po']),
            check(line['dock_vs_slip']), check(line['dock_vs_po'])]


def markdown(result: dict) -> str:
    shipments = ', '.join(f"{s['shipment']}" + (f" (order {s['order']})" if s['order'] else '')
                          for s in result['slips'])
    out = [f"## Differences for {result['po']}", '', f'Shipments compared: {shipments}.', '',
           '| ' + ' | '.join(TABLE_HEADER) + ' |', '| --- | ---: | ---: | ---: | --- | --- | --- |']
    out += ['| ' + ' | '.join(_row_cells(line)) + ' |' for line in result['lines']]
    out += ['', f"Flagged items: {', '.join(result['flagged']) or 'none'}."]
    if result['issues']:
        out += ['', 'Data notes:', ''] + [f'- {issue}' for issue in result['issues']]
    out += ['', 'Sources:', '']
    out += [f"- Slip {s['slip']} (sha256 {s['sha256']})" for s in result['slips']]
    out += [f"- Purchase order {result['purchase_order']['path']} (sha256 {result['purchase_order']['sha256']})",
            f"- Dock count {result['dock_count']['path']} (sha256 {result['dock_count']['sha256']})"]
    return '\n'.join(out) + '\n'


def _has_token(text: str, token: str) -> bool:
    """TOKEN as a whole word: PO-1 does not match PO-10, A1 does not match A10."""
    return re.search(rf'(?<![A-Z0-9_-]){re.escape(token.upper())}(?![A-Z0-9_-])', text.upper()) is not None


def _report_table(text: str) -> dict | None:
    """The report's difference table as {ITEM: [cells]}, or None when there is no such table."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if [c.strip() for c in line.strip().strip('|').split('|')] == TABLE_HEADER:
            rows = {}
            for row in lines[index + 2:]:
                if not row.strip().startswith('|'):
                    break
                cells = [c.strip() for c in row.strip().strip('|').split('|')]
                rows.setdefault(norm_id(cells[0]), []).append(cells)
            return rows
    return None


def verify_report(root: Path, report, *, po: str, purchase_order=None, dock_count=None,
                  columns: dict | None = None) -> list[str]:
    """Recompute from the sources the report names and compare by meaning. Returns the problems found."""
    return checked_report(root, report, po=po, purchase_order=purchase_order, dock_count=dock_count,
                          columns=columns)[0]


# C-05: the purchase order and dock count a report may use are the owner's approved records, by default
# records/<PO>/purchase-order.csv and records/<PO>/dock-count.csv. The owner may name another location in
# DESK/receiving-sources.json ({"purchase_order": "...{po}...", "dock_count": "...{po}..."}), which no role writes.
# A report naming any other file, or a source in an order folder, the output folder or the review pile, does not
# verify. This catches mistakes and injected inputs (a same-ID PO supplied by the sender); it is not a security
# boundary against a role that can edit the owner's records.
SOURCES_CONFIG = 'receiving-sources.json'
DEFAULT_SOURCES = {'purchase_order': 'records/{po}/purchase-order.csv', 'dock_count': 'records/{po}/dock-count.csv'}
NOT_SOURCES = ('work-orders', 'output', 'review-pile')
SOURCE_LABELS = {'purchase_order': 'purchase order', 'dock_count': 'dock count'}


def _source_folder_problem(root: Path, path: Path, label: str) -> str | None:
    top = path.relative_to(root).parts[0].lower()
    if top in NOT_SOURCES:
        return (f'{label} {path.relative_to(root).as_posix()} is not a source: {top}/ holds orders or desk output, '
                "never the owner's records")
    return None


def approved_sources(root: Path, po: str) -> tuple[dict, list[str]]:
    """({'purchase_order': Path, 'dock_count': Path}, problems): the owner's approved records for PO."""
    config_path = inside(root, SOURCES_CONFIG)
    templates, problems = dict(DEFAULT_SOURCES), []
    if config_path.is_file():
        try:
            config = json.loads(config_path.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError):
            config = None
        if not isinstance(config, dict):
            return {}, [f'DESK/{SOURCES_CONFIG} is not a readable JSON object; ask the owner to fix it']
        bad = [k for k in DEFAULT_SOURCES if k in config and not (isinstance(config[k], str) and config[k].strip())]
        if bad:
            return {}, [f'DESK/{SOURCES_CONFIG}: {", ".join(bad)} must be a non-empty path (a "{{po}}" template '
                        'is allowed); ask the owner to fix it']
        templates.update({k: config[k] for k in DEFAULT_SOURCES if k in config})
    segment = norm_id(po)
    # The PO is registered by the Worker, so it is a single folder name or nothing: never "..", a separator,
    # a drive or anything else that could lead a template out of its folder.
    if segment in ('', '.', '..') or re.search(r'[/\\:\x00-\x1f]', segment):
        return {}, [f'purchase order {po!r} is not a single folder name, so it has no approved records']
    records = (root / 'records').resolve()
    paths = {}
    for kind, template in templates.items():
        label = SOURCE_LABELS[kind]
        try:
            path = inside(root, template.replace('{po}', segment))
        except DeskError as error:
            problems.append(f'approved {label} location {template!r} is not usable: {error}')
            continue
        problem = _source_folder_problem(root, path, f'approved {label} location')
        if problem is None and template == DEFAULT_SOURCES[kind] and not path.is_relative_to(records):
            problem = f'approved {label} location {path.relative_to(root).as_posix()} is outside records/'
        if problem:
            problems.append(problem)
        else:
            paths[kind] = path
    return paths, problems


def checked_report(root: Path, report, *, po: str, purchase_order=None, dock_count=None,
                   columns: dict | None = None) -> tuple[list[str], dict | None]:
    """verify_report's problems, and the reconcile result recomputed from the report's sources (None when
    the report names no usable sources). The result is what the report must say; use it only with no problems.

    The report's purchase order and dock count must be the owner's approved records (approved_sources);
    PURCHASE_ORDER and DOCK_COUNT, when given, are cross-checks and must name those same files."""
    path = inside(root, report, write=True)
    if not path.is_file():
        return [f'report not found at {path}'], None
    text = path.read_text(encoding='utf-8-sig')
    named = {'Slip': set(), 'Purchase order': set(), 'Dock count': set()}
    for line in text.splitlines():
        match = SOURCE_LINE.fullmatch(line.strip())
        if match:
            named[match[1]].add((match[2], match[3]))
    if len(named['Purchase order']) != 1 or len(named['Dock count']) != 1 or not named['Slip']:
        return ['report has no machine-checkable Sources lines (one purchase order, one dock count, the slips); '
                "keep the reconciler's section unchanged"], None
    ((po_named, po_digest),), ((dock_named, dock_digest),) = named['Purchase order'], named['Dock count']
    problems = []
    for given, listed, label in ((purchase_order, po_named, 'purchase order'), (dock_count, dock_named, 'dock count')):
        if given is not None and inside(root, given).relative_to(root).as_posix() != listed:
            problems.append(f'report used {label} {listed}, not {given}')
    # Bind both sources to the owner's approved records before reading any of them (fail closed).
    approved, binding = approved_sources(root, po)
    for kind, listed, given in (('purchase_order', po_named, purchase_order), ('dock_count', dock_named, dock_count)):
        label = SOURCE_LABELS[kind]
        for candidate in (listed, given):
            if candidate is not None:
                problem = _source_folder_problem(root, inside(root, candidate), label)
                if problem and problem not in binding:
                    binding.append(problem)
        if kind in approved:
            want = approved[kind].relative_to(root).as_posix()
            if inside(root, listed) != approved[kind]:
                binding.append(f'report used {label} {listed}, not the approved record {want} (the owner\'s records '
                               f'area, or DESK/{SOURCES_CONFIG})')
            elif not approved[kind].is_file():
                binding.append(f'the approved {label} {want} is missing; the result stays unresolved until the owner '
                               'supplies it')
    if binding:
        return problems + binding, None
    result = reconcile(root, po=po, purchase_order=po_named, dock_count=dock_named, from_ledger=True,
                       columns=columns)
    if po_digest != result['purchase_order']['sha256']:
        problems.append(f'purchase order {po_named} has changed since the report was written')
    if dock_digest != result['dock_count']['sha256']:
        problems.append(f'dock count {dock_named} has changed since the report was written')
    if named['Slip'] != {(s['slip'], s['sha256']) for s in result['slips']}:
        problems.append("report's slips are not the ledger's current slips as they are now")
    rows = _report_table(text)
    if rows is None:
        problems.append("report has no difference table; keep the reconciler's table unchanged")
    else:
        expected = {line['sku']: _row_cells(line) for line in result['lines']}
        for sku, cells in expected.items():
            found = rows.get(sku, [])
            if found != [cells]:
                problems.append(f'table row for {sku} should read: | ' + ' | '.join(cells) + ' |')
        problems += [f'table has an extra row for {sku}' for sku in rows if sku not in expected]
    wanted = [result['po']] + [s['shipment'] for s in result['slips']] + [s['order'] for s in result['slips']]
    problems += [f'report does not mention {item}' for item in wanted if not _has_token(text, item)]
    return problems, result


def write_report(root: Path, path: Path, text: str, *, replace: bool = False) -> str | None:
    """Write the report to PATH without silently losing an earlier one.

    A byte-identical rewrite is fine. A different existing file (an earlier order for the same PO, or a
    report with prose added) is refused unless REPLACE is given; then it is first copied to
    output/superseded/<name>.<UTC stamp>.md under a name that never overwrites. Returns that copy's
    desk-relative path, or None when nothing was superseded.
    """
    data = text.encode('utf-8')
    kept = None
    if path.exists():
        old = path.read_bytes()
        if old != data:
            name = path.relative_to(root).as_posix()
            if not replace:
                raise DeskError(f'{name} already exists and differs from this result (an earlier order or revision '
                                'for this PO, or added prose); nothing was written. Re-run with --replace to keep '
                                'the old file in output/superseded/ and write the new one')
            folder = root / 'output' / 'superseded'
            folder.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
            for count in range(1000):
                suffix = f'.{count}' if count else ''
                candidate = folder / f'{path.stem}.{stamp}{suffix}.md'
                try:
                    with open(candidate, 'xb') as stream:
                        stream.write(old)
                except FileExistsError:
                    continue
                kept = candidate.relative_to(root).as_posix()
                break
            else:
                raise DeskError(f'could not find a free name in output/superseded/ for {name}')
    write_text(path, text)
    return kept


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True, help='desk root')
    parser.add_argument('--po', required=True)
    parser.add_argument('--purchase-order', help="owner's purchase order file")
    parser.add_argument('--dock-count', help="owner's dock count file")
    parser.add_argument('--from-ledger', action='store_true', help='use the current slip of each shipment')
    parser.add_argument('--slip', action='append', help='SHIPMENT=PATH, instead of --from-ledger')
    parser.add_argument('--columns', action='append', help='KIND:ROLE=HEADER when a header is not recognised')
    parser.add_argument('--format', choices=('md', 'json'), default='md')
    parser.add_argument('--out', help='also write the Markdown section to this path in the output folder')
    parser.add_argument('--replace', action='store_true',
                        help='let --out replace a different existing report; the old one is kept in output/superseded/')
    parser.add_argument('--verify-report', help='check a written report against the sources it names')
    args = parser.parse_args(argv)
    try:
        root = desk_root(args.root)
        columns = parse_columns(args.columns)
        if args.verify_report:
            if not args.from_ledger:
                raise DeskError('--verify-report works from the ledger; add --from-ledger')
            problems = verify_report(root, args.verify_report, po=args.po, purchase_order=args.purchase_order,
                                     dock_count=args.dock_count, columns=columns)
            if not problems:
                report = inside(root, args.verify_report, write=True).relative_to(root).as_posix()
                ledger_module.record_report(root, args.po, report)
            print(json.dumps({'report': args.verify_report, 'problems': problems}, indent=2))
            return 1 if problems else 0
        if not args.purchase_order or not args.dock_count:
            raise DeskError('--purchase-order and --dock-count are required')
        result = reconcile(root, po=args.po, purchase_order=args.purchase_order, dock_count=args.dock_count,
                           slips=args.slip, from_ledger=args.from_ledger, columns=columns)
        superseded = None
        if args.out:
            superseded = write_report(root, inside(root, args.out, write=True), markdown(result),
                                      replace=args.replace)
    except (DeskError, OSError, json.JSONDecodeError) as error:
        print(json.dumps({'error': str(error)}))
        return 2
    if superseded:
        note = f'replaced {args.out}; the earlier report was kept at {superseded}'
        print(note, file=sys.stderr)
        if args.format == 'json':
            result = dict(result, superseded=superseded)
    print(markdown(result) if args.format == 'md' else json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
