"""Model-free spool. It captures payload bytes, not instructions or decisions."""
import argparse
import http.client
import ipaddress
import json
import os
import re
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from local_files import has_complete_order, is_redirected, local_directory, regular_file, serialized, write_json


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

    def list_messages(self):
        seen = set()
        start = 0
        while True:
            path = '/api/v1/messages?' + urlencode({'limit': 50, 'start': start})
            page = json.loads(self.get(path))['messages']
            if not isinstance(page, list):
                raise ValueError('invalid Mailpit message page')
            if not page:
                return
            ids = [row['ID'] for row in page]
            if len(set(ids)) != len(ids) or set(ids) & seen:
                raise ValueError('Mailpit list changed during pagination; retry the scan')
            seen.update(ids)
            for row in page:
                if not any(address.get('Address', '').casefold() == self.mailbox
                           for address in (row.get('To') or [])):
                    continue
                row_id = row['ID']
                if not isinstance(row_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', row_id):
                    raise ValueError('invalid Mailpit message ID')
                created = datetime.fromisoformat(row['Created'])
                if created.tzinfo is None:
                    raise ValueError('Mailpit provided a timestamp with no timezone')
                yield Submission('mailpit', row_id, created.astimezone(timezone.utc))
            start += len(page)

    def save(self, entry: Submission, target: Path) -> list[dict]:
        route = '/api/v1/message/' + quote(entry.source_id, safe='')
        (target / 'message.eml').write_bytes(self.get(route + '/raw'))
        metadata = json.loads(self.get(route))
        result = []
        seen = set()
        for part in (metadata.get('Attachments') or []) + (metadata.get('Inline') or []):
            part_id = part['PartID']
            if (not isinstance(part_id, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+', part_id)
                    or part_id in ('.', '..')):
                raise ValueError('invalid Mailpit attachment ID')
            if part_id in seen:
                continue
            seen.add(part_id)
            data = self.get(route + '/part/' + quote(part_id, safe=''))
            original_name = part.get('FileName')
            saved = save_attachment(target, len(result) + 1, data, original_name)
            result.append({'file': saved, 'original_name': original_name,
                           'part_id': part_id, 'media_type': part.get('ContentType')})
        return result


def save_attachment(target: Path, index: int, data: bytes, original_name: str | None) -> str:
    (target / 'attachments').mkdir(exist_ok=True)
    suffix = Path(original_name or '').suffix.casefold()
    if suffix not in {'.csv', '.txt', '.md', '.json', '.pdf', '.xlsx', '.docx', '.png', '.jpg', '.jpeg'}:
        suffix = '.bin'
    name = f'attachments/{index:03d}{suffix}'
    (target / name).write_bytes(data)
    return name


def desk_drops(drop: Path):
    for directory in drop.glob('*.ready'):
        if not is_redirected(directory) and directory.is_dir():
            received = datetime.fromtimestamp(directory.stat().st_mtime, timezone.utc)
            yield Submission('desk-drop', directory.name, received, directory)


def save_desk_drop(entry: Submission, target: Path) -> list[dict]:
    directory = entry.location
    if directory is None or not regular_file(directory / 'ticket.md'):
        raise ValueError('ready desk drop needs a regular ticket.md')
    files = sorted(directory.iterdir(), key=lambda path: (path.name.casefold(), path.name))
    if any(not regular_file(path) for path in files):
        raise ValueError('ready desk drop may contain regular files only')
    shutil.copyfile(directory / 'ticket.md', target / 'ticket.md')
    return [{'file': save_attachment(target, i, path.read_bytes(), path.name), 'original_name': path.name}
            for i, path in enumerate((p for p in files if p.name != 'ticket.md'), 1)]


def numbered_items(folder: Path) -> list[Path]:
    return sorted((p for p in folder.iterdir() if re.fullmatch(r'[0-9]{6,}', p.name)
                   and not is_redirected(p) and p.is_dir()), key=lambda p: int(p.name))


def complete_orders(inbox: Path, orders: Path, originals: Path) -> list[str]:
    moved = []
    for item in numbered_items(inbox):
        order_dir = orders / item.name
        order = order_dir / 'order.md'
        destination = originals / item.name
        if has_complete_order(order):
            if destination.exists() or is_redirected(destination):
                raise ValueError(f'archive already exists for item {item.name}')
            item.rename(destination)
            moved.append(item.name)
    return moved


def scan(root: Path, mail: Mailpit | None) -> dict:
    with serialized(root, '.inbox-lock.sqlite'):
        names = ('inbox', 'originals', 'work-orders', 'review-pile', 'desk-drop', 'output', '.inbox-staging')
        inbox, originals, orders, _, drop, _, staging = (
            local_directory(root / name, create=True) for name in names)
        moved = complete_orders(inbox, orders, originals)
        existing = numbered_items(inbox) + numbered_items(originals)
        known = set()
        for item in existing:
            record = item / 'source.json'
            if not regular_file(record):
                raise ValueError(f'invalid source metadata for item {item.name}')
            data = json.loads(record.read_bytes())
            known.add((data['source'], data['source_id']))
        submissions = list(desk_drops(drop)) + (list(mail.list_messages()) if mail else [])
        counter = max((int(item.name) for item in existing), default=0)
        saved, failed = [], []
        for entry in sorted(submissions, key=lambda row: (row.received, row.kind, row.source_id)):
            identity = (entry.kind, entry.source_id)
            if identity in known:
                continue
            number = f'{counter + 1:06d}'
            scratch = Path(tempfile.mkdtemp(prefix='capture-', dir=staging))
            try:
                try:
                    attachments = mail.save(entry, scratch) if entry.kind == 'mailpit' else save_desk_drop(entry, scratch)
                except (ValueError, KeyError, http.client.HTTPException) as exc:
                    failed.append({'source': entry.kind, 'source_id': entry.source_id,
                                   'reason': type(exc).__name__})
                    continue
                write_json(scratch / 'source.json', {
                    'number': number, 'source': entry.kind, 'source_id': entry.source_id,
                    'received_utc': entry.received.isoformat(), 'attachments': attachments,
                })
                scratch.rename(inbox / number)
            finally:
                if scratch.exists():
                    shutil.rmtree(scratch)
            counter += 1
            known.add(identity)
            saved.append(number)
        return {'saved': saved, 'archived': moved, 'failed': failed,
                'waiting': [p.name for p in numbered_items(inbox)]}


STOP_MARKER = '.inbox-stop'
WATCH_RECORD = '.inbox-watch.json'


def request_stop(root: Path, timeout: float = 15.0) -> int:
    """Cooperative stop for a running watcher: leave a marker, wait for the watcher to clear it."""
    record = root / WATCH_RECORD
    if not regular_file(record):
        print(json.dumps({'stopped': True, 'detail': 'no watcher recorded'}))
        return 0
    (root / STOP_MARKER).write_text('stop requested\n', encoding='utf-8')
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not record.exists():
            print(json.dumps({'stopped': True}))
            return 0
        time.sleep(0.5)
    print(json.dumps({'stopped': False, 'detail': 'watcher still recorded; recheck status',
                      'watcher': json.loads(record.read_bytes())}))
    return 5


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--mailpit')
    parser.add_argument('--mailbox', default='receiving@ourshop.test.invalid')
    parser.add_argument('action', choices=('scan', 'watch', 'stop', 'status'))
    args = parser.parse_args()
    try:
        mail = Mailpit(args.mailpit, args.mailbox) if args.mailpit else None
        root = local_directory(args.root.absolute())
        if args.action == 'stop':
            sys.exit(request_stop(root))
        if args.action == 'status':
            record = root / WATCH_RECORD
            print(json.dumps({'watcher': json.loads(record.read_bytes()) if regular_file(record) else None,
                              'stop_requested': (root / STOP_MARKER).exists()}))
            return
        if args.action == 'watch':
            (root / STOP_MARKER).unlink(missing_ok=True)
            write_json(root / WATCH_RECORD, {'pid': os.getpid(), 'mailpit': args.mailpit,
                                             'mailbox': args.mailbox if args.mailpit else None,
                                             'started_utc': datetime.now(timezone.utc).isoformat()})
        while True:
            if args.action == 'watch' and (root / STOP_MARKER).exists():
                (root / STOP_MARKER).unlink(missing_ok=True)
                (root / WATCH_RECORD).unlink(missing_ok=True)
                print(json.dumps({'stopped': True}), flush=True)
                return
            try:
                result = scan(root, mail)
                if args.action == 'scan' or result['saved'] or result['archived'] or result['failed']:
                    print(json.dumps(result), flush=True)
            except (OSError, ValueError, KeyError, http.client.HTTPException) as exc:
                if args.action == 'scan':
                    raise
                print(f'Inbox scan did not finish: {exc}', file=sys.stderr, flush=True)
            if args.action == 'scan':
                return
            time.sleep(2)
    except KeyboardInterrupt:
        return
    except (OSError, ValueError, KeyError, http.client.HTTPException) as exc:
        parser.exit(1, f'Inbox scan did not finish: {exc}\n')


if __name__ == '__main__':
    main()
