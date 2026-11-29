"""Shared, model-free helpers for the receiving skills: desk path guard and table reading.

Every path is resolved inside the desk root. Outside material (inbox, originals, raw desk drops
and the inbox staging area) is refused, and writes are limited to the desk's output folder.
"""
import csv
import hashlib
import io
import json
import os
import re
from pathlib import Path

FORBIDDEN = {'inbox', 'originals', 'desk-drop', '.inbox-staging'}
LEDGER = Path('output') / 'receiving-ledger.json'
END_OF_ORDER = 'END OF ORDER'

# Header synonyms after normalisation (lower case, non-alphanumerics to "_").
COLUMNS = {
    'po': ('purchase_order', 'po', 'po_number', 'purchase_order_number', 'po_no'),
    'shipment': ('shipment', 'shipment_id', 'shipment_number', 'shipment_no', 'asn'),
    'sku': ('sku', 'item', 'item_code', 'item_number', 'item_no', 'part', 'part_number', 'product',
            'product_code'),
}
QUANTITY = {
    'slip': ('shipped_units', 'shipped', 'shipped_qty', 'qty_shipped', 'quantity_shipped'),
    'po': ('ordered_units', 'ordered', 'ordered_qty', 'qty_ordered', 'quantity_ordered'),
    'dock': ('counted_units', 'counted', 'count', 'counted_qty', 'qty_counted', 'received',
             'received_units', 'received_qty', 'qty_received'),
}
GENERIC_QUANTITY = ('quantity', 'qty', 'units')


class DeskError(ValueError):
    """A refused path or unreadable input; the message says what to fix."""


def desk_root(value) -> Path:
    root = Path(value).resolve()
    if not root.is_dir():
        raise DeskError(f'desk root is not a directory: {value}')
    return root


def inside(root: Path, value, *, write: bool = False) -> Path:
    """Resolve VALUE (absolute or desk-relative) and refuse anything outside the permitted desk area."""
    raw = Path(value)
    path = (raw if raw.is_absolute() else root / raw).resolve()
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        raise DeskError(f'path is outside the desk: {value}') from None
    if not parts:
        raise DeskError(f'path names the desk root itself: {value}')
    if parts[0].lower() in FORBIDDEN:
        raise DeskError(f'{parts[0]}/ holds outside material; work from the order folder instead: {value}')
    if write and parts[0].lower() != 'output':
        raise DeskError(f'writes are limited to the desk output folder: {value}')
    return path


def order_folder(root: Path, order: str) -> Path:
    if not re.fullmatch(r'\d{1,12}', order):
        raise DeskError(f'order number must be digits: {order!r}')
    return inside(root, Path('work-orders') / order)


def complete_order_text(root: Path, order: str) -> str:
    path = order_folder(root, order) / 'order.md'
    if not path.is_file():
        raise DeskError(f'no work order at {path}')
    text = path.read_text(encoding='utf-8-sig')
    lines = text.rstrip('\r\n').splitlines()
    if not lines or lines[-1].strip() != END_OF_ORDER:
        raise DeskError(f'order {order} is incomplete: its last line is not {END_OF_ORDER}')
    return text


