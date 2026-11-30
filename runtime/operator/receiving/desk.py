"""Shared, model-free helpers for the receiving skills: desk path guard, order fields and table reading.

Every path is resolved inside the desk root. Outside material (inbox, originals, no-work
originals, raw desk drops and the inbox staging area) is refused at any depth, and writes are
limited to the output folder.
"""
import csv
import hashlib
import io
import json
import os
import re
import tempfile
import time
from pathlib import Path

FORBIDDEN = {'inbox', 'originals', 'no-work', 'desk-drop', '.inbox-staging'}
LEDGER = Path('output') / 'receiving-ledger.json'
END_OF_ORDER = 'END OF ORDER'

# Header synonyms after normalisation (lower case, non-alphanumerics to "_").
COLUMNS = {
    'po': ('purchase_order', 'po', 'po_number', 'purchase_order_number', 'po_no'),
    'shipment': ('shipment', 'shipment_id', 'shipment_number', 'shipment_no', 'asn'),
    'sku': ('sku', 'item', 'item_code', 'item_number', 'item_no', 'part', 'part_number', 'product',
            'product_code'),
    # Optional: the unit each quantity is given in, kept as written and never converted.
    'unit': ('uom', 'unit', 'unit_of_measure'),
}
QUANTITY = {
    'slip': ('shipped_units', 'shipped', 'shipped_qty', 'qty_shipped', 'quantity_shipped'),
    'po': ('ordered_units', 'ordered', 'ordered_qty', 'qty_ordered', 'quantity_ordered'),
    'dock': ('counted_units', 'counted', 'count', 'counted_qty', 'qty_counted', 'received',
             'received_units', 'received_qty', 'qty_received'),
}
GENERIC_QUANTITY = ('quantity', 'qty', 'units')
# A whole number, or one with clean thousands groups (1,500). "1,5" is unreadable, not 15.
WHOLE_NUMBER = re.compile(r'\d+|\d{1,3}(?:,\d{3})+')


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
    for part in parts:
        if part.lower() in FORBIDDEN:
            raise DeskError(f'{part}/ holds outside material; work from the order folder instead: {value}')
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


def order_field(text: str, label: str) -> str | None:
    """The value of the order's own labelled line, e.g. `From: a@b.test` or `- **Message-ID:** <x@y>`.

    Only a line that starts with the label counts; an address mentioned in a sentence does not.
    Two different values for one label are a conflict to resolve, not a choice.
    """
    pattern = re.compile(rf'\s*(?:[-*]\s+)?(?:\*\*)?{re.escape(label)}\s*:\s*(?:\*\*)?\s*(.*?)\s*',
                         re.IGNORECASE)
    values = set()
    for line in text.splitlines():
        match = pattern.fullmatch(line)
        if match and match[1].strip('`* '):
            values.add(match[1].strip('`* '))
    if len(values) > 1:
        raise DeskError(f'the order has more than one {label} line ({", ".join(sorted(values))}); ask Intake')
    return values.pop() if values else None


# The order's own destination section (INTAKE_RULES_V1 rule 4; role_notes ORDER_SKELETON), as Intake writes it:
#   WHERE THE RESULT GOES
#   Email: a reply to the From address in the same thread.   |   Desk output folder, no reply: ...
DESTINATION_HEADING = re.compile(r'\s*(?:#+\s*)?(?:\d+[.)]\s*)?(?:\*\*)?\s*where the result goes\s*(?:\*\*)?\s*:?'
                                 r'\s*(?:\*\*)?\s*(.*)', re.IGNORECASE)
MAX_DESTINATION = 2000   # characters; a longer section is never read as a reply (and keeps the matching bounded)
# The section ends at the skeleton's next heading, any Markdown or numbered heading, or END OF ORDER.
SECTION_END = re.compile(r'\s*(?:#+\s*\S.*|(?:\d+[.)]\s*)?(?:\*\*)?\s*(?:PREMISE|OBJECTIVE|APPROVED DELIVERABLES\b.*'
                         r'|PLAIN FACTS|WORK DOCUMENTS|MISSING OR CONFLICTING|FOR THE DIRECTOR|LEFT OUT)\s*(?:\*\*)?'
                         r'\s*:?\s*|END OF ORDER\s*)', re.IGNORECASE)
# No-reply wording anywhere in the section wins. "no Reply-To" / "no reply-all" are header talk, not a decision.
NO_REPLY = re.compile(
    r"(?i)\bno[\s-]+(?:reply|response|answer)\b(?!-(?:all|to)\b)|\bnothing (?:is |will be )?sent\b|\bno result\b"
    r"|\bwithout (?:a |any )?(?:reply|response|answer)\b"
    r"|\b(?:not|never)\s+(?:to\s+)?(?:be\s+)?(?:reply|replied|replying|answer(?:ed)?|respond(?:ed)?)\b"
    r"|\b(?:do|does|did|should|must|will)(?:n['’]t|\s+not)\s+(?:send|reply|answer|respond|want)\b")
