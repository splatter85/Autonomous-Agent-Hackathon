"""Shipment ledger: match related orders by purchase order + shipment ID; spot duplicates and revisions.

Model-free. The ledger is one JSON file, output/receiving-ledger.json, in the desk's output folder.

  python -B ledger.py --root DESK register --order 000003 --slip work-orders/000003/packing-slip.csv \
      --po PO-1 --shipment SH-1 --route email [--sender ADDRESS --message-id '<id@host>']
  python -B ledger.py --root DESK register --order 000004 ... --route desk-drop
  python -B ledger.py --root DESK current --po PO-1
  python -B ledger.py --root DESK show --order 000003

For email, the reply target is the model-free capture record DESK/sender-records/ORDER.json
({"schema": "ethos.sender-record.v1", "number", "from", "message_id", "subject"}). Without it
there is no confirmed sender and no reply. The order must agree: it must name the recorded sender
somewhere (prose is fine), and any labelled `From:` / `Message-ID:` line must match the record
(address case-insensitively, Message-ID exactly). No other address in the order is ever used.

register prints one JSON result. "status" is new, revision, duplicate, stale or already-registered.
A submission is a duplicate only when its lines, including the raw text of every quantity and the
unit each line gives, equal the shipment's current slip and every quantity is readable; a slip with
an unreadable quantity is never a duplicate. A duplicate needs no work only when the current order's report is recorded and
still verifies; otherwise "work" is true and the current order's work is finished first. "reply" is
"send" only for new or revised information that arrived by email. An email whose capture record holds no
single From address or no single Message-ID is still registered and worked; its reply state is
"not-possible" ("reply_not_possible" says why) and it is never answered. Intake decides the destination: an
email order whose WHERE THE RESULT GOES section does not say the result goes by reply ("no reply", missing or
unclear) is registered with reply state "not-requested" ("reply_not_requested" says why) and is never answered
(desk.result_destination; reply.py checks it again before any send). Re-running register for the same
order is a no-op. Purchase order and shipment IDs match regardless of case and spacing.
"""
import argparse
import contextlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from email.utils import parseaddr
from pathlib import Path

from desk import (LEDGER, DeskError, complete_order_text, desk_root, fingerprint, inside, norm_id, order_field,
                  parse_columns, read_table, result_destination, slip_lines, write_json)

LOCK = LEDGER.with_name(LEDGER.name + '.lock')
ROUTES = ('email', 'desk-drop')
SENDER_RECORDS = Path('sender-records')
SENDER_SCHEMA = 'ethos.sender-record.v1'
CAPTURE_RECORDS = SENDER_RECORDS / 'captures'
CAPTURE_SCHEMA = 'ethos.capture-record.v1'
NOT_POSSIBLE = 'not-possible'   # reply state: the email had no single From or Message-ID; worked, never answered
NOT_REQUESTED = 'not-requested'  # reply state: the order's WHERE THE RESULT GOES says no reply; worked, never answered
NO_REPLY_STATES = (NOT_POSSIBLE, NOT_REQUESTED)


@contextlib.contextmanager
def locked(root: Path, timeout: float = 30.0):
    """Hold the ledger's lock: every load-change-save of the ledger runs inside it, so no write is lost.

    An OS file lock (msvcrt on Windows, flock elsewhere) on output/receiving-ledger.json.lock; the
    operating system releases it when the holder exits, so a crash never leaves the desk locked.
    """
    path = inside(root, LOCK, write=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a+b') as handle:
        deadline = time.monotonic() + timeout
        while True:
            try:
                _lock(handle)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise DeskError(f'the ledger stayed locked for {timeout:.0f} seconds; another desk step is '
                                    'still writing it. Try again later') from None
                time.sleep(0.02)
        try:
            yield
        finally:
            _unlock(handle)


if os.name == 'nt':
    import msvcrt

    def _lock(handle):
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)

    def _unlock(handle):
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _lock(handle):
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(handle):
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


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
    if not isinstance(value, str) or not value.strip() or re.search(r'[\r\n\x00]', value):
        raise DeskError(f'{label} must be one non-empty line')
    return value.strip()