def write_text(path: Path, text: str) -> None:
    """Write through a temporary sibling and replace, so a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(text, encoding='utf-8', newline='\n')
    os.replace(temporary, path)


def write_json(path: Path, data) -> None:
    write_text(path, json.dumps(data, indent=2, sort_keys=True) + '\n')


def _normal(header: str) -> str:
    return re.sub(r'[^a-z0-9]+', '_', header.strip().lower()).strip('_')


def _rows(path: Path) -> list[list[str]]:
    text = path.read_text(encoding='utf-8-sig')
    if path.suffix.lower() == '.csv':
        return [row for row in csv.reader(io.StringIO(text, newline='')) if any(c.strip() for c in row)]
    table = [line.strip() for line in text.splitlines() if line.strip().startswith('|')]
    rows = []
    for line in table:
        cells = [cell.strip() for cell in line.strip('|').split('|')]
        if all(re.fullmatch(r':?-{3,}:?', cell) for cell in cells if cell):
            continue
        rows.append(cells)
    if not rows:
        raise DeskError(f'no CSV or Markdown pipe table found in {path}')
    return rows


def _pick(headers: dict, names) -> str | None:
    found = [headers[n] for n in names if n in headers]
    return found[0] if found else None


def read_table(path: Path, kind: str, overrides: dict | None = None) -> dict:
    """Read a slip, purchase order or dock count into rows of po/shipment/sku/qty.

    The quantity stays None when its cell is not a whole number; nothing is invented.
    """
    rows = _rows(path)
    header, body = rows[0], rows[1:]
    normal = {}
    for cell in header:
        normal.setdefault(_normal(cell), cell)
    chosen = {}
    overrides = overrides or {}
    for role in ('po', 'shipment', 'sku', 'qty'):
        if role in overrides:
            if overrides[role] not in header:
                raise DeskError(f'{path.name}: column {overrides[role]!r} not in header {header}')
            chosen[role] = overrides[role]
            continue
        names = COLUMNS.get(role) or QUANTITY[kind] + GENERIC_QUANTITY
        chosen[role] = _pick(normal, names)
    for role in ('sku', 'qty'):
        if chosen[role] is None:
            raise DeskError(f'{path.name}: cannot tell which column is the {role}; header is {header}. '
                            f'Name it with --columns {kind}:{role}=HEADER')
    index = {role: header.index(name) for role, name in chosen.items() if name is not None}
    out, issues = [], []
    for number, row in enumerate(body, start=2):
        cell = {role: (row[i].strip() if i < len(row) else '') for role, i in index.items()}
        if not cell['sku']:
            issues.append(f'{path.name} row {number}: blank item code; row not used')
            continue
        quantity = cell['qty'].replace(',', '')
        qty = int(quantity) if re.fullmatch(r'\d+', quantity) else None
        if qty is None:
            issues.append(f'{path.name} row {number}: quantity {cell["qty"]!r} for {cell["sku"]} '
                          'is not a whole number; left unreadable')
        out.append({'po': cell.get('po') or None, 'shipment': cell.get('shipment') or None,
                    'sku': cell['sku'], 'qty': qty, 'raw_qty': cell['qty'], 'row': number})
    return {'path': path, 'columns': chosen, 'rows': out, 'issues': issues}


def sku_key(sku: str) -> str:
    return re.sub(r'\s+', ' ', sku).strip().upper()


def slip_lines(table: dict, po: str, shipment: str) -> tuple[dict, list[str]]:
    """Total a slip's lines per item for one PO and shipment. Returns ({sku: qty|None}, issues)."""
    lines, issues = {}, list(table['issues'])
    for row in table['rows']:
        if row['po'] and row['po'] != po:
            issues.append(f'{table["path"].name} row {row["row"]}: purchase order {row["po"]} is not {po}; '
                          'row not used')
            continue
        if row['shipment'] and row['shipment'] != shipment:
            issues.append(f'{table["path"].name} row {row["row"]}: shipment {row["shipment"]} is not '
                          f'{shipment}; row not used')
            continue
        key = sku_key(row['sku'])
        if key in lines:
            issues.append(f'{table["path"].name}: {row["sku"]} appears on more than one line; lines added')
            lines[key] = None if lines[key] is None or row['qty'] is None else lines[key] + row['qty']
        else:
            lines[key] = row['qty']
    return lines, issues


def fingerprint(po: str, shipment: str, lines: dict) -> str:
    body = json.dumps([po, shipment, sorted((k, v) for k, v in lines.items())], separators=(',', ':'))
    return hashlib.sha256(body.encode('utf-8')).hexdigest()


def parse_columns(values) -> dict:
    """--columns slip:qty=Shipped Qty  ->  {'slip': {'qty': 'Shipped Qty'}}"""
    result = {}
    for value in values or ():
        match = re.fullmatch(r'(slip|po|dock):(po|shipment|sku|qty)=(.+)', value)
        if not match:
            raise DeskError(f'--columns expects KIND:ROLE=HEADER with KIND slip|po|dock, got {value!r}')
        result.setdefault(match[1], {})[match[2]] = match[3]
    return result
