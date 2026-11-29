"""Same-thread reply to the original email sender, through the local sandbox SMTP only. Model-free.

  python -B reply.py --root DESK send --order 000003 --to supplier@example.test.invalid \
      --body-file output/replies/000003-body.txt \
      --smtp-host 127.0.0.1 --smtp-port 1025 [--dry-run]
  python -B reply.py --root DESK check --order 000003 --mailpit http://127.0.0.1:8025
  python -B reply.py --root DESK settle --order 000003 --not-sent --owner-confirmed --reference '...'  (owner only)

The From address is the desk's own mailbox, read from DESK/.inbox-watch.json (written by the inbox watcher).
--from-address may be omitted; if given it must equal that mailbox. With no recorded mailbox it is required.

send refuses unless the order is registered in the ledger as new or revised information that came
by email and is still the current submission for its shipment, the address is exactly the sender
confirmed by both the order's From: line and DESK/sender-records/ORDER.json, both addresses use
reserved test domains, and the SMTP host is loopback. It sets In-Reply-To and References to the
original Message-ID, keeps a copy in output/replies/ORDER.eml, and records the reply (Message-ID,
recipient, subject, body digest) in the ledger before sending, so a second send is refused.

A send whose outcome is unknown stays "pending" and is never retried automatically. check (read-only,
numeric-loopback Mailpit over plain HTTP, no redirect) marks it sent only when a message matches the
reply's Message-ID AND recipient AND subject; finding nothing leaves it uncertain. Only the owner can
release a pending reply for a resend: settle --not-sent --owner-confirmed --reference.
"""
import argparse
import hashlib
import http.client
import ipaddress
import json
import re
import smtplib
import sys
from email import policy
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import ledger as ledger_module
from desk import DeskError, complete_order_text, desk_root, inside

# .local is special-use (RFC 6762): never resolved by global DNS. The desk's own Mailpit mailbox uses it.
TEST_SUFFIXES = ('.test', '.invalid', '.localhost', '.local', '.example', '.example.com', '.example.net',
                 '.example.org')
TEST_DOMAINS = ('localhost', 'example.com', 'example.net', 'example.org')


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


def smtp_transport(host: str, port: int, sender: str, recipients: list, data: bytes) -> None:
    with smtplib.SMTP(host, port, timeout=10) as smtp:
        refused = smtp.sendmail(sender, recipients, data)
    if refused:
        raise smtplib.SMTPRecipientsRefused(refused)


def _reply_id(order: str, original: str, from_address: str) -> str:
    digest = hashlib.sha256(f'{order}|{original}'.encode('utf-8')).hexdigest()[:16]
    return f'<receiving-{order}-{digest}@{from_address.split("@", 1)[1]}>'


def send(root: Path, *, order: str, to: str, from_address: str | None = None, body_file, smtp_host: str, smtp_port: int,
         dry_run: bool = False, transport=smtp_transport) -> dict:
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
    host = loopback_host(smtp_host)
    if not 0 < int(smtp_port) < 65536:
        raise DeskError(f'bad SMTP port {smtp_port}')
    body = inside(root, body_file).read_text(encoding='utf-8-sig')
    if not body.strip():
        raise DeskError('reply body is empty')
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
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.write_bytes(data)
    result = {'order': order, 'to': reply['to'], 'message_id': message['Message-ID'],
              'in_reply_to': reply['message_id'], 'copy': copy.relative_to(root).as_posix()}
    if dry_run:
        return dict(result, status='dry-run')
    # What check() must later find in Mailpit before it may call this reply sent.
    reply.update(state='pending', reply_message_id=message['Message-ID'], copy=result['copy'],
                 subject_sent=message['Subject'], body_sha256=hashlib.sha256(body.encode('utf-8')).hexdigest())
    ledger_module.save(root, ledger)
    try:
        transport(host, int(smtp_port), from_address, [reply['to']], data)
    except (ConnectionRefusedError, smtplib.SMTPConnectError, smtplib.SMTPRecipientsRefused,
            smtplib.SMTPSenderRefused) as error:
        reply['state'] = 'not-sent'
        ledger_module.save(root, ledger)
        raise DeskError(f'reply not sent: {error}') from None
    except Exception as error:  # timeout or a broken connection mid-send: outcome unknown
        raise Uncertain(f'reply outcome unknown ({error}); run check, and never resend on your own') from None
    reply['state'] = 'sent'
    ledger_module.save(root, ledger)
    return dict(result, status='sent')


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
    wanted, exact, partial, start = reply['reply_message_id'].strip('<>'), 0, 0, 0
    while True:
        page = json.loads(get('/api/v1/messages?' + urlencode({'start': start, 'limit': 200})))
        rows = page.get('messages') or []
        for row in rows:
            if (row.get('MessageID') or '').strip('<>') != wanted:
                continue
            to = [(a.get('Address') or '').casefold() for a in (row.get('To') or [])]
            if to == [reply['to'].casefold()] and row.get('Subject') == reply.get('subject_sent'):
                exact += 1
            else:
                partial += 1
        start += len(rows)
        if not rows or start >= page.get('total', 0):
            return exact, partial


def check(root: Path, *, order: str, mailpit: str, get=None) -> dict:
    """Read-only destination check. Only an exact match proves delivery; no match proves nothing."""
    default = mailpit_getter(mailpit)  # validates the endpoint even when a test supplies GET
    get = get or default
    ledger = ledger_module.load(root)
    _, entry = ledger_module.find(ledger, order)
    reply = entry.get('reply') or {}
    if not reply.get('reply_message_id'):
        return {'order': order, 'state': reply.get('state', 'none'), 'found': 0, 'note': 'no reply was attempted'}
    exact, partial = mailpit_matches(get, reply)
    if exact and reply['state'] == 'pending':
        reply['state'] = 'sent'
        ledger_module.save(root, ledger)
    result = {'order': order, 'message_id': reply['reply_message_id'], 'found': exact, 'partial': partial,
              'state': reply['state']}
    if reply['state'] == 'pending':
        result['note'] = ('delivery is still uncertain: not finding the reply does not prove it was not sent. '
                          'Do not resend; record a dependency for the Director or the owner')
    return result


def settle_not_sent(root: Path, *, order: str, owner_confirmed: bool = False, reference: str = '') -> dict:
    """Owner-only: release a pending reply for one resend after the owner says it was not delivered."""
    if not owner_confirmed or not reference.strip():
        raise DeskError('only the owner may declare an uncertain reply undelivered; pass --owner-confirmed with '
                        '--reference naming the owner instruction')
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
    out.add_argument('--body-file', required=True)
    out.add_argument('--smtp-host', required=True)
    out.add_argument('--smtp-port', required=True, type=int)
    out.add_argument('--dry-run', action='store_true', help='write the copy only; send nothing')
    look = commands.add_parser('check')
    look.add_argument('--order', required=True)
    look.add_argument('--mailpit', required=True)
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
                          body_file=args.body_file, smtp_host=args.smtp_host, smtp_port=args.smtp_port,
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