def sender_record(root: Path, order: str) -> dict:
    """The capture route's record of who sent email ORDER; written by the model-free spool, not a model."""
    path = inside(root, SENDER_RECORDS / f'{order}.json')
    if not path.is_file():
        raise DeskError(f'no sender record at {SENDER_RECORDS.as_posix()}/{order}.json: the capture route has not '
                        'confirmed who sent this email, so it gets no reply; record a dependency')
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError:
        raise DeskError(f'sender record for order {order} is not valid JSON') from None
    if not isinstance(data, dict) or data.get('schema') != SENDER_SCHEMA or data.get('number') != order:
        raise DeskError(f'sender record for order {order} is not an {SENDER_SCHEMA} record for this number')
    # The capture writes null when the email had no single From address or no single Message-ID: kept as None,
    # so the order is still registered and worked, with no reply (reply_target raises NoReplyTarget).
    return {'from': None if data.get('from') in (None, '') else _single_line('recorded sender', data['from']),
            'message_id': (None if data.get('message_id') in (None, '')
                           else _single_line('recorded Message-ID', data['message_id'])),
            'subject': _folded_subject(data.get('subject')), 'source_reply_veto': data.get('source_reply_veto')}


def _received(value):
    if not isinstance(value, str) or len(value) > 64:
        return None
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.utcoffset() is not None and stamp.year >= 2020:
            return stamp.astimezone(timezone.utc)
    except (OverflowError, ValueError):
        pass
    return None


def capture_record(root: Path, order: str, route: str) -> dict:
    """Read only the spool-published sidecar, not Intake prose or raw originals."""
    path = CAPTURE_RECORDS / f'{order}.json'
    clean = inside(root, path)
    if clean != root / path:
        raise DeskError(f'capture receipt for order {order} uses an unexpected path')
    try:
        with clean.open('rb') as stream:
            payload = stream.read(8193)
    except FileNotFoundError:
        return {}  # existing captures predate the sidecar
    try:
        data = json.loads(payload) if len(payload) <= 8192 else None
    except (ValueError, UnicodeError):
        data = None
    if (not isinstance(data, dict) or data.get('schema') != CAPTURE_SCHEMA or data.get('number') != order
            or data.get('source') != ('mailpit' if route == 'email' else 'desk-drop')
            or not isinstance(data.get('source_id'), str) or not data['source_id'].strip()
            or _received(data.get('received_utc')) is None):
        raise DeskError(f'capture receipt for order {order} is malformed or conflicts with its route; review')
    digest = data.get('message_content_sha256')
    if digest is not None and (not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest)):
        raise DeskError(f'capture receipt for order {order} has an invalid content digest; review')
    return data


def reply_destination(root: Path, order: str, text: str) -> tuple[str, str]:
    """An original sender may decline a reply, never grant one. Older capture records carry no veto."""
    veto = sender_record(root, order)['source_reply_veto']
    if veto == 'sender-declined':
        return 'no-reply', 'the captured sender explicitly requested no email reply'
    if veto is not None:
        return 'no-reply', 'the captured sender body could not be verified for reply restrictions'
    return result_destination(text)


def _folded_subject(value) -> str | None:
    """The Subject only titles the reply ("Re: ..."). A decoded Subject may span lines (an RFC 2047 word can
    carry encoded line breaks): fold every line break and control character to one space and cap the length,
    so the order is still answered and nothing can start a new header. From and Message-ID stay strict."""
    if not isinstance(value, str):
        return None
    folded = ' '.join(re.sub(r'[\x00-\x1f\x7f\x85  ]+', ' ', value).split())
    return folded[:200] or None


class NoReplyTarget(DeskError):
    """The capture recorded no usable single sender or Message-ID: the order is worked, but never answered."""


def reply_target(root: Path, text: str, order: str) -> dict:
    """The original sender, Message-ID and subject. The capture record decides; the order must agree.

    The order must name the recorded sender somewhere (Intake may write it in prose). Labelled
    `From:` / `Message-ID:` lines are optional, but when present they must match the record:
    the address compared case-insensitively, the Message-ID exactly.
    """
    captured = sender_record(root, order)
    address, message_id = captured['from'], captured['message_id']
    if address is None or not re.fullmatch(r'[^@\s<>]+@[^@\s<>]+', address):
        raise NoReplyTarget(f'sender record for order {order} holds no single From address ({address!r}): the email '
                            'had none or more than one, so it cannot be answered')
    if message_id is None or not re.fullmatch(r'<[^<>\s@]+@[^<>\s@]+>', message_id):
        raise NoReplyTarget(f'sender record for order {order} holds no single Message-ID like <local@domain> '
                            f'({message_id!r}): the email had none or more than one, so no same-thread reply is possible')
    if address.casefold() not in text.casefold():
        raise DeskError(f'order {order} does not name the recorded sender {address}, so the order and the sender '
                        'record do not match; no reply until they agree')
    raw_from, raw_id = order_field(text, 'From'), order_field(text, 'Message-ID')
    if raw_from is not None and parseaddr(raw_from)[1].casefold() != address.casefold():
        raise DeskError(f'order {order} From: ({raw_from}) does not match the sender record ({address}); '
                        'no reply until they agree')
    if raw_id is not None and (raw_id if raw_id.startswith('<') else f'<{raw_id}>') != message_id:
        raise DeskError(f'order {order} Message-ID: ({raw_id}) does not match the sender record ({message_id}); '
                        'no reply until they agree')
    subject = captured['subject'] or order_field(text, 'Subject')
    return {'to': address, 'message_id': message_id, 'subject': _single_line('subject', subject) if subject else None}


