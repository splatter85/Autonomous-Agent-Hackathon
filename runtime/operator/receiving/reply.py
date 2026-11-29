"""Same-thread reply to the original email sender, through the local sandbox SMTP only. Model-free.

  python -B reply.py --root DESK send --order 000003 --to supplier@example.test.invalid [--dry-run]
      [--smtp-host 127.0.0.1 --smtp-port 1025]   (default: DESK/mail.json, written by setup)
  python -B reply.py --root DESK check --order 000003 [--mailpit http://127.0.0.1:8025]   (default: DESK/mail.json)
  python -B reply.py --root DESK settle --order 000003 --not-sent --owner-confirmed --reference '...'  (owner only)

The From address is the desk's own mailbox, read from DESK/.inbox-watch.json (written by the inbox watcher).
--from-address may be omitted; if given it must equal that mailbox. With no recorded mailbox it is required.

send drafts the body itself; no one else writes it. It takes the order's verified receiving report from
the ledger (reconcile.py --verify-report records it), re-verifies it and states only the outcome: per
item, the quantity on the slip, counted at the dock and ordered, each in the unit its source gives, with
"differs" where they differ and "units differ" where the sources use different units (never converted).
No acceptance, disposition, price, cause or commitment. Item, PO and shipment IDs and units appear only
when they look like codes (no spaces, short); any other cell shows as "(... not shown)". The draft is written to
output/replies/ORDER-body.txt and sent exactly as written. A send with no verified report is refused.

send refuses unless the order is registered in the ledger as new or revised information that came
by email and is still the current submission for its shipment, the address is exactly the sender
confirmed by both the order's From: line and DESK/sender-records/ORDER.json, both addresses use
reserved test domains, and the SMTP host is loopback. It sets In-Reply-To and References to the
original Message-ID, keeps a copy in output/replies/ORDER.eml, and records the reply (Message-ID,
recipient, subject, body digest) in the ledger before sending, so a second send is refused.

The reply is reserved as "pending" in the ledger, under the ledger lock, before SMTP is called, so a
second sender finds it and refuses. Each reservation gets its own attempt token: a late SMTP outcome or
check evidence for an earlier attempt never settles a newer one. A send whose outcome is unknown stays
"pending" and is never retried automatically. check (read-only, numeric-loopback Mailpit over plain HTTP, no redirect) marks it sent
only when a message matches the reply's Message-ID AND recipient AND subject and its body, read from
Mailpit's raw message, hashes to the recorded body digest; finding nothing, or a body it cannot read,
leaves it uncertain. A different body or more than one delivery is flagged for the owner. Only the
owner can release a pending reply for a resend: settle --not-sent --owner-confirmed --reference.
"""
import argparse
import hashlib
import http.client
import ipaddress
import json
import re
import smtplib
import sys
import uuid
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

import ledger as ledger_module
import reconcile
from desk import DeskError, complete_order_text, desk_root, inside, unit_set, write_bytes, write_text

# .local is special-use (RFC 6762): never resolved by global DNS. The desk's own Mailpit mailbox uses it.
TEST_SUFFIXES = ('.test', '.invalid', '.localhost', '.local', '.example', '.example.com', '.example.net',
                 '.example.org')
TEST_DOMAINS = ('localhost', 'example.com', 'example.net', 'example.org')
# The sandbox SMTP endpoint, in the desk root: written by setup/bootstrap.py, not writable by any role.
MAIL_CONFIG = 'mail.json'


class Uncertain(RuntimeError):
    """The message may or may not have reached the SMTP server; check before any retry."""


def sandbox_address(value: str, label: str) -> str:
    value = (value or '').strip()
    match = re.fullmatch(r'[A-Za-z0-9.!#$%&\'*+/=?^_`{|}~-]+@([A-Za-z0-9.-]+)', value)
    if not match:
        raise DeskError(f'{label} must be a bare address like name@example.test.invalid: {value!r}')
    domain = match[1].lower().rstrip('.')
    if not (domain in TEST_DOMAINS or domain.endswith(TEST_SUFFIXES)):
        raise DeskError(f'{label} {value} is not a local sandbox address (reserved test domains only)')
    return value


def desk_mailbox(root: Path) -> str | None:
    """The desk's own mailbox as the inbox watcher recorded it, or None when there is no usable record."""
    try:
        value = json.loads((root / '.inbox-watch.json').read_text(encoding='utf-8-sig')).get('mailbox')
        return sandbox_address(value, 'desk mailbox') if isinstance(value, str) else None
    except (OSError, ValueError, AttributeError, DeskError):
        return None