# The only reply form accepted is the skeleton's own line, whole (allowlist, fail-closed):
#   Email: a reply to <the From address | the sender | address> in the same thread[ (Message-ID: <id>)].
_ADDRESS = r'<?[A-Za-z0-9.!#$%&\'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+>?'
_TARGET = (rf'(?:{_ADDRESS}|the (?:original )?(?:From address|sender)(?: \(?{_ADDRESS}\)?)?'
           rf'|(?:the )?sender {_ADDRESS})')
# This complete second sentence specifies where the documents stay. The reply itself is still unconditional.
_LOCAL_FILING = r"the receiving report and the desk notes go in the desk['\u2019]s own folders,\s*not to the sender"
EMAIL_REPLY = re.compile(
    rf'(?i)(?:[-*]\s*)?(?:\*\*)?\s*e-?mail\s*(?:\*\*)?\s*:\s*(?:\*\*)?\s*'
    rf'(?:an? (?:same[- ]thread )?reply to {_TARGET} in the same thread|(?:a )?same[- ]thread reply to {_TARGET})'
    r'(?:\s*[(,;]?\s*(?:Message-ID:?\s*)?<[^<>\s]+@[^<>\s]+>\)?)?\s*'
    rf'(?:\.\s+{_LOCAL_FILING})?\.?\s*')


def result_destination(text: str) -> tuple[str, str]:
    """('reply' | 'no-reply', why) from the order's WHERE THE RESULT GOES section. Model-free and fail-closed.

    Each destination must contain the complete unconditional reply line. Its optional second sentence may
    say the receiving report and desk notes stay in the desk's folders. No-reply wording anywhere wins,
    and missing, ambiguous, qualified or additional instructions fail closed."""
    sections, current = [], None
    for line in text.splitlines():
        heading = DESTINATION_HEADING.fullmatch(line)
        if heading:
            current = [heading[1].strip()] if heading[1].strip() else []
            sections.append(current)
        elif current is not None:
            if SECTION_END.fullmatch(line):
                current = None
            else:
                current.append(line.strip())
    if not sections:
        return 'no-reply', 'the order has no WHERE THE RESULT GOES section, so no reply is in scope'
    if any(len(' '.join(lines)) > MAX_DESTINATION for lines in sections):   # the skeleton's line is short
        return 'no-reply', 'the order\'s WHERE THE RESULT GOES section is too long to be the plain reply line'
    firsts = [first_lines(lines) for lines in sections]
    if not all(firsts):
        return 'no-reply', 'the order\'s WHERE THE RESULT GOES section is empty, so no reply is in scope'
    if any(NO_REPLY.search(' '.join(lines)) for lines in sections):
        return 'no-reply', 'the order says no reply (WHERE THE RESULT GOES)'
    only_the_line = all(len([line for line in lines if line]) == len(first) for lines, first in zip(sections, firsts))
    paragraphs = (re.sub(r'\s+', ' ', ' '.join(first)) for first in firsts)
    if only_the_line and all(EMAIL_REPLY.fullmatch(text) for text in paragraphs):
        return 'reply', 'the order says the result goes by reply (WHERE THE RESULT GOES)'
    return 'no-reply', ('the order\'s WHERE THE RESULT GOES section is not the plain reply line "Email: a reply to '
                        '... in the same thread", so no reply is in scope')


def first_lines(lines: list[str]) -> list[str]:
    """The non-blank lines of a section's first paragraph."""
    out = []
    for line in lines:
        if line:
            out.append(line)
        elif out:
            break
    return out


def norm_id(value: str) -> str:
    """Purchase order, shipment and item IDs match regardless of case and spacing."""
    return re.sub(r'\s+', ' ', value or '').strip().upper()


sku_key = norm_id