def _report_done(root: Path, record: dict, entry: dict) -> bool:
    """True only when ENTRY's recorded report still verifies against the current sources."""
    if not entry.get('report'):
        return False
    import reconcile  # imported here: reconcile imports this module
    try:
        return reconcile.verify_report(root, entry['report'], po=record['po']) == []
    except (DeskError, OSError, ValueError):
        return False


def _result(record: dict, entry: dict, status: str | None = None) -> dict:
    work = entry.get('work', entry['status'] in ('new', 'revision'))
    state = (entry.get('reply') or {}).get('state')
    possible = state not in NO_REPLY_STATES
    reply = 'send' if entry['status'] in ('new', 'revision') and entry['route'] == 'email' and possible else 'none'
    result = {'status': status or entry['status'], 'order': entry['order'], 'route': entry['route'],
              'po': record['po'], 'shipment': record['shipment'], 'current': record['current'],
              'supersedes': entry.get('supersedes'), 'duplicate_of': entry.get('duplicate_of'),
              'work': work, 'reply': reply, 'issues': entry['issues']}
    if entry.get('redelivery_of'):
        result['redelivery_of'] = entry['redelivery_of']
    if state == NOT_POSSIBLE:
        result['reply_not_possible'] = entry['reply']['reason']
    elif state == NOT_REQUESTED:
        result['reply_not_requested'] = entry['reply']['reason']
    return result