def resolve_from(root: Path, from_address) -> str:
    """The From address to use: the desk's mailbox by default; any other given address is refused."""
    mailbox = desk_mailbox(root)
    if not from_address:
        if mailbox is None:
            raise DeskError('no desk mailbox is recorded (.inbox-watch.json), so --from-address is required')
        return mailbox
    from_address = sandbox_address(from_address, 'from address')
    if mailbox is not None and from_address.lower() != mailbox.lower():
        raise DeskError(f'replies go out From the desk mailbox {mailbox}, not {from_address}')
    return from_address


def loopback_host(host: str) -> str:
    if host == 'localhost':
        return host
    try:
        if ipaddress.ip_address(host.strip('[]')).is_loopback:
            return host.strip('[]')
    except ValueError:
        pass
    raise DeskError(f'SMTP and Mailpit must be on this machine\'s loopback address, not {host!r}')


def mail_config(root: Path) -> dict:
    """DESK/mail.json ({"smtp_host", "smtp_port", "mailpit_http"}), written by setup and by no role; {} if absent."""
    path = inside(root, MAIL_CONFIG)
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}
    except (OSError, ValueError):
        raise DeskError(f'DESK/{MAIL_CONFIG} is not readable JSON; ask the owner to fix it') from None
    if not isinstance(data, dict):
        raise DeskError(f'DESK/{MAIL_CONFIG} must be a JSON object with smtp_host, smtp_port and mailpit_http')
    return data


def mailpit_endpoint(root: Path, mailpit=None) -> str:
    """The Mailpit HTTP address for check: --mailpit when given, else DESK/mail.json's mailpit_http.
    mailpit_getter then allows only http:// on a numeric loopback address with a port."""
    mailpit = mail_config(root).get('mailpit_http') if mailpit is None else mailpit
    if not isinstance(mailpit, str):
        raise DeskError(f'no Mailpit address: DESK/{MAIL_CONFIG} has no mailpit_http and --mailpit was not given. '
                        f'Do not search for ports; record a dependency for the owner, whose setup writes DESK/{MAIL_CONFIG}')
    return mailpit


def smtp_endpoint(root: Path, host=None, port=None) -> tuple[str, int]:
    """The sandbox SMTP host and port. An option given on the command line wins; a missing one comes from
    DESK/mail.json ({"smtp_host", "smtp_port"}), which setup writes and no role can write. Loopback only."""
    if host is None or port is None:
        data = mail_config(root)
        host = data.get('smtp_host') if host is None else host
        port = data.get('smtp_port') if port is None else port
        if host is None or port is None:
            raise DeskError(f'no SMTP endpoint: DESK/{MAIL_CONFIG} is missing or incomplete and --smtp-host/--smtp-port '
                            'were not given. Do not search for ports; record a dependency for the owner, whose '
                            f'setup writes DESK/{MAIL_CONFIG}')
    if not isinstance(host, str) or isinstance(port, bool) or not re.fullmatch(r'\d{1,5}', str(port)):
        raise DeskError(f'bad SMTP endpoint {host!r}:{port!r}')
    if not 0 < int(port) < 65536:
        raise DeskError(f'bad SMTP port {port}')
    return loopback_host(host), int(port)


def smtp_transport(host: str, port: int, sender: str, recipients: list, data: bytes) -> None:
    with smtplib.SMTP(host, port, timeout=10) as smtp:
        refused = smtp.sendmail(sender, recipients, data)
    if refused:
        raise smtplib.SMTPRecipientsRefused(refused)


def _reply_id(order: str, original: str, from_address: str) -> str:
    digest = hashlib.sha256(f'{order}|{original}'.encode('utf-8')).hexdigest()[:16]
    return f'<receiving-{order}-{digest}@{from_address.split("@", 1)[1]}>'


# The figures a reply states, in order: (reconcile line field, presence flag, units source, label).
FIGURES = (('shipped', 'on_slip', 'slip', 'slip'), ('counted', 'counted_at_dock', 'dock', 'counted'),
           ('ordered', 'on_po', 'po', 'ordered'))
