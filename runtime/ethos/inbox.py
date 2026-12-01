"""Model-free spool. It captures payload bytes, not instructions or decisions."""
import argparse
import hashlib
import http.client
import ipaddress
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from local_files import (LockBusy, has_complete_order, is_redirected, local_directory, lock_held, order_header,
                         order_predates_capture, process_lock, publication, regular_file, serialized, write_json)

# A scan failure that must not kill the watcher: files, Mailpit, and the SQLite scan lock.
SCAN_ERRORS = (OSError, ValueError, OverflowError, KeyError, http.client.HTTPException, sqlite3.Error)


@dataclass(frozen=True)
class Submission:
    kind: str
    source_id: str
    received: datetime
    location: Path | None = None


class Mailpit:
    def __init__(self, endpoint: str, mailbox: str):
        parts = urlsplit(endpoint)
        try:
            permitted = (parts.scheme == 'http' and ipaddress.ip_address(parts.hostname or '').is_loopback
                         and parts.port is not None and parts.username is None and parts.password is None
                         and parts.path in ('', '/') and not parts.query and not parts.fragment)
        except ValueError:
            permitted = False
        if not permitted:
            raise ValueError('Mailpit must be an HTTP numeric loopback endpoint with an explicit port')
        self.host, self.port = parts.hostname, parts.port
        self.mailbox = mailbox.casefold()

    def get(self, path: str) -> bytes:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=10)
        try:
            connection.request('GET', path)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise ValueError(f'Mailpit returned HTTP {response.status}; nothing was followed')
                return response.read()
        finally:
            connection.close()

    def list_messages(self, failed: list | None = None):
        """Yield addressed messages; a malformed row is reported in `failed` and skipped."""
        failed = [] if failed is None else failed
        seen = set()
        start = 0
        while True:
            path = '/api/v1/messages?' + urlencode({'limit': 50, 'start': start})
            page = json.loads(self.get(path))['messages']
            if not isinstance(page, list):
                raise ValueError('invalid Mailpit message page')
            if not page:
                return
            ids = [repr(row.get('ID')) if isinstance(row, dict) else repr(row) for row in page]
            if len(set(ids)) != len(ids) or set(ids) & seen:
                raise ValueError('Mailpit list changed during pagination; retry the scan')
            seen.update(ids)
            for row in page:
                try:
                    if not any(isinstance(address, dict)
                               and str(address.get('Address', '')).casefold() == self.mailbox
                               for address in (row.get('To') or [])):
                        continue
                    row_id = row['ID']
                    if not isinstance(row_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', row_id):
                        raise ValueError('invalid Mailpit message ID')
                    created = datetime.fromisoformat(row['Created'])
                    if created.tzinfo is None:
                        raise ValueError('Mailpit provided a timestamp with no timezone')
                    created = created.astimezone(timezone.utc)  # an edge date can overflow here
                except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as exc:
                    row_id = row.get('ID') if isinstance(row, dict) else None
                    failed.append({'source': 'mailpit', 'reason': f'malformed list row ({type(exc).__name__})',
                                   'source_id': row_id if isinstance(row_id, str)
                                   and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', row_id) else None})
                    continue
                yield Submission('mailpit', row_id, created)
            start += len(page)

    def save(self, entry: Submission, target: Path) -> list[dict]:
        """Save the raw message and each attachment. One attachment that cannot be fetched becomes a
        placeholder note; a dropped connection (OSError) still retries the whole message next scan."""
        route = '/api/v1/message/' + quote(entry.source_id, safe='')
        (target / 'message.eml').write_bytes(self.get(route + '/raw'))
        metadata = json.loads(self.get(route))
        result = []
        seen = set()
        for part in (metadata.get('Attachments') or []) + (metadata.get('Inline') or []):
            part = part if isinstance(part, dict) else {}
            part_id, original_name = part.get('PartID'), _text_or_none(part.get('FileName'))
            details = {'part_id': part_id if isinstance(part_id, str) else None,
                       'media_type': _text_or_none(part.get('ContentType'))}
            try:
                if (not isinstance(part_id, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+', part_id)
                        or part_id in ('.', '..')):
                    raise ValueError('invalid Mailpit attachment ID')
                if part_id in seen:
                    continue
                seen.add(part_id)
                data = self.get(route + '/part/' + quote(part_id, safe=''))
            except (ValueError, http.client.HTTPException) as exc:
                result.append(unavailable_attachment(target, len(result) + 1, original_name, exc) | details)
                continue
            result.append(save_attachment(target, len(result) + 1, data, original_name) | details)
        return result


def _text_or_none(value):
    return value if isinstance(value, str) else None


UNREADABLE = 'needs human review: not machine-readable'
UNFETCHED = 'needs human review: attachment could not be fetched'
IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg', '.gif', '.tif', '.tiff', '.bmp', '.webp', '.heic', '.heif'}
IMAGE_MAGIC = (b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff', b'GIF87a', b'GIF89a', b'II*\x00', b'MM\x00*')


def machine_readable(data: bytes, original_name: str | None) -> bool:
    """False for images and for PDFs with no font resource (a scan): a reader would only guess.

    A PDF whose fonts sit in a compressed object stream is also flagged; that errs toward review.
    """
    suffix = Path(original_name or '').suffix.casefold()
    if suffix in IMAGE_SUFFIXES or data.startswith(IMAGE_MAGIC) or data[8:12] == b'WEBP':
        return False
    if suffix == '.pdf' or data.startswith(b'%PDF'):
        return b'/Font' in data
    return True


def save_attachment(target: Path, index: int, data: bytes, original_name: str | None) -> dict:
    """Byte-exact copy under a spool-chosen name; images and scans are flagged for human review."""
    (target / 'attachments').mkdir(exist_ok=True)
    suffix = Path(original_name or '').suffix.casefold()
    if suffix not in {'.csv', '.txt', '.md', '.json', '.pdf', '.xlsx', '.docx', '.png', '.jpg', '.jpeg'}:
        suffix = '.bin'
    name = f'attachments/{index:03d}{suffix}'
    (target / name).write_bytes(data)
    saved = {'file': name, 'original_name': original_name}
    if not machine_readable(data, original_name):
        saved['review'] = UNREADABLE
    return saved


def unavailable_attachment(target: Path, index: int, original_name: str | None, exc: Exception) -> dict:
    """A placeholder note in the attachment's slot, so the item still publishes and nothing is guessed."""
    (target / 'attachments').mkdir(exist_ok=True)
    name = f'attachments/{index:03d}.unavailable.txt'
    reason = f'{type(exc).__name__}: {exc}'[:200]
    (target / name).write_text(
        'This attachment could not be fetched from Mailpit when the item was captured.\n'
        f'Reason: {reason}\n'
        'The complete original message, including this attachment, is message.eml in this item.\n'
        f'{UNFETCHED}.\n', encoding='utf-8')
    return {'file': name, 'original_name': original_name, 'unavailable': reason, 'review': UNFETCHED}


def desk_drops(drop: Path, failed: list) -> list[Submission]:
    """Ready drops; a listing or stat error is reported for retry and does not stop the scan."""
    try:
        candidates = sorted(drop.glob('*.ready'))
    except OSError as exc:
        failed.append({'source': 'desk-drop', 'reason': f'desk-drop listing failed ({type(exc).__name__})',
                       'retry': True})
        return []
    found = []
    for directory in candidates:
        try:
            if is_redirected(directory) or not directory.is_dir():
                continue
            received = datetime.fromtimestamp(directory.stat().st_mtime, timezone.utc)
        except (OSError, ValueError, OverflowError) as exc:  # an edge timestamp cannot stop the scan
            failed.append({'source': 'desk-drop', 'source_id': directory.name, 'reason': type(exc).__name__,
                           'retry': isinstance(exc, OSError)})
            continue
        found.append(Submission('desk-drop', directory.name, received, directory))
    return found


def save_desk_drop(entry: Submission, target: Path) -> list[dict]:
    """A locked file (Windows sharing violation) raises OSError: the drop is retried next scan."""
    directory = entry.location
    if directory is None or not regular_file(directory / 'ticket.md'):
        raise ValueError('ready desk drop needs a regular ticket.md')
    files = sorted(directory.iterdir(), key=lambda path: (path.name.casefold(), path.name))
    if any(not regular_file(path) for path in files):
        raise ValueError('ready desk drop may contain regular files only')
    shutil.copyfile(directory / 'ticket.md', target / 'ticket.md')
    return [save_attachment(target, i, path.read_bytes(), path.name)
            for i, path in enumerate((p for p in files if p.name != 'ticket.md'), 1)]


SENDER_RECORDS = 'sender-records'


def authored_message_digest(raw: bytes) -> str | None:
    """Identify the same stored input across SMTP deliveries without trusting its authorship.

    Only transport trace headers may differ. All other headers and the exact body/attachments count,
    so reusing a Message-ID for changed content never qualifies as an exact replay.
    """
    header, separator, body = raw.replace(b'\r\n', b'\n').partition(b'\n\n')
    if not separator or len(header) > 262144:
        return None
    kept = []
    omit = None
    for line in header.split(b'\n'):
        if line.startswith((b' ', b'\t')):
            if omit is None:
                return None
        else:
            name, colon, _ = line.partition(b':')
            if not colon or not re.fullmatch(rb'[!-9;-~]+', name):
                return None
            omit = name.lower() in (b'received', b'return-path', b'delivered-to', b'x-original-to')
        if not omit:
            kept.append(line)
    if not kept:
        return None
    return hashlib.sha256(b'\n'.join(kept) + separator + body).hexdigest()


def _single_address(message, name: str):
    """The bare addr-spec, as written, when the header appears once with exactly one address."""
    try:
        headers = message.get_all(name) or []
        if len(headers) != 1:
            return None
        addresses = headers[0].addresses
        if len(addresses) != 1 or not addresses[0].addr_spec or '@' not in addresses[0].addr_spec:
            return None
        return addresses[0].addr_spec
    except (AttributeError, IndexError, TypeError, ValueError):
        return None


SENDER_POLICY = Path('owner') / 'sender-policy.json'
# Letters a reader takes for others. Compared only to spot a lookalike, never to grant "internal".
# Escaped so a reader can see them: Cyrillic, Greek and Latin lookalikes, then digits and a bar.
CONFUSABLE = str.maketrans({
    '\u0430': 'a', '\u0435': 'e', '\u043e': 'o', '\u0440': 'p', '\u0441': 'c', '\u0443': 'y',
    '\u0445': 'x', '\u0456': 'i', '\u0458': 'j', '\u0455': 's', '\u0501': 'd', '\u04bb': 'h',
    '\u04cf': 'l', '\u0261': 'g', '\u03bf': 'o', '\u03b1': 'a', '\u03bd': 'v', '\u03b9': 'i',
    '\u03ba': 'k', '\u03c4': 't', '\u03c1': 'p', '\u03b5': 'e', '\u0131': 'i',
    '0': 'o', '1': 'l', '|': 'l'})


def _exact_domain(address: str | None) -> str | None:
    """The domain for exact comparison: ASCII only, so no Unicode case mapping can make a match."""
    if not address:
        return None
    domain = address.rpartition('@')[2].rstrip('.')
    return domain.lower() if domain.isascii() and domain else None


def _skeleton(domain: str) -> str:
    import unicodedata
    labels = []
    for label in unicodedata.normalize('NFKC', domain).lower().rstrip('.').split('.'):
        if label.startswith('xn--'):
            try:
                label = label.encode('ascii').decode('idna')
            except UnicodeError:
                pass
        labels.append(label)
    text = '.'.join(labels).translate(CONFUSABLE)
    return text.replace('rn', 'm').replace('vv', 'w')


def _distance(a: str, b: str) -> int:
    """Edit distance counting an adjacent swap as one edit (optimal string alignment)."""
    rows = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            cost = min(rows[-1][j] + 1, row[j - 1] + 1, rows[-1][j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, rows[-2][j - 2] + 1)
            row.append(cost)
        rows.append(row)
    return rows[-1][-1]


def load_sender_policy(root: Path) -> tuple[dict | None, str | None]:
    """The owner's internal and known external domains, or (None, problem). Absent means all unknown.

    The older key known_outside_domains is read too and joins known_external_domains.
    """
    path = root / SENDER_POLICY
    if not path.exists() and not is_redirected(path):
        return None, None
    try:
        if is_redirected(path.parent) or not regular_file(path):
            raise ValueError
        data = json.loads(path.read_bytes())
        policy = {}
        for key, names in (('internal_domains', ('internal_domains',)),
                           ('known_external_domains', ('known_external_domains', 'known_outside_domains'))):
            domains = set()
            for name in names:
                values = data.get(name, [])
                if not isinstance(values, list):
                    raise ValueError
                domains |= {_exact_domain('@' + value) if isinstance(value, str) else None for value in values}
            if None in domains:
                raise ValueError
            policy[key] = frozenset(domains)
        return policy, None
    except (OSError, ValueError, AttributeError):
        return None, f'{SENDER_POLICY.as_posix()} is unreadable; every sender is recorded as unknown'


def classify_sender(sender: str | None, reply_to: str | None, has_reply_to: bool,
                    policy: dict | None) -> tuple[str, dict | None]:
    """(sender_kind, domain_mismatch). sender_kind is internal, known_external or unknown.

    Internal and known_external need exact domain equality. A lookalike of an internal domain, and
    an internal From whose Reply-To points outside (or cannot be read), are unknown with the
    mismatch recorded; the From stays the recorded sender either way.
    """
    if policy is None or not sender:
        return 'unknown', None
    internal = policy['internal_domains']
    domain = _exact_domain(sender)
    if domain in internal:
        if has_reply_to and _exact_domain(reply_to) not in internal:
            outside = reply_to.rpartition('@')[2].lower() if reply_to else 'unreadable Reply-To'
            return 'unknown', {'reply_to_outside': outside}
        return 'internal', None
    if domain in policy['known_external_domains']:
        return 'known_external', None
    raw = sender.rpartition('@')[2]
    if len(raw) > 255:  # longer than any real domain: unknown, and no quadratic edit-distance work
        return 'unknown', None
    shape = _skeleton(raw)
    for own in sorted(internal):  # a near spelling, a homoglyph, or the real name used as a prefix
        own_shape = _skeleton(own)
        if _distance(shape, own_shape) <= 2 or shape.startswith(own_shape + '.'):
            return 'unknown', {'lookalike_of': own}
    return 'unknown', None


def _single_text(message, name: str):
    try:
        headers = message.get_all(name) or []
        return str(headers[0]) if len(headers) == 1 else None
    except (TypeError, ValueError):
        return None


def sender_record(raw: bytes, number: str, source_id: str, sender_policy: dict | None = None) -> dict:
    """Model-free sender facts from the captured headers; the reply helper matches on these.

    sender_kind and domain_mismatch were added to v1 without a schema bump: readers ignore extra keys.
    """
    from email import policy
    from email.parser import BytesParser
    message = BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)
    sender, reply_to = _single_address(message, 'From'), _single_address(message, 'Reply-To')
    try:
        has_reply_to = bool(message.get_all('Reply-To'))
    except (TypeError, ValueError):
        has_reply_to = True
    kind, mismatch = classify_sender(sender, reply_to, has_reply_to, sender_policy)
    return {'schema': 'ethos.sender-record.v1', 'number': number,
            'from': sender.lower() if sender else None, 'message_id': _single_text(message, 'Message-ID'),
            'subject': _single_text(message, 'Subject'), 'reply_to': reply_to.lower() if reply_to else None,
            'source': 'mailpit', 'source_id': source_id, 'sender_kind': kind, 'domain_mismatch': mismatch}


ARCHIVES = ('originals', 'no-work')


def publish_sender_record(root: Path, record: dict, *, capture: bool = False) -> Path:
    """Create-only. A leftover from an interrupted capture of the same number is set aside first."""
    folder = local_directory(root / SENDER_RECORDS, create=True)
    if capture:
        folder = local_directory(folder / 'captures', create=True)
    path = folder / f"{record['number']}.json"
    if path.exists() or is_redirected(path):
        published = any((root / parent / record['number']).exists() for parent in ('inbox', *ARCHIVES))
        if published or is_redirected(path):
            raise ValueError(f"sender record already exists for item {record['number']}")
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        label = 'capture' if capture else 'sender'
        aside = local_directory(root / QUARANTINE, create=True) / f"{label}-{record['number']}-{stamp}.json"
        path.rename(aside)
    write_json(path, record)
    return path


def numbered_items(folder: Path) -> list[Path]:
    return sorted((p for p in folder.iterdir() if re.fullmatch(r'[0-9]{6,}', p.name)
                   and not is_redirected(p) and p.is_dir()), key=lambda p: int(p.name))


def read_manifest(item: Path):
    """The item's source.json as a dict with its identity fields, or None if it is missing or invalid."""
    record = item / 'source.json'
    if not regular_file(record):
        return None
    try:
        data = json.loads(record.read_bytes())
    except (OSError, ValueError):
        return None
    if (not isinstance(data, dict) or not isinstance(data.get('source'), str)
            or not isinstance(data.get('source_id'), str)):
        return None
    return data


HIGH_WATER = '.inbox-high-water.json'


def highest_number(root: Path, *folders: Path) -> int:
    """The highest number ever used: live, archived, no-work, set aside, sender records or the mark."""
    seen = [int(item.name) for folder in folders for item in numbered_items(folder)]
    for folder, pattern in ((root / QUARANTINE, r'([0-9]{6,})-.*'), (root / QUARANTINE, r'sender-([0-9]{6,})-.*'),
                            (root / SENDER_RECORDS, r'([0-9]{6,})\.json')):
        if folder.is_dir():
            seen += [int(m.group(1)) for p in folder.iterdir() if (m := re.fullmatch(pattern, p.name))]
    mark = root / HIGH_WATER
    if mark.exists():
        try:
            value = json.loads(mark.read_bytes())['last']
            if not (isinstance(value, str) and re.fullmatch(r'[0-9]{6,}', value)):
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ValueError('inbox high-water mark is unreadable; refusing to number new items') from exc
        seen.append(int(value))
    return max(seen, default=0)


def quarantine(item: Path, root: Path) -> str:
    """Move a numbered inbox folder that is not a captured item aside; never delete it."""
    folder = local_directory(root / QUARANTINE, create=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    target = folder / f'{item.name}-{stamp}'
    item.rename(target)
    return f'{QUARANTINE}/{target.name}'


ARCHIVE_SETTLE_SECONDS = 4.0
SETTLE_ENV = 'ETHOS_ARCHIVE_SETTLE_SECONDS'  # test hook: suites that archive at once set it to 0


def archive_settle_seconds() -> float:
    """Read at call time, so a test (or the subprocess it starts) can set it; a bad value keeps 4 s."""
    try:
        value = float(os.environ.get(SETTLE_ENV, ARCHIVE_SETTLE_SECONDS))
    except ValueError:
        return ARCHIVE_SETTLE_SECONDS
    return value if value >= 0 else ARCHIVE_SETTLE_SECONDS


FUTURE_MTIME_TOLERANCE = 1.0


def newest_write_age(folder: Path) -> float:
    """Seconds since the newest file under folder was last written (never negative).

    A file dated more than FUTURE_MTIME_TOLERANCE s ahead of this clock (copied with its time, or written
    by a skewed clock) says nothing about a write in progress and would hold the item until the clock
    caught up: it is left out, settled-unknown. One just ahead counts as written now, so an item is held
    at most the settle time (plus the tolerance) past first sight. inf when no file counts.
    """
    now, newest = time.time(), None
    for parent, _, names in os.walk(folder, followlinks=False):
        for name in names:
            mtime = os.lstat(os.path.join(parent, name)).st_mtime
            if mtime > now + FUTURE_MTIME_TOLERANCE:
                continue
            newest = mtime if newest is None or mtime > newest else newest
    return float('inf') if newest is None else max(0.0, now - newest)


STALE_TEMP_SECONDS = 60.0  # a Hermes temp file unchanged this long in a complete order's folder was left by a crash
TEMPS_SEEN = '.inbox-temps-seen.json'  # the watcher's observations of temp files: size, mtime, first seen


def _load_temps_seen(root: Path) -> dict:
    try:
        data = json.loads((root / TEMPS_SEEN).read_bytes())
        seen = data.get('seen') if isinstance(data, dict) else None
        return {key: row for key, row in (seen or {}).items() if isinstance(row, dict)
                and isinstance(row.get('sig'), list) and type(row.get('first')) in (int, float)
                and type(row.get('scans')) is int}
    except (OSError, ValueError, AttributeError):
        return {}  # unreadable: every temp file is first seen again, so nothing is moved early


def set_aside_stale_temps(root: Path, number: str, files: list, now: float | None = None) -> list[dict]:
    """Move crash-orphaned Hermes temp files out of work-orders/N, judged by observation, not by their date.

    Only for a complete order, whose writer has finished. A temp file that never goes would keep the item
    unarchived for good, and every later item waits behind it (PUB-01). Its size and modification time are
    recorded at first sight (TEMPS_SEEN); it is stale only when a later scan finds it unchanged at least
    STALE_TEMP_SECONDS after that first sight. Its own date is never trusted: a file copied with an old time,
    or dated in the future by a skewed clock, waits the same minute as any other. It is moved, never deleted,
    to QUARANTINE/N/<name>.<stamp>; the archive manifest lists it (complete_orders) and the held record shows
    it (write_held). A temp file that changes starts its minute again.
    """
    now = time.time() if now is None else now
    temps = [row for row in files if Path(row['path']).name.startswith(publication.PENDING_WRITE)]
    if not temps:
        return []
    seen = _load_temps_seen(root)
    aside = []
    for row in temps:
        name, key = Path(row['path']).name, row['path']
        path = root / row['path']
        try:
            info = os.lstat(path)
        except OSError:
            seen.pop(key, None)
            continue
        sig = [info.st_size, info.st_mtime_ns]
        mark = seen.get(key)
        if mark is None or mark['sig'] != sig or now < mark['first']:  # new, changed, or the clock went back
            seen[key] = {'sig': sig, 'first': now, 'scans': 1}
            continue
        mark['scans'] += 1
        unchanged = now - mark['first']
        if unchanged < STALE_TEMP_SECONDS or mark['scans'] < 2:
            continue
        try:
            folder = local_directory(root / QUARANTINE / number, create=True)
            stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
            target = folder / f'{name}.{stamp}'
            path.rename(target)
        except (OSError, ValueError):  # left in place: the item stays visibly held, retried next scan
            continue
        seen.pop(key, None)
        aside.append({'number': number, 'kind': 'stale-temp', 'at': now,
                      'reason': f'write-in-progress file {row["path"]} stayed unchanged for {int(unchanged)} s in a '
                                'complete order (left by a crash); moved aside, not deleted',
                      'moved_to': f'{QUARANTINE}/{number}/{target.name}'})
    seen = {key: mark for key, mark in seen.items() if (root / key).exists()}
    try:
        write_json(root / TEMPS_SEEN, {'schema': 'ethos.inbox-temps-seen.v1', 'seen': seen}, replace=True)
    except (OSError, ValueError):
        pass  # unrecorded: the next scan sees the files for the first time again (later, never earlier)
    return aside


def set_aside_record(root: Path, number: str) -> list[str]:
    """Temp files set aside from work-orders/N (QUARANTINE/N/.hermes-tmp.*), for the archive manifest."""
    folder = root / QUARANTINE / number
    if is_redirected(folder) or not folder.is_dir():
        return []
    return sorted(f'{QUARANTINE}/{number}/{p.name}' for p in folder.iterdir()
                  if p.name.startswith(publication.PENDING_WRITE))


def complete_orders(inbox: Path, orders: Path, originals: Path, no_work: Path, aside: list | None = None):
    """Archive items whose order is complete and was written after the item was captured.

    An order whose header reads "Work requested: No" sends the item to no-work/ instead of
    originals/; any other complete order (Yes, or a header the monitor will flag) goes to originals/.
    A move that fails (a file held open) is reported under held and retried next scan.
    The package is sealed only once its newest file is ARCHIVE_SETTLE_SECONDS old: Intake writes
    the slip and the order in one turn, and the order can land before the slip's temp file exists
    (2026-11-30: order 000030 0.32 s ahead of it), so a temp-file check alone can seal too early.
    A temp file seen unchanged for STALE_TEMP_SECONDS is a crash leftover: it is moved aside
    (set_aside_stale_temps, listed in ASIDE when given) and the package is sealed without it; the manifest
    names it under set_aside.
    """
    settle = archive_settle_seconds()
    moved, no_work_moved, held = [], [], []
    for item in numbered_items(inbox):
        order = orders / item.name / 'order.md'
        try:
            if not has_complete_order(order):
                continue
            if order_predates_capture(order, item / 'source.json'):
                held.append({'number': item.name, 'reason': 'order was written before the item was captured'})
                continue
            answer, _ = order_header(order, item.name)
            if any((folder / item.name).exists() or is_redirected(folder / item.name)
                   for folder in (originals, no_work)):
                held.append({'number': item.name, 'reason': 'archive already exists for this item'})
                continue
            # ECH-6: record the published package (order.md and every attachment, path and SHA-256)
            # inside the item, so it moves with it into originals/ or no-work/, where Intake cannot write.
            try:
                record = publication.package_record(orders.parent, item.name)
            except ValueError:
                held.append({'number': item.name, 'reason': 'work-order package has a linked, redirected or '
                                                            'non-regular entry; not archived'})
                continue
            unsettled = publication.package_unsettled(record['files'])
            if unsettled:
                moved_aside = set_aside_stale_temps(orders.parent, item.name, record['files'])
                if moved_aside:
                    if aside is not None:
                        aside.extend(moved_aside)
                    try:
                        record = publication.package_record(orders.parent, item.name)
                    except ValueError:
                        held.append({'number': item.name, 'reason': 'work-order package changed while a stale '
                                                                    'temp file was moved aside; retried'})
                        continue
                    unsettled = publication.package_unsettled(record['files'])
            if unsettled:  # not a hold: retried every scan, archived once the temp file is gone
                held.append({'number': item.name, 'reason': f'{unsettled}; not archived yet'})
                continue
            if settle and newest_write_age(orders / item.name) < settle:  # not a hold: retried every scan
                held.append({'number': item.name, 'reason': 'work-order folder was written in the last '
                                                            f'{settle:g} s; archived once it settles'})
                continue
            set_aside = set_aside_record(orders.parent, item.name)
            if set_aside:  # durable: the archive itself says which crash-left files were moved where
                record = dict(record, set_aside=set_aside)
            write_json(item / publication.MANIFEST, record, replace=True)
            item.rename((no_work if answer == 'no' else originals) / item.name)
        except OSError as exc:
            held.append({'number': item.name, 'reason': f'archive move failed ({type(exc).__name__}); retried'})
            continue
        (no_work_moved if answer == 'no' else moved).append(item.name)
    return moved, no_work_moved, held


def write_intake_page(root: Path, number: str, folder: Path, capture_facts: dict | None = None) -> str | None:
    """The model-free Intake page (intake_step.py) written into the item's staging folder; None when written,
    else the reason there is no page.

    Written at capture, before the item is visible, so Intake never sees an item without its page or a
    half-written one, and nothing else writes inbox/N afterwards: the page is part of the captured item,
    archived with it. The run switch is left off the page (it would be stale); Intake reads it itself.
    This runs under the scan lock, so the build is time-boxed (intake_step.build_in_time): an item too large
    or too slow to gather gets no page. Any failure leaves no page and never stops the capture: Intake then
    reads the item's files, and the watcher's held record names the item so the monitor shows it.
    """
    try:
        import intake_step
        page, summary = intake_step.build_in_time(root, number, folder=folder, run_switch=False)
        if capture_facts is not None and summary.get('source_reply_veto'):
            capture_facts['source_reply_veto'] = summary['source_reply_veto']
        intake_step.write_page(root, number, page, folder=folder)
        return None
    except Exception as exc:  # noqa: BLE001 - a page is an aid; the item must still be captured
        for leftover in folder.glob('.intake-page-*'):
            leftover.unlink(missing_ok=True)
        return clean_reason(f'{type(exc).__name__}: {exc}')


# Control, line-separator, bidi and zero-width characters in a reason (it can carry the page builder's stderr):
# folded to one space before the reason reaches the held record or the monitor's attention text.
REASON_NOISE = re.compile('[\x00-\x1f\x7f-\x9f\u2028\u2029\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]+')
REASON_LIMIT = 300


def clean_reason(text) -> str:
    return ' '.join(REASON_NOISE.sub(' ', str(text)).split())[:REASON_LIMIT]


SCAN_LOCK_TIMEOUT = 15
# No new capture starts once this long has passed since the first capture of a scan (each capture can take up
# to intake_step.HARD_SECONDS), or once the watcher is asked to stop; the rest is captured next pass, in the
# same order. The clock starts at the first capture, so slow steps before it never starve capture, and the
# usual worst case (10 s + one slow capture) stays near the SCAN_LOCK_TIMEOUT other lock users wait.
SCAN_CAPTURE_SECONDS = 10


def scan(root: Path, mail: Mailpit | None) -> dict:
    with serialized(root, '.inbox-lock.sqlite', SCAN_LOCK_TIMEOUT):
        names = ('inbox', 'originals', 'no-work', 'work-orders', 'review-pile', 'desk-drop', 'output',
                 '.inbox-staging')
        inbox, originals, no_work, orders, _, drop, _, staging = (
            local_directory(root / name, create=True) for name in names)
        # Numbers are never reused, even for a folder that is set aside below.
        counter = highest_number(root, inbox, originals, no_work)
        quarantined, skipped = [], []
        for item in numbered_items(inbox):
            if read_manifest(item) is None:  # not published by this spool: set aside, keep scanning
                try:
                    quarantined.append({'number': item.name, 'reason': 'no valid source.json',
                                        'moved_to': quarantine(item, root)})
                except OSError as exc:
                    skipped.append({'number': item.name, 'reason': f'could not set aside ({type(exc).__name__})'})
        moved, no_work_moved, held = complete_orders(inbox, orders, originals, no_work, quarantined)
        known = set()
        for item in numbered_items(inbox) + numbered_items(originals) + numbered_items(no_work):
            data = read_manifest(item)
            if data is None:
                if item.parent != inbox:
                    skipped.append({'number': item.name, 'reason': 'archived item has no valid source.json'})
                continue
            known.add((data['source'], data['source_id']))
        failed, mail_error = [], None
        policy, policy_error = load_sender_policy(root) if mail else (None, None)
        submissions = desk_drops(drop, failed)
        if mail:
            try:
                submissions += list(mail.list_messages(failed))
            except (OSError, ValueError, OverflowError, KeyError, TypeError, http.client.HTTPException) as exc:
                mail_error = f'Mailpit list unavailable ({type(exc).__name__}); desk drops still scanned'
        saved, no_page, no_page_reasons = [], [], []
        mail_down, deferred, stopped = False, 0, False
        started = time.monotonic()  # capture clock: the first entry always gets its turn
        for entry in sorted(submissions, key=lambda row: (row.received, row.kind, row.source_id)):
            identity = (entry.kind, entry.source_id)
            if identity in known or (mail_down and entry.kind == 'mailpit'):
                continue
            if deferred or (root / STOP_MARKER).exists() or time.monotonic() - started >= SCAN_CAPTURE_SECONDS:
                # Not captured this pass: every later entry waits too, so numbers keep the arrival order.
                stopped = stopped or (not deferred and (root / STOP_MARKER).exists())
                deferred += 1
                continue
            number = f'{counter + 1:06d}'
            scratch = None
            try:
                scratch = Path(tempfile.mkdtemp(prefix='capture-', dir=staging))
                try:
                    attachments = mail.save(entry, scratch) if entry.kind == 'mailpit' else save_desk_drop(entry, scratch)
                except (ValueError, KeyError, TypeError, http.client.HTTPException) as exc:
                    failed.append({'source': entry.kind, 'source_id': entry.source_id,
                                   'reason': type(exc).__name__})
                    continue
                except OSError as exc:  # transient: retried next scan; later mail waits to keep its order
                    failed.append({'source': entry.kind, 'source_id': entry.source_id,
                                   'reason': type(exc).__name__, 'retry': True})
                    mail_down = mail_down or entry.kind == 'mailpit'
                    continue
                manifest = {'number': number, 'source': entry.kind, 'source_id': entry.source_id,
                            'received_utc': entry.received.isoformat(), 'attachments': attachments}
                record, digest = None, None
                if entry.kind == 'mailpit':
                    raw = (scratch / 'message.eml').read_bytes()
                    digest = authored_message_digest(raw)
                    record = sender_record(raw, number, entry.source_id, policy)
                    manifest['sender_kind'] = record['sender_kind']
                    if record['domain_mismatch']:
                        manifest['domain_mismatch'] = record['domain_mismatch']
                review = [f"{row['file']}: {row['review']}" for row in attachments if row.get('review')]
                if review:
                    manifest['needs_human_review'] = review
                write_json(scratch / 'source.json', manifest)
                write_json(root / HIGH_WATER, {'last': number}, replace=True)  # before the number is visible
                counter = int(number)  # spent even if publishing fails below
                captured = {'schema': 'ethos.capture-record.v1', 'number': number, 'source': entry.kind,
                            'source_id': entry.source_id, 'received_utc': manifest['received_utc']}
                if entry.kind == 'mailpit':
                    captured['message_content_sha256'] = digest
                published, capture_record = None, None
                capture_facts = {}
                try:
                    published = publish_sender_record(root, record) if record else None
                    capture_record = publish_sender_record(root, captured, capture=True)
                    page_problem = write_intake_page(root, number, scratch, capture_facts)
                    if published is not None and (capture_facts or page_problem):
                        # The sender record starts with the headers needed to build the page. Complete its
                        # one-way restriction atomically under the capture lock, before Intake sees this item.
                        record['source_reply_veto'] = capture_facts.get('source_reply_veto', 'unverified-body')
                        write_json(published, record, replace=True)
                    scratch.rename(inbox / number)
                except (OSError, ValueError):
                    if published is not None:
                        published.unlink(missing_ok=True)
                    if capture_record is not None:
                        capture_record.unlink(missing_ok=True)
                    raise
                if page_problem:  # only for an item that is now visible; kept at once, so no later fault loses it
                    no_page.append(number)
                    no_page_reasons.append({'number': number, 'reason': page_problem})
                    note_no_page(root, number, page_problem)
            except (OSError, ValueError, KeyError, TypeError) as exc:  # this entry only; retried next scan
                failed.append({'source': entry.kind, 'source_id': entry.source_id,
                               'reason': f'could not publish ({type(exc).__name__})', 'retry': True})
                mail_down = mail_down or entry.kind == 'mailpit'  # later mail waits, as above
                continue
            finally:
                if scratch is not None and scratch.exists():
                    shutil.rmtree(scratch, ignore_errors=True)
            known.add(identity)
            saved.append(number)
        result = {'saved': saved, 'archived': moved, 'failed': failed,
                  'waiting': [p.name for p in numbered_items(inbox)]}
        for key, value in (('no_work', no_work_moved), ('held', held), ('quarantined', quarantined),
                           ('skipped', skipped), ('mail_error', mail_error), ('sender_policy_error', policy_error),
                           ('no_intake_page', no_page)):
            if value:
                result[key] = value
        if no_page_reasons:
            result['no_intake_page_reasons'] = no_page_reasons
        if deferred:
            result['capture_deferred'] = {'items': deferred, 'reason': 'stop requested' if stopped else
                                          f'capture time for one scan ({SCAN_CAPTURE_SECONDS} s) used; '
                                          'captured next pass in the same order'}
        return result


STOP_MARKER = '.inbox-stop'
QUARANTINE = '.inbox-quarantine'
WATCH_RECORD = '.inbox-watch.json'
WATCH_GUARD = '.inbox-watch.sqlite'  # OS-released lock held for the watcher's lifetime; keep the file


def read_record(root: Path):
    record = root / WATCH_RECORD
    if not regular_file(record):
        return None
    try:
        data = json.loads(record.read_bytes())
    except (OSError, ValueError):
        return {'unreadable': True}
    return data if isinstance(data, dict) else {'unreadable': True}


def legacy_watcher_alive(record) -> bool:
    """A pre-upgrade watcher held no lock: count it live only if its PID is a running Python."""
    pid = record.get('pid') if isinstance(record, dict) else None
    if not isinstance(record, dict) or record.get('guarded') is True or type(pid) is not int or pid <= 0:
        return False
    import csv
    import subprocess
    try:
        out = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/FO', 'CSV', '/NH'],
                             capture_output=True, text=True, timeout=5, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return True  # cannot tell: do not start a second watcher beside it
    return any(len(row) > 1 and row[1] == str(pid) and row[0].casefold().startswith('python')
               for row in csv.reader(out.splitlines()))


def watcher_state(root: Path) -> dict:
    record = read_record(root)
    live = lock_held(root / WATCH_GUARD) or legacy_watcher_alive(record)
    return {'watcher': record, 'live': live, 'stale': record is not None and not live}


def clear_stale(root: Path) -> bool:
    """Remove a watcher record no live watcher owns (an unclean exit left it behind)."""
    state = watcher_state(root)
    if not state['stale']:
        return False
    (root / WATCH_RECORD).unlink(missing_ok=True)
    return True


def request_stop(root: Path, timeout: float = 15.0) -> int:
    """Request a durable process pause, even while the watcher is between retries."""
    flag = root / STOP_MARKER
    if is_redirected(flag):
        raise ValueError('invalid inbox stop marker')
    flag.touch()
    state = watcher_state(root)
    if state['watcher'] is None and not state['live']:
        print(json.dumps({'stopped': True, 'detail': 'no watcher recorded'}))
        return 0
    if not state['live']:
        clear_stale(root)
        print(json.dumps({'stopped': True, 'detail': 'stale watcher record cleared', 'watcher': state['watcher']}))
        return 0
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not watcher_state(root)['live']:
            (root / WATCH_RECORD).unlink(missing_ok=True)
            print(json.dumps({'stopped': True}))
            return 0
        time.sleep(0.5)
    print(json.dumps({'stopped': False, 'detail': 'watcher still running; recheck status',
                      'watcher': read_record(root)}))
    return 5


def bind_legacy(root: Path, number: str) -> dict:
    """Operator convention for a pre-ECH-6 archive: record the bytes now in work-orders/N as its package.

    The monitor and the Worker's admission hold an archive without a manifest as "unbound (no
    manifest, legacy)". Binding writes the manifest from the current bytes and never replaces an
    existing one. It is not an attributable owner acceptance and not a security boundary: whoever
    runs it is not recorded, and any full-access role (Worker, Director, Continuity) can run it, or
    delete a manifest and run it, without being detected.
    """
    if not publication.NUMBER.fullmatch(number or ''):
        raise ValueError('bind needs an item number such as 000001')
    with serialized(root, '.inbox-lock.sqlite', SCAN_LOCK_TIMEOUT):
        archive = local_directory(root / 'originals' / number)
        manifest = archive / publication.MANIFEST
        if manifest.exists() or is_redirected(manifest):
            raise ValueError(f'originals/{number} already has a manifest; nothing bound')
        record = publication.package_record(root, number)
        unsettled = publication.package_unsettled(record['files'])
        if unsettled:
            raise ValueError(f'{unsettled}; nothing bound')
        scratch = archive / f'.{publication.MANIFEST}.{os.getpid()}.tmp'
        try:
            write_json(scratch, record)
            os.link(scratch, manifest)  # complete file appears at once; fails if a manifest appeared
        finally:
            scratch.unlink(missing_ok=True)
    status, evidence = publication.check_package(root, number, archive)
    return {'bound': number, **evidence} if status == 'bound' else {'bound': number, 'check': evidence}


def rebind(root: Path, number: str) -> dict:
    """Operator step, never automatic: reseal an archive held only because its package differs.

    For a package sealed too early (2026-11-30: a slip that landed after its order was sealed). The
    old manifest is moved aside in the same archive folder under a new name, never overwritten or
    deleted, and a fresh manifest is written from the bytes now in work-orders/N. Refused unless the
    item is held for HOLD_CHANGED, the order is complete, and no write is in progress. Like bind, it is
    not an owner acceptance: the operator reads both digests and the changed paths before relying on it.
    """
    import hashlib
    if not publication.NUMBER.fullmatch(number or ''):
        raise ValueError('rebind needs an item number such as 000001')
    with serialized(root, '.inbox-lock.sqlite', SCAN_LOCK_TIMEOUT):
        archive = local_directory(root / 'originals' / number)
        status, detail = publication.check_package(root, number, archive)
        if status != 'held' or not str(detail).startswith(publication.HOLD_CHANGED):
            raise ValueError(f'originals/{number} is not held for a changed package ({status}); nothing rebound')
        if not has_complete_order(root / 'work-orders' / number / 'order.md'):
            raise ValueError(f'work-orders/{number}/order.md is missing or not complete; nothing rebound')
        record = publication.package_record(root, number)
        unsettled = publication.package_unsettled(record['files'])
        if unsettled:
            raise ValueError(f'{unsettled}; nothing rebound')
        settle = archive_settle_seconds()
        if settle and newest_write_age(root / 'work-orders' / number) < settle:
            raise ValueError(f'work-orders/{number} was written in the last {settle:g} s; nothing rebound')
        manifest = archive / publication.MANIFEST
        old_bytes = manifest.read_bytes()
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        aside = archive / f'{publication.MANIFEST}.replaced-{stamp}'
        os.link(manifest, aside)  # fails if the name exists: nothing is overwritten
        manifest.unlink()  # the old bytes stay under the aside name
        scratch = archive / f'.{publication.MANIFEST}.{os.getpid()}.tmp'
        try:
            write_json(scratch, record)
            os.link(scratch, manifest)
        except OSError:
            if not manifest.exists():
                manifest.write_bytes(old_bytes)  # put the old manifest back; the hold stays visible
            raise
        finally:
            scratch.unlink(missing_ok=True)
    new_status, evidence = publication.check_package(root, number, archive)
    return {'rebound': number, 'previous_manifest': f'originals/{number}/{aside.name}',
            'previous_sha256': hashlib.sha256(old_bytes).hexdigest(), 'changed': detail,
            **(evidence if new_status == 'bound' else {'check': evidence})}


HELD_RECORD = '.inbox-held.json'  # the watcher's current held list; the monitor reads it for attention


SET_ASIDE_KEPT = 50  # the newest set-aside rows the held record keeps (the archive manifests keep them all)


def note_no_page(root: Path, number: str, reason: str, now: float | None = None) -> bool:
    """Add one item captured without its Intake page to the held record's `no_intake_page` list at once (the
    scan holds its lock), so the monitor shows it even if a later item in the same scan fails. The record's
    `updated` time is the watcher's and is left as it was. Best effort and never raises: an unreadable record
    (other than a missing one) is retried once and then left untouched, never replaced; the watcher's
    write_held adds the row from the scan result as well. Returns whether the row was written."""
    try:
        now = time.time() if now is None else now
        record = None
        for attempt in (1, 2):
            try:
                record = json.loads((root / HELD_RECORD).read_bytes())
            except FileNotFoundError:
                record = {}
            except (OSError, ValueError):
                if attempt == 1:
                    time.sleep(0.05)
                    continue
                return False
            break
        if not isinstance(record, dict):
            return False
        record.setdefault('schema', 'ethos.inbox-held.v1')
        record.setdefault('held', [])
        rows = record.get('no_intake_page')
        rows = [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
        rows = [row for row in rows if row.get('number') != number]
        record['no_intake_page'] = (rows + [{'number': number, 'reason': clean_reason(reason), 'at': now}]
                                    )[-SET_ASIDE_KEPT:]
        write_json(root / HELD_RECORD, record, replace=True)
        return True
    except Exception:  # noqa: BLE001 - the item is already published; this note must never undo that
        return False


def write_held(root: Path, held: list, now: float | None = None, set_aside: list | None = None,
               no_page: list | None = None) -> None:
    """Record what the archive is holding now, each with the time it was first seen held.

    The watcher's stdout is not watched by anyone; this file is what the monitor reads to show an
    item held long enough to stall every later item behind it (PUB-01). A number keeps its first
    `since` while it stays held, across watcher restarts too. Crash-left temp files moved aside
    (SET_ASIDE rows from set_aside_stale_temps) are added to a `set_aside` list kept across passes, so the
    monitor can show them. Items captured without their Intake page (NO_PAGE rows: number and reason) are
    kept the same way under `no_intake_page`, so a forced fallback to the raw files is visible.
    """
    now = time.time() if now is None else now
    try:
        previous_record = json.loads((root / HELD_RECORD).read_bytes())
        previous = previous_record.get('held') or []
        first = {row['number']: row['since'] for row in previous
                 if isinstance(row, dict) and isinstance(row.get('number'), str)
                 and type(row.get('since')) in (int, float)}
        kept = [row for row in previous_record.get('set_aside') or [] if isinstance(row, dict)]
        kept_pages = previous_record.get('no_intake_page')
        kept_pages = [row for row in kept_pages if isinstance(row, dict)] if isinstance(kept_pages, list) else []
    except (OSError, ValueError, AttributeError, TypeError):
        first, kept, kept_pages = {}, [], []
    rows = [{'number': row['number'], 'reason': row['reason'], 'since': first.get(row['number'], now)}
            for row in held]
    new = [{'number': row.get('number'), 'moved_to': row.get('moved_to'), 'reason': row.get('reason'),
            'at': row.get('at', now)} for row in set_aside or [] if isinstance(row, dict)]
    record = {'schema': 'ethos.inbox-held.v1', 'updated': now, 'held': rows}
    if kept or new:
        record['set_aside'] = (kept + new)[-SET_ASIDE_KEPT:]
    known_pages = {row.get('number') for row in kept_pages}  # note_no_page may have written it already
    new_pages = [{'number': row.get('number'), 'reason': clean_reason(row.get('reason')), 'at': row.get('at', now)}
                 for row in no_page or [] if isinstance(row, dict) and row.get('number') not in known_pages]
    if kept_pages or new_pages:
        record['no_intake_page'] = (kept_pages + new_pages)[-SET_ASIDE_KEPT:]
    write_json(root / HELD_RECORD, record, replace=True)


def monitor_stopped(root: Path) -> bool:
    directory = root / '.monitor'
    return (directory / 'stop.flag').exists() or not lock_held(directory / 'supervisor.sqlite')


def run_loop(root: Path, mail, action: str, *, supervised: bool = False) -> None:
    reported, last_error = None, None
    while True:
        if action == 'watch' and ((root / STOP_MARKER).exists() or (supervised and monitor_stopped(root))):
            print(json.dumps({'stopped': True}), flush=True)
            return
        try:
            result = scan(root, mail)
            standing = json.dumps([result.get(key) for key in ('failed', 'held', 'skipped', 'mail_error',
                                                              'sender_policy_error')])
            if (action == 'scan' or result['saved'] or result['archived'] or result.get('no_work')
                    or result.get('quarantined') or standing != reported):
                print(json.dumps(result), flush=True)  # a standing problem is reported once, not every 2 s
            reported = standing
            if action == 'watch':
                write_held(root, result.get('held') or [], set_aside=[
                    row for row in result.get('quarantined') or [] if row.get('kind') == 'stale-temp'],
                    no_page=result.get('no_intake_page_reasons'))
            last_error = None
        except SCAN_ERRORS as exc:  # e.g. the scan lock is busy: report it, try again next pass
            if action == 'scan':
                raise
            print(f'Inbox scan did not finish: {exc}', file=sys.stderr, flush=True)
        except Exception as exc:  # an unexpected fault must not end the watcher: log it, retry next pass
            if action == 'scan':
                raise
            import traceback
            error = f'{type(exc).__name__}: {exc}'
            if error != last_error:  # logged once while it repeats, not every 2 s
                print(f'Inbox scan failed unexpectedly; retrying: {error}', file=sys.stderr, flush=True)
                traceback.print_exc(file=sys.stderr)
            last_error = error
        if action == 'scan':
            return
        time.sleep(2)


def watch(root: Path, mail, args) -> int:
    """One watcher per desk, enforced by an OS lock; a record left by an unclean exit is replaced."""
    if legacy_watcher_alive(read_record(root)):
        print('Inbox watch refused: a pre-upgrade watcher is still running for this desk', file=sys.stderr)
        return 3
    try:
        with process_lock(root / WATCH_GUARD):
            stale = read_record(root)
            if args.supervised:
                if (root / STOP_MARKER).exists() or monitor_stopped(root):
                    return 0
            else:
                (root / STOP_MARKER).unlink(missing_ok=True)
            write_json(root / WATCH_RECORD, {'pid': os.getpid(), 'guarded': True, 'mailpit': args.mailpit,
                                             'mailbox': args.mailbox if args.mailpit else None,
                                             'started_utc': datetime.now(timezone.utc).isoformat()}, replace=True)
            if stale is not None:
                print(json.dumps({'replaced_stale_record': stale}), flush=True)
            try:
                run_loop(root, mail, 'watch', supervised=args.supervised)
            finally:
                if (read_record(root) or {}).get('pid') == os.getpid():
                    (root / WATCH_RECORD).unlink(missing_ok=True)
            return 0
    except LockBusy:
        print('Inbox watch refused: another watcher owns this desk', file=sys.stderr)
        return 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--mailpit')
    parser.add_argument('--mailbox', default='receiving@ourshop.test.invalid')
    parser.add_argument('--supervised', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('action', choices=('scan', 'watch', 'stop', 'resume', 'status', 'bind', 'rebind'))
    parser.add_argument('number', nargs='?', help='bind or rebind (operator steps, not owner attestations): '
                        'the legacy archive to bind, or the archive held for a changed package to reseal')
    args = parser.parse_args()
    try:
        mail = Mailpit(args.mailpit, args.mailbox) if args.mailpit else None
        root = local_directory(args.root.absolute())
        if args.action == 'bind':
            print(json.dumps(bind_legacy(root, args.number)))
            return
        if args.action == 'rebind':
            print(json.dumps(rebind(root, args.number)))
            return
        if args.action == 'stop':
            sys.exit(request_stop(root))
        if args.action == 'resume':
            if is_redirected(root / STOP_MARKER):
                raise ValueError('invalid inbox stop marker')
            (root / STOP_MARKER).unlink(missing_ok=True)
            print(json.dumps({'watcher_pause_cleared': True}))
            return
        if args.action == 'status':
            state = watcher_state(root)
            print(json.dumps(dict(state, stop_requested=(root / STOP_MARKER).exists())))
            return
        if args.action == 'watch':
            sys.exit(watch(root, mail, args))
        run_loop(root, mail, 'scan')
    except KeyboardInterrupt:
        return
    except SCAN_ERRORS as exc:
        parser.exit(1, f'Inbox {args.action} did not finish: {exc}\n')


if __name__ == '__main__':
    main()