def write_bytes(path: Path, data: bytes) -> None:
    """Write through a uniquely named temporary sibling and replace, so a reader never sees half a file
    and two writers never share a temporary file. Windows refuses a replace while another process
    briefly holds the target open; that is retried for a few seconds."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + '.', suffix='.tmp')
    try:
        with os.fdopen(handle, 'wb') as stream:
            stream.write(data)
        for attempt in range(100):
            try:
                os.replace(temporary, path)
                return
            except PermissionError:
                if attempt == 99:
                    raise
                time.sleep(0.05)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_text(path: Path, text: str) -> None:
    write_bytes(path, text.encode('utf-8'))


def write_json(path: Path, data) -> None:
    write_text(path, json.dumps(data, indent=2, sort_keys=True) + '\n')


def _normal(header: str) -> str:
    return re.sub(r'[^a-z0-9]+', '_', header.strip().lower()).strip('_')


def _rows(path: Path) -> list[list[str]]:
    text = path.read_text(encoding='utf-8-sig')
    if path.suffix.lower() == '.csv':
        return [row for row in csv.reader(io.StringIO(text, newline='')) if any(c.strip() for c in row)]
    table = []
    for line in text.splitlines():  # the first table only; a later table is not data rows
        if line.strip().startswith('|'):
            table.append(line.strip())
        elif table:
            break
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
    for role in ('po', 'shipment', 'sku', 'qty', 'unit'):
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
        qty = int(cell['qty'].replace(',', '')) if WHOLE_NUMBER.fullmatch(cell['qty']) else None
        if qty is None:
            issues.append(f'{path.name} row {number}: quantity {cell["qty"]!r} for {cell["sku"]} '
                          'is not a whole number; left unreadable')
        out.append({'po': cell.get('po') or None, 'shipment': cell.get('shipment') or None,
                    'sku': cell['sku'], 'qty': qty, 'raw_qty': cell['qty'], 'unit': cell.get('unit') or None,
                    'row': number})
    return {'path': path, 'columns': chosen, 'rows': out, 'issues': issues}


def unit_set(units) -> set:
    """The distinct units in a list as written, compared regardless of case and outer spaces."""
    return {unit.strip().upper() for unit in units or ()}


UNKNOWN_UNIT = 'UNKNOWN'


def units_agree(left, right) -> bool:
    """False when two sources give different units, or either gives more than one; a source with no
    unit is no conflict. Quantities whose units do not agree are never compared, added or converted.
    The literal unit "unknown" is a stated unknown, not a blank: it agrees with nothing, itself included."""
    left, right = unit_set(left), unit_set(right)
    if UNKNOWN_UNIT in left | right:
        return False
    return len(left) <= 1 and len(right) <= 1 and (not left or not right or left == right)


def add_line(totals: dict, issues: list, label: str, row: dict, units: dict | None = None) -> None:
    """Add one row to per-item totals; a repeated item is added and noted, never silently merged.

    UNITS collects each item's units as the rows write them ({sku: [unit, ...]}); pass the same dict
    for every row of a table. A repeated item whose lines give different units is never added: its
    total becomes None (shown as "mixed units") and the lines are noted.
    """
    key = sku_key(row['sku'])
    units = {} if units is None else units
    if row.get('unit') and row['unit'] not in units.setdefault(key, []):
        units[key].append(row['unit'])
    if key in totals:
        if len(unit_set(units.get(key))) > 1:
            issues.append(f'{label}: {row["sku"]} appears on more than one line in different units; '
                          'lines not added')
            totals[key] = None
            return
        issues.append(f'{label}: {row["sku"]} appears on more than one line; lines added')
        totals[key] = None if totals[key] is None or row['qty'] is None else totals[key] + row['qty']
    else:
        totals[key] = row['qty']


def slip_lines(table: dict, po: str, shipment: str, units: dict | None = None) -> tuple[dict, list[str], dict]:
    """Total a slip's lines per item for one PO and shipment.

    Returns ({sku: qty|None}, issues, {sku: [raw quantity cells]}). The raw cells keep two different
    unreadable values ("unknown", "damaged") apart, where both totals would be None. UNITS, when
    given, collects the units of the lines used (see add_line).
    """
    lines, issues, raw = {}, list(table['issues']), {}
    units = {} if units is None else units
    name = table['path'].name
    for row in table['rows']:
        if row['po'] and norm_id(row['po']) != norm_id(po):
            issues.append(f'{name} row {row["row"]}: purchase order {row["po"]} is not {po}; row not used')
            continue
        if row['shipment'] and norm_id(row['shipment']) != norm_id(shipment):
            issues.append(f'{name} row {row["row"]}: shipment {row["shipment"]} is not {shipment}; row not used')
            continue
        add_line(lines, issues, name, row, units)
        raw.setdefault(sku_key(row['sku']), []).append(row['raw_qty'])
    return lines, issues, raw


def fingerprint(po: str, shipment: str, lines: dict, raw: dict, units: dict | None = None) -> str:
    """The identity of a slip's lines for one shipment. UNITS ({sku: [unit as written]}) are part of it,
    so 6 PK and 6 EA differ; a slip that gives no units keeps the fingerprint it had before units counted."""
    parts = [norm_id(po), norm_id(shipment), sorted((k, v) for k, v in lines.items()),
             sorted((k, sorted(v)) for k, v in raw.items())]
    named = sorted((k, sorted(v)) for k, v in (units or {}).items() if v)
    if named:
        parts.append(named)
    body = json.dumps(parts, separators=(',', ':'))
    return hashlib.sha256(body.encode('utf-8')).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_columns(values) -> dict:
    """--columns slip:qty=Shipped Qty  ->  {'slip': {'qty': 'Shipped Qty'}}"""
    result = {}
    for value in values or ():
        match = re.fullmatch(r'(slip|po|dock):(po|shipment|sku|qty)=(.+)', value)
        if not match:
            raise DeskError(f'--columns expects KIND:ROLE=HEADER with KIND slip|po|dock, got {value!r}')
        result.setdefault(match[1], {})[match[2]] = match[3]
    return result