# reconcile's three checks. Their flags decide the marks, so the reply says what the verified report says.
CHECKS = ('slip_vs_po', 'dock_vs_slip', 'dock_vs_po')
# Cells from the supplier's slip (and the owner's records) reach the mail only if they look like a code:
# no spaces, no line breaks, short. Anything else is replaced by a placeholder, never printed.
SHOWN_ID = re.compile(r'[A-Z0-9][A-Z0-9._/-]{0,23}')     # item, PO and shipment IDs (already upper case)
SHOWN_UNIT = re.compile(r'[A-Za-z0-9./%-]{1,8}')


def _shown(value: str, pattern: re.Pattern, placeholder: str) -> str:
    return value if pattern.fullmatch(value) else placeholder


def _figure(line: dict, field: str, present: str, source: str) -> str:
    if not line[present]:
        return 'not listed'
    if line[field] is None:   # as the report's cell reads: lines in different units are never added
        return 'mixed units' if len(unit_set(line['units'][source])) > 1 else 'unreadable'
    units = [_shown(unit, SHOWN_UNIT, '(unit not shown)') for unit in line['units'][source]]
    return f'{line[field]} {" / ".join(units)}' if units else str(line[field])


def draft_body(root: Path, record: dict, entry: dict) -> str:
    """The reply body, from the order's verified report as reconcile recomputes it. Outcome only."""
    report = entry.get('report')
    if not report:
        raise DeskError(f'order {entry["order"]} has no verified receiving report in the ledger; write the report '
                        'and run reconcile.py --verify-report first: the reply is drafted from it')
    problems, result = reconcile.checked_report(root, report, po=record['po'])
    if problems:
        raise DeskError(f'the recorded report {report} no longer verifies ({"; ".join(problems)}); bring it up to '
                        'date and verify it again before replying')
    shipments = [_shown(s['shipment'], SHOWN_ID, '(shipment ID not shown)') for s in result['slips']]
    out = ['Hello,', '', f'Receiving result for purchase order {_shown(result["po"], SHOWN_ID, "(ID not shown)")}, '
           f'shipment{"s" if len(shipments) > 1 else ""} {", ".join(shipments)}.', '',
           'Per item: the quantity on the packing slip, the quantity counted at our dock and the quantity on the '
           'purchase order, each in the unit its source gives.', '']
    any_units = False
    for line in result['lines']:
        figures = ', '.join(f'{label} {_figure(line, field, present, source)}'
                            for field, present, source, label in FIGURES)
        flags = [line[check]['flag'] for check in CHECKS if line[check] is not None]
        units = 'units' in flags
        differs = any(flag != 'units' for flag in flags)
        marks = ['differs'] * differs + ['units differ'] * units
        any_units |= units
        out.append(f'- {_shown(line["sku"], SHOWN_ID, "(item code not shown)")}: {figures}' + (f' ({"; ".join(marks)})' if marks else ''))
    if any_units:
        out += ['', 'Where units differ, the figures are shown as each source gives them and are not compared.']
    return '\n'.join(out + ['', 'Regards,', 'Receiving desk']) + '\n'


