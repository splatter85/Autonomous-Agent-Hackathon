"""Publication rules shared by the Intake guard, the spool, the monitor and the Worker's task admission.

Which inbox item Intake may work on (the monitor's eligibility rule), and the archived work-order
package: the archive writes a manifest of work-orders/N (path and SHA-256 of order.md and every
attachment) into originals/N or no-work/N, folders Intake cannot write. The offer and the
consumption boundary recompute the package against it and hold the item visibly on any difference.
The manifest detects a change that leaves the manifest and the task's recorded digest untouched; a
role that rewrites those too, or deletes the manifest and runs bind, is not detected. It prevents
nothing.

Stdlib only and no desk imports: the Intake plugin folder is copied alone into its Hermes profile,
and the checkout's monitor, inbox and objectives load this same file by path.
"""
import hashlib
import json
import os
import re
import stat
from pathlib import Path

NUMBER = re.compile(r'[0-9]{6,}')
MANIFEST = 'package.json'
SCHEMA = 'ethos.work-order-package.v1'

# Stable hold texts. A held item is listed, never skipped silently, and is not offered or admitted.
HOLD_CHANGED = 'held: work-order package differs from its archive manifest'
HOLD_UNBOUND = 'unbound (no manifest, legacy): held until bound with inbox.py bind (operator step)'
HOLD_INVALID = 'held: archive manifest is unreadable or malformed'
HOLD_INCOMPLETE = 'held: archived order is missing or not complete (no END OF ORDER line)'
HOLD_NO = 'held: archived order in originals reads Work requested: No'
HOLD_NO_WORK = 'held: order was archived as no work'
HOLD_UNARCHIVED = 'held: order is not archived in originals yet'
HOLD_SOURCE = 'held: archived item source.json is missing, linked or redirected'
HOLD_SOURCE_INVALID = 'held: archived item source.json is unreadable or does not name this item'
SOURCES = ('mailpit', 'desk-drop')