def register(root: Path, *, order: str, slip, po: str, shipment: str, route: str, sender: str | None = None,
             message_id: str | None = None, columns: dict | None = None, now: str | None = None) -> dict:
    po, shipment = norm_id(_single_line('purchase order', po)), norm_id(_single_line('shipment ID', shipment))
    if route not in ROUTES:
        raise DeskError(f'route must be one of {ROUTES}')
    text = complete_order_text(root, order)
    reply = None
    if route == 'email':
        try:
            reply = dict(reply_target(root, text, order), state='none')
            destination, why = reply_destination(root, order, text)
            if destination != 'reply':
                # Intake decided no reply (or did not say one is due): worked, closed, never answered.
                reply.update(state=NOT_REQUESTED, reason=why)
        except NoReplyTarget as error:
            # Register and work the order; record that no reply is possible. Never guess an address.
            if sender is not None or message_id is not None:
                raise DeskError(f'{error}; --sender and --message-id cannot supply one: register without them') \
                    from None
            reply = {'state': NOT_POSSIBLE, 'to': None, 'message_id': None, 'subject': None, 'reason': str(error)}
        if sender is not None and sender.strip().casefold() != reply['to'].casefold():
            raise DeskError(f'order {order} From: is {reply["to"]}, not {sender}; only the original sender is answered')
        if message_id is not None and f'<{message_id.strip().strip("<>")}>' != reply['message_id']:
            raise DeskError(f'order {order} Message-ID: is {reply["message_id"]}, not {message_id}')
    elif sender or message_id:
        raise DeskError('a desk drop has no sender to reply to; its result goes to the output folder')
    elif inside(root, SENDER_RECORDS / f'{order}.json').is_file():
        raise DeskError(f'order {order} arrived by email (the capture route wrote {SENDER_RECORDS.as_posix()}/{order}.json); '
                        'register it with --route email, even when no reply is due: the ledger records how it arrived, '
                        'and a duplicate or superseded email order is simply never answered')
    slip_path = inside(root, slip)
    units = {}
    lines, issues, raw = slip_lines(read_table(slip_path, 'slip', (columns or {}).get('slip')), po, shipment,
                                    units)
    if not lines:
        raise DeskError(f'{slip_path.name} has no lines for {po} / {shipment}')
    digest = fingerprint(po, shipment, lines, raw, units)
    unreadable = any(qty is None for qty in lines.values())
    legacy = fingerprint(po, shipment, lines, raw)   # what an entry registered before units counted holds
    with locked(root):
        ledger = load(root)
        if order in ledger['orders']:
            record, entry = find(ledger, order)
            if entry['fingerprint'] != (digest if 'units' in entry else legacy)                     or (record['po'], record['shipment']) != (po, shipment):
                raise DeskError(f'order {order} is already registered with different content; check the order')
            return _result(record, entry, 'already-registered')
        record = ledger['shipments'].setdefault(shipment_key(po, shipment), {'po': po, 'shipment': shipment,
                                                                             'current': None, 'submissions': []})
        capture = capture_record(root, order, route)
        entry = {'order': order, 'route': route, 'slip': slip_path.relative_to(root).as_posix(),
                 'fingerprint': digest, 'lines': lines, 'raw': raw, 'units': units, 'unreadable': unreadable,
                 'issues': issues, 'reply': reply, 'registered_at': now or datetime.now(timezone.utc).isoformat()}
        if capture:
            entry['capture'] = {key: capture.get(key) for key in ('received_utc', 'message_content_sha256')}
        current = next((e for e in record['submissions'] if e['order'] == record['current']), None)
        redelivery = None
        if capture and route == 'email' and reply.get('message_id') and reply.get('to'):
            for prior in record['submissions']:
                prior_reply = prior.get('reply') or {}
                if (prior_reply.get('message_id') != reply['message_id']
                        or (prior_reply.get('to') or '').casefold() != reply['to'].casefold()):
                    continue
                # A capture may be replayed after a newer correction. Only both the exact
                # original content and the same business facts are an automatic no-op.
                before = (prior.get('capture') or {}).get('message_content_sha256')
                inbound = capture.get('message_content_sha256')
                if (not before or not inbound or before != inbound
                        or prior['fingerprint'] != (digest if 'units' in prior else legacy)
                        or unreadable):
                    raise DeskError('captured sender and Message-ID reused with changed or unverified content; '
                                    'hold without replacing the current slip and ask the Director')
                redelivery = prior.get('redelivery_of') or prior['order']
        if redelivery:
            entry.update(status='stale', redelivery_of=redelivery, work=False)
        elif current is None:
            entry['status'] = 'new'
            record['current'] = order
        elif current['fingerprint'] == digest and not unreadable:
            entry['status'] = 'duplicate'
            entry['duplicate_of'] = current['order']
            # Done only if the current order's report exists and verifies; a crash before the report
            # must not make this repeat look finished.
            entry['work'] = not _report_done(root, record, current)
        else:
            incoming_at = _received(capture.get('received_utc'))
            old_capture = current.get('capture') or capture_record(root, current['order'], current['route'])
            previous_at = _received(old_capture.get('received_utc'))
            if ((incoming_at and previous_at and incoming_at == previous_at)
                    or current['route'] != route and (incoming_at is None or previous_at is None)):
                raise DeskError('capture chronology is ambiguous across different slip content; keep the current '
                                'slip and ask the Director')
            older = (incoming_at < previous_at if incoming_at is not None and previous_at is not None
                     else int(order) < int(current['order']))
            if older:
                entry['status'] = 'stale'
            else:
                entry['status'] = 'revision'
                entry['supersedes'] = current['order']
                record['current'] = order
        record['submissions'].append(entry)
        ledger['orders'][order] = shipment_key(po, shipment)
        save(root, ledger)
    return _result(record, entry)


def mark_not_requested(root: Path, order: str, reason: str) -> dict:
    """Record that ORDER gets no reply because its order says so. Only a reply never attempted (state none, no
    Message-ID, no earlier attempt or proof) changes; anything else is returned as it is."""
    with locked(root):
        ledger = load(root)
        reply = find(ledger, order)[1].get('reply')
        if (isinstance(reply, dict) and reply.get('state') == 'none' and not reply.get('reply_message_id')
                and not reply.get('previous_attempts') and not reply.get('proven_delivery')):
            reply.update(state=NOT_REQUESTED, reason=reason)
            save(root, ledger)
        return dict(reply or {})


def record_report(root: Path, po: str, report: str) -> None:
    """Record the verified report and the time it is first recorded for each current submission."""
    with locked(root):
        ledger = load(root)
        verified_at = datetime.now(timezone.utc).isoformat()
        for record in ledger['shipments'].values():
            if record['po'] == norm_id(po):
                for entry in record['submissions']:
                    if entry['order'] == record['current']:
                        if not entry.get('report'):
                            entry['report_registered_at'] = verified_at
                        # Previously recorded reports retain their first stamp, including unknown legacy times.
                        entry['report'] = report
        save(root, ledger)


def current(root: Path, po: str) -> list[dict]:
    ledger = load(root)
    out = []
    for record in ledger['shipments'].values():
        if record['po'] != norm_id(po):
            continue
        (entry,) = [e for e in record['submissions'] if e['order'] == record['current']]
        out.append({'po': record['po'], 'shipment': record['shipment'], 'order': entry['order'],
                    'slip': entry['slip'], 'fingerprint': entry['fingerprint'],
                    'fingerprint_has_units': 'units' in entry, 'registered_at': entry['registered_at'],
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