def send(root: Path, *, order: str, to: str, from_address: str | None = None, smtp_host: str | None = None,
         smtp_port: int | None = None, dry_run: bool = False, transport=smtp_transport) -> dict:
    ledger = ledger_module.load(root)
    record, entry = ledger_module.find(ledger, order)
    if entry['route'] != 'email':
        raise DeskError(f'order {order} is a desk drop: its result goes to the output folder and it gets no reply')
    if entry['status'] not in ('new', 'revision'):
        raise DeskError(f'order {order} is {entry["status"]}'
                        + (f' of order {entry["duplicate_of"]}' if entry.get('duplicate_of') else '')
                        + ': no new receiving work, so no reply')
    if record['current'] != order:
        raise DeskError(f'order {order} has been superseded by order {record["current"]} for {record["shipment"]}; '
                        'answer the current information only')
    reply = entry['reply']
    if reply['state'] == 'sent':
        return {'status': 'already-sent', 'order': order, 'message_id': reply['reply_message_id']}
    if reply['state'] == 'pending':
        raise Uncertain(f'an earlier reply for order {order} has an unknown outcome; run check before any retry')
    to = sandbox_address(to, 'recipient')
    if to.lower() != reply['to'].lower():
        raise DeskError(f'order {order} may be answered only to its original sender {reply["to"]}, not {to}')
    target = ledger_module.reply_target(root, complete_order_text(root, order), order)  # order + sender record
    if (target['to'], target['message_id']) != (reply['to'], reply['message_id']):
        raise DeskError(f'order {order} From:/Message-ID: no longer match the ledger; check the order and record')
    from_address = resolve_from(root, from_address)
    host, port = smtp_endpoint(root, smtp_host, smtp_port)
    body = draft_body(root, record, entry)
    draft = inside(root, Path('output') / 'replies' / f'{order}-body.txt', write=True)
    subject = reply['subject'] or f'Receiving for {record["po"]} / {record["shipment"]}'
    message = EmailMessage(policy=policy.SMTP)
    message['From'] = from_address
    message['To'] = reply['to']
    message['Subject'] = subject if subject.lower().startswith('re:') else f'Re: {subject}'
    message['Date'] = formatdate(localtime=True)
    message['Message-ID'] = _reply_id(order, reply['message_id'], from_address)
    message['In-Reply-To'] = reply['message_id']
    message['References'] = reply['message_id']
    message.set_content(body)
    data = message.as_bytes()
    copy = inside(root, Path('output') / 'replies' / f'{order}.eml', write=True)
    result = {'order': order, 'to': reply['to'], 'message_id': message['Message-ID'],
              'in_reply_to': reply['message_id'], 'copy': copy.relative_to(root).as_posix(),
              'body': draft.relative_to(root).as_posix()}
    if dry_run:
        # Under the lock and re-checked, so a dry run never overwrites the copy of a reservation made meanwhile.
        with ledger_module.locked(root):
            state = ledger_module.find(ledger_module.load(root), order)[1]['reply']['state']
            if state == 'sent':
                return {'status': 'already-sent', 'order': order, 'message_id': reply['reply_message_id']}
            if state == 'pending':
                raise Uncertain(f'another reply for order {order} is in progress or has an unknown outcome; '
                                'run check before any retry')
            write_text(draft, body)
            write_bytes(copy, data)
        return dict(result, status='dry-run')
    # The reservation: under the ledger lock, re-read the ledger and record the reply as pending before any
    # SMTP. A second sender then finds it pending and refuses; a crash leaves it pending for the owner.
    with ledger_module.locked(root):
        ledger = ledger_module.load(root)
        record, entry = ledger_module.find(ledger, order)
        reply = entry['reply']
        if reply['state'] == 'sent':
            return {'status': 'already-sent', 'order': order, 'message_id': reply['reply_message_id']}
        if reply['state'] == 'pending':
            raise Uncertain(f'another reply for order {order} is in progress or has an unknown outcome; run check '
                            'before any retry')
        if entry['status'] not in ('new', 'revision') or record['current'] != order or \
                (target['to'], target['message_id']) != (reply['to'], reply['message_id']):
            raise DeskError(f'the ledger for order {order} changed while the reply was drafted; run send again')
        # What check() must later find in Mailpit before it may call this reply sent. ATTEMPT names this
        # reservation: an outcome or evidence for another attempt never settles it.
        attempt = uuid.uuid4().hex
        reply.update(state='pending', attempt=attempt, reply_message_id=message['Message-ID'], copy=result['copy'],
                     subject_sent=message['Subject'], body_sha256=hashlib.sha256(body.encode('utf-8')).hexdigest())
        ledger_module.save(root, ledger)
    write_text(draft, body)   # only the reserving sender writes the copies, so they are what was sent
    write_bytes(copy, data)
    try:
        transport(host, port, from_address, [reply['to']], data)
    except (ConnectionRefusedError, smtplib.SMTPConnectError, smtplib.SMTPRecipientsRefused,
            smtplib.SMTPSenderRefused) as error:
        _record_state(root, order, 'not-sent', attempt)
        raise DeskError(f'reply not sent: {error}') from None
    except Exception as error:  # timeout or a broken connection mid-send: outcome unknown
        raise Uncertain(f'reply outcome unknown ({error}); run check, and never resend on your own') from None
    _record_state(root, order, 'sent', attempt)
    return dict(result, status='sent')


def _record_state(root: Path, order: str, state: str, attempt: str) -> None:
    """Record a send's outcome on the ledger as it is now, under its lock, so nothing written meanwhile is lost.
    The outcome belongs to ATTEMPT only: if the reply has been reserved again since (after an owner release),
    the late outcome is noted for the owner and the newer reservation is left as it is."""
    with ledger_module.locked(root):
        ledger = ledger_module.load(root)
        reply = ledger_module.find(ledger, order)[1]['reply']
        # Only a still-pending reservation takes its own outcome: once check has proven it sent (or the owner
        # settled it), a late result is noted, never applied, so a proven send is never undone and resent.
        if reply.get('attempt') == attempt and reply['state'] == 'pending':
            reply['state'] = state
        else:
            reply.setdefault('late_outcomes', []).append({'attempt': attempt, 'state': state})
        ledger_module.save(root, ledger)