def redirected(path: Path) -> bool:
    try:
        m = path.lstat()
    except OSError:
        return False
    return stat.S_ISLNK(m.st_mode) or bool(getattr(m, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def has_complete_order(path: Path) -> bool:
    if redirected(path.parent) or redirected(path) or not path.is_file():
        return False
    last = b''
    with path.open('rb') as stream:
        for last in stream:
            pass
    return last.rstrip(b'\r\n') == b'END OF ORDER'


def order_predates_capture(order: Path, manifest: Path) -> bool:
    """An order last written before its item was captured cannot be about that item.

    The spool writes source.json just before it publishes an item; a role's later write of the
    order always carries a newer modification time. A missing manifest fails closed.
    """
    try:
        return order.stat().st_mtime_ns < manifest.stat().st_mtime_ns
    except OSError:
        return True


def _header_words(line: bytes) -> str:
    text = line.decode('utf-8', errors='replace').lstrip('﻿').replace('*', '').strip()
    return ' '.join(text.split()).casefold()


def order_header(order: Path, number: str):
    """('yes'|'no', None) for a readable header, else (None, reason).

    Tolerates trivial slips (case, bold, a missing or doubled full stop, spacing, extra blank
    lines); a wrong item number or a missing Work requested line is a flag, not a guess.
    """
    with order.open('rb') as stream:
        lines = [stream.readline(256) for _ in range(8)]
    content = [_header_words(line) for line in lines if line.strip()]
    if len(content) < 2:
        return None, 'order header is incomplete'
    heading = re.fullmatch(r'#*\s*work order\s+([0-9]{6,})\.*', content[0])
    if not heading:
        return None, 'first line is not "# Work order NNNNNN"'
    if heading.group(1) != number:
        return None, f'header names item {heading.group(1)}, not {number}'
    marker = re.fullmatch(r'work requested\s*:\s*(yes|no)\s*\.*', content[1])
    if not marker:
        return None, 'no "Work requested: Yes." or "Work requested: No." line after the heading'
    return marker.group(1), None


# --- Intake eligibility (one rule for the monitor's wake and Intake's write guard) -----------------

def _captured_items(root: Path) -> list:
    """[(number, order complete)] for captured inbox items, oldest first.

    An order written before its item was captured is not about that item: it counts as not complete.
    A numbered folder without a manifest is not a captured item; the spool sets it aside.
    """
    inbox = root / 'inbox'
    if not inbox.is_dir():
        return []
    items = []
    for item in sorted(inbox.iterdir(), key=lambda p: (len(p.name), p.name)):
        if not (item.is_dir() and item.name.isdigit()) or not (item / 'source.json').is_file():
            continue
        order = root / 'work-orders' / item.name / 'order.md'
        try:
            done = has_complete_order(order) and not order_predates_capture(order, item / 'source.json')
        except OSError:
            done = False
        items.append((item.name, done))
    return items


def inbox_waiting(root: Path) -> list:
    """Numbers of captured inbox items whose work order is not complete yet."""
    return [number for number, done in _captured_items(root) if not done]


def archive_pending(root: Path):
    """The oldest captured item whose order is complete but which the spool has not archived yet."""
    return next((number for number, done in _captured_items(root) if done), None)


def parked_intake_items(root: Path) -> set:
    """Item numbers the monitor parked after its wake limit; it then wakes Intake for the next one.

    Read-only. Unreadable state counts as none parked: the strict first-waiting rule applies.
    """
    try:
        receipts = json.loads((root / '.monitor' / 'state.json').read_bytes())['receipts']
        return {key.split(':', 1)[1] for key, receipt in receipts.items()
                if key.startswith('intake:') and isinstance(receipt, dict) and receipt.get('parked')}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return set()


def eligible_items(root: Path, parked=frozenset()) -> list:
    """Waiting items Intake may work on, oldest first (frozen PUB-01).

    An item becomes eligible only after every older item with a complete order has been archived to
    originals/ or no-work/: a later item waits behind archive_pending, and the monitor does not wake
    Intake for it. Items the monitor parked are passed over.
    """
    items = _captured_items(root)
    barrier = next((number for number, done in items if done), None)
    return [number for number, done in items if not done and number not in parked
            and (barrier is None or (len(number), number) < (len(barrier), barrier))]


def current_item(root: Path, parked=frozenset()):
    """The one item Intake may write work-orders/N and review-pile/N for, or None."""
    ready = eligible_items(root, parked)
    return ready[0] if ready else None


# --- the archived work-order package ---------------------------------------------------------------

def _sha256(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def package_files(root: Path, number: str) -> list:
    """[{'path', 'sha256'}] for every file under work-orders/N, sorted by path.

    ValueError for a link, junction, hard link or other non-regular entry: no digest is guessed.
    """
    folder = root / 'work-orders' / number
    if redirected(folder) or not folder.is_dir():
        raise ValueError('work-order folder is missing or redirected')

    def fail(exc):
        raise exc
    files = []
    for parent, dirs, names in os.walk(folder, followlinks=False, onerror=fail):
        for name in dirs:
            if redirected(Path(parent) / name):
                raise ValueError('redirected folder in the work-order package')
        for name in names:
            path = Path(parent) / name
            m = path.lstat()
            if redirected(path) or not stat.S_ISREG(m.st_mode) or m.st_nlink != 1:
                raise ValueError('linked or non-regular file in the work-order package')
            files.append({'path': path.relative_to(root).as_posix(), 'sha256': _sha256(path)})
    return sorted(files, key=lambda row: row['path'])


PENDING_WRITE = '.hermes-tmp.'  # Hermes writes a file as .hermes-tmp.XXXX, then renames it into place


def package_unsettled(files: list) -> str | None:
    """Why work-orders/N is not ready to be sealed yet, or None.

    Intake can issue the slip write and the order write in one turn; the order can land while the
    slip is still a Hermes temp file. Sealing then records the temp file, the rename changes the
    package, and the shipment is held for good (2026-11-30 gauntlet: 3 of 80, every one with a
    .hermes-tmp entry in its manifest). The archive waits for the temp file to go instead. A temp
    file that never goes keeps the item visibly unarchived, never silently sealed.
    """
    for row in files:
        if Path(row['path']).name.startswith(PENDING_WRITE):
            return f'a write into the work-order folder is still in progress ({row["path"]}; if it stays, remove it)'
    return None


def package_record(root: Path, number: str) -> dict:
    return {'schema': SCHEMA, 'number': number, 'files': package_files(root, number)}


def _differences(recorded: list, current: list) -> list:
    old = {row['path']: row['sha256'] for row in recorded}
    new = {row['path']: row['sha256'] for row in current}
    return sorted(path for path in old.keys() | new.keys() if old.get(path) != new.get(path))


def check_package(root: Path, number: str, archive: Path):
    """('bound', evidence) | ('unbound', HOLD_UNBOUND) | ('held', hold text) for archive/package.json."""
    manifest = archive / MANIFEST
    if not manifest.exists() and not redirected(manifest):
        return 'unbound', HOLD_UNBOUND
    try:
        m = manifest.lstat()
        if redirected(manifest) or not stat.S_ISREG(m.st_mode) or m.st_nlink != 1:
            raise ValueError('manifest is not a single-link regular file')
        data = manifest.read_bytes()
        record = json.loads(data)
        files = record['files']
        if (record.get('schema') != SCHEMA or record.get('number') != number or not isinstance(files, list)
                or not all(isinstance(row, dict) and isinstance(row.get('path'), str)
                           and isinstance(row.get('sha256'), str) for row in files)):
            raise ValueError('manifest shape')
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return 'held', HOLD_INVALID
    try:
        current = package_files(root, number)
    except (OSError, ValueError):
        return 'held', f'{HOLD_CHANGED} (a package entry is missing, linked or unreadable)'
    changed = _differences(files, current)
    if changed:
        return 'held', f'{HOLD_CHANGED} ({", ".join(changed)})'
    return 'bound', {'manifest': f'{archive.parent.name}/{number}/{MANIFEST}',
                     'manifest_sha256': hashlib.sha256(data).hexdigest(), 'files': len(files)}


def source_hold(archive: Path, number: str):
    """A hold text when the archived item's source.json is not a single-link regular file naming this item."""
    source = archive / 'source.json'
    try:
        m = source.lstat()
    except OSError:
        return HOLD_SOURCE
    if redirected(source) or not stat.S_ISREG(m.st_mode) or m.st_nlink != 1:
        return HOLD_SOURCE
    try:
        data = json.loads(source.read_bytes())
    except (OSError, ValueError):
        return HOLD_SOURCE_INVALID
    if not isinstance(data, dict) or data.get('number') != number or data.get('source') not in SOURCES:
        return HOLD_SOURCE_INVALID
    return None


def admission_hold(root: Path, number: str):
    """(None, evidence) when the archived package may be offered or admitted, else (hold text, None).

    Order of checks: where the item is archived, then its source.json, then the manifest (a
    full-access change), then the order's completeness and header, then a missing manifest (a
    pre-ECH-6 archive). The offer (monitor) and the consume boundary (objectives) share this check.
    """
    archive = root / 'originals' / number
    if redirected(archive) or not archive.is_dir():
        no_work = root / 'no-work' / number
        return (HOLD_NO_WORK if no_work.is_dir() and not redirected(no_work) else HOLD_UNARCHIVED), None
    hold = source_hold(archive, number)
    if hold:
        return hold, None
    status, detail = check_package(root, number, archive)
    if status == 'held':
        return detail, None
    order = root / 'work-orders' / number / 'order.md'
    if not has_complete_order(order):
        return HOLD_INCOMPLETE, None
    answer, problem = order_header(order, number)
    if problem:
        return problem, None
    if answer == 'no':
        return HOLD_NO, None
    if status == 'unbound':
        return detail, None
    return None, detail