# What identifies one send attempt: its reservation, body, destination and thread. The Message-ID alone is
# stable across an owner-released retry by design, so it cannot tell two attempts apart.
ATTEMPT = ('attempt', 'reply_message_id', 'body_sha256', 'to', 'subject_sent', 'message_id')


def _attempt(reply: dict) -> tuple:
    return tuple(reply.get(field) for field in ATTEMPT)


def mailpit_getter(endpoint: str):
    """GET over plain http.client to a numeric loopback host: no proxy, no redirect is followed."""
    parts = urlsplit(endpoint)
    try:
        permitted = (parts.scheme == 'http' and ipaddress.ip_address(parts.hostname or '').is_loopback
                     and parts.port is not None and parts.username is None and parts.password is None
                     and parts.path in ('', '/') and not parts.query and not parts.fragment)
    except ValueError:
        permitted = False
    if not permitted:
        raise DeskError(f'Mailpit must be an http:// numeric loopback endpoint with a port, not {endpoint!r}')

    def get(path: str) -> bytes:
        connection = http.client.HTTPConnection(parts.hostname, parts.port, timeout=10)
        try:
            connection.request('GET', path)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise DeskError(f'Mailpit returned HTTP {response.status}; nothing was followed')
                return response.read()
        finally:
            connection.close()
    return get


def mailpit_matches(get, reply: dict) -> tuple[int, int]:
    """(exact, partial): Mailpit messages matching the reply's Message-ID AND recipient AND subject, and
    messages with only the Message-ID (which prove nothing)."""
    exact, partial = mailpit_rows(get, reply)
    return len(exact), partial


def mailpit_rows(get, reply: dict) -> tuple[list, int]:
    """mailpit_matches with the exact rows themselves, so check can read each one's body."""
    wanted, exact, partial, start = reply['reply_message_id'].strip('<>'), [], 0, 0
    while True:
        page = json.loads(get('/api/v1/messages?' + urlencode({'start': start, 'limit': 200})))
        rows = page.get('messages') or []
        for row in rows:
            if (row.get('MessageID') or '').strip('<>') != wanted:
                continue
            to = [(a.get('Address') or '').casefold() for a in (row.get('To') or [])]
            if to == [reply['to'].casefold()] and row.get('Subject') == reply.get('subject_sent'):
                exact.append(row)
            else:
                partial += 1
        start += len(rows)
        if not rows or start >= page.get('total', 0):
            return exact, partial


def mailpit_body_sha256(get, row: dict) -> str | None:
    """The SHA-256 of the text body Mailpit holds for ROW, read from its raw message (the message-detail route
    /api/v1/message/ID/raw, as the inbox reads it), with line ends as drafted. None when it cannot be read."""
    row_id = row.get('ID')
    if not isinstance(row_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', row_id):
        return None
    try:
        raw = get('/api/v1/message/' + quote(row_id, safe='') + '/raw')
        body = message_from_bytes(raw, policy=policy.default).get_content()
    except (DeskError, OSError, http.client.HTTPException, LookupError, ValueError, TypeError, AttributeError):
        return None
    if not isinstance(body, str):
        return None
    return hashlib.sha256(body.replace('\r\n', '\n').encode('utf-8')).hexdigest()


def check(root: Path, *, order: str, mailpit: str | None = None, get=None) -> dict:
    """Read-only destination check. Only an exact match proves delivery; no match proves nothing."""
    default = mailpit_getter(mailpit_endpoint(root, mailpit))  # validates the endpoint even when a test supplies GET
    get = get or default
    _, entry = ledger_module.find(ledger_module.load(root), order)
    reply = entry.get('reply') or {}
    if not reply.get('reply_message_id'):
        return {'order': order, 'state': reply.get('state', 'none'), 'found': 0, 'note': 'no reply was attempted'}
    observed = _attempt(reply)   # the attempt this evidence is about
    exact, partial = mailpit_rows(get, reply)
    expected, digests = reply.get('body_sha256'), [mailpit_body_sha256(get, row) for row in exact]
    flags = []
    if any(digest is not None and digest != expected for digest in digests):
        flags.append('a message with this reply\'s Message-ID, recipient and subject has a different body')
    if len(exact) > 1:
        flags.append(f'the reply was delivered {len(exact)} times')
    # Sent only when every matching message is readable and carries the body that was drafted.
    proven = bool(exact and expected) and all(digest == expected for digest in digests)
    with ledger_module.locked(root):
        ledger = ledger_module.load(root)
        reply = ledger_module.find(ledger, order)[1]['reply']
        current = _attempt(reply) == observed   # reserved again while Mailpit was read: apply nothing
        changed = current and reply.get('check_flags', []) != flags
        if current and proven and reply['state'] == 'pending':
            reply['state'], changed = 'sent', True
        if changed:
            reply['check_flags'] = flags
            ledger_module.save(root, ledger)
    result = {'order': order, 'message_id': reply['reply_message_id'], 'found': len(exact), 'partial': partial,
              'body_verified': sum(bool(expected) and digest == expected for digest in digests),
              'state': reply['state'], 'flags': flags}
    if reply['state'] == 'pending':
        result['note'] = ('delivery is still uncertain: not finding the reply, or not being able to read its body, '
                          'does not prove it was not sent. Do not resend; record a dependency for the Director or '
                          'the owner')
    if flags:
        result['note'] = ' '.join(filter(None, [result.get('note'), 'Flagged for the owner: ' + '; '.join(flags) + '.']))
    if not current:
        result.update(found=0, partial=0, body_verified=0, flags=[], note=(
            'the reply was reserved again while Mailpit was read, so this evidence was about an earlier attempt and '
            'was not applied. Run check again; do not resend'))
    return result


def settle_not_sent(root: Path, *, order: str, owner_confirmed: bool = False, reference: str = '') -> dict:
    """Owner-only: release a pending reply for one resend after the owner says it was not delivered."""
    if not owner_confirmed or not reference.strip():
        raise DeskError('only the owner may declare an uncertain reply undelivered; pass --owner-confirmed with '
                        '--reference naming the owner instruction')
    with ledger_module.locked(root):
        ledger = ledger_module.load(root)
        _, entry = ledger_module.find(ledger, order)
        reply = entry.get('reply') or {}
        if reply.get('state') != 'pending':
            raise DeskError(f'order {order} reply is {reply.get("state", "none")}, not pending')
        reply['state'] = 'not-sent'
        reply['settled_by_owner'] = reference.strip()
        ledger_module.save(root, ledger)
    return {'order': order, 'state': 'not-sent', 'reference': reference.strip()}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True, help='desk root')
    commands = parser.add_subparsers(dest='command', required=True)
    out = commands.add_parser('send')
    out.add_argument('--order', required=True)
    out.add_argument('--to', required=True)
    out.add_argument('--from-address', default=None, help="optional; must be the desk's own mailbox")
    out.add_argument('--smtp-host', default=None, help='optional; default from DESK/mail.json')
    out.add_argument('--smtp-port', default=None, type=int, help='optional; default from DESK/mail.json')
    out.add_argument('--dry-run', action='store_true', help='write the copy only; send nothing')
    look = commands.add_parser('check')
    look.add_argument('--order', required=True)
    look.add_argument('--mailpit', default=None, help='optional; default from DESK/mail.json')
    settle = commands.add_parser('settle')
    settle.add_argument('--order', required=True)
    settle.add_argument('--not-sent', action='store_true', required=True)
    settle.add_argument('--owner-confirmed', action='store_true',
                        help="only on the owner's explicit instruction that the reply was not delivered")
    settle.add_argument('--reference', default='', help='where the owner said so')
    args = parser.parse_args(argv)
    try:
        root = desk_root(args.root)
        if args.command == 'send':
            result = send(root, order=args.order, to=args.to, from_address=args.from_address,
                          smtp_host=args.smtp_host, smtp_port=args.smtp_port,
                          dry_run=args.dry_run)
        elif args.command == 'check':
            result = check(root, order=args.order, mailpit=args.mailpit)
        else:
            result = settle_not_sent(root, order=args.order, owner_confirmed=args.owner_confirmed,
                                     reference=args.reference)
    except Uncertain as error:
        print(json.dumps({'uncertain': str(error)}))
        return 3
    except (DeskError, OSError, json.JSONDecodeError) as error:
        print(json.dumps({'error': str(error)}))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
