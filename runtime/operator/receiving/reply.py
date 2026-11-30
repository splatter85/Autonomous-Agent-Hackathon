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
"pending" and is never retried automatically. SMTP acceptance is recorded as "accepted", not sent: the
server took the message; nothing yet shows what arrived.

Reply states: none, pending (reserved; SMTP outcome unknown), accepted (SMTP accepted; destination not
proven), sent (exactly one copy proven at the destination), duplicate (more than one proven copy; flagged,
never resent), not-sent (refused before delivery, or released by the owner).

check (numeric-loopback Mailpit over plain HTTP, no redirect) reads every Mailpit message with the reply's
Message-ID, raw, and proves one only when its actual From, To (one address, no Cc/Bcc), Subject, In-Reply-To
and References are the reply's own and its body hashes to the recorded body digest. It records "sent" only
for exactly one proven copy and no mismatching one, and then keeps that raw destination copy at
output/replies/ORDER-destination.eml. Finding nothing, or a message it cannot read, leaves the state as it
is. A mismatch in any header or the body is flagged for the owner and never proves anything; more than one
proven copy is "duplicate", flagged. check writes only the ledger and the destination copy. Only the owner
can release a pending or accepted reply for one resend: settle --not-sent --owner-confirmed --reference.
Until that resend, check still reads the destination for the settled attempt, and the resend itself first
runs check (it needs a Mailpit) and goes ahead only if nothing of that attempt is found. Any proven copy
revokes the release (sent; two are duplicate; one beside a mismatching or unreadable copy is accepted, still
unverified), keeping the settlement under settlement_revoked. The first proof of an attempt is also kept as
proven_delivery; settle then never releases that attempt again, even if the mailbox later shows nothing.
With no proven copy, a destination that cannot rule delivery out records release_contested, which later
checks never clear: send refuses until the owner settles again, which keeps the contest as history.
"""
import argparse
import hashlib
import http.client
import ipaddress
import json
import re
import smtplib
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import formatdate, getaddresses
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
    with smtplib.SMTP(host, port, timeout=10, local_hostname='localhost') as smtp:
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


# After SMTP acceptance send looks for the reply at the destination itself, a few times, under check's rules.
VERIFY_ATTEMPTS, VERIFY_DELAY = 3, 0.5


OBJECTIVES = 'current-objectives.json'   # the desk's one task record, written by ethos/objectives.py


def require_current_task(root: Path, order: str) -> None:
    """A reply goes out only for work the desk admitted: the current task must be this work order.

    Read-only, from DESK/current-objectives.json (objectives.py `current_task.order`, recorded as
    work-orders/NNNNNN/order.md). Anything unreadable or different refuses; nothing is sent.
    """
    record = root / OBJECTIVES
    want = f'work-orders/{order}/order.md'
    try:
        if record.is_symlink() or not record.is_file():
            raise ValueError('missing')
        data = json.loads(record.read_bytes())
        if not isinstance(data, dict) or data.get('schema') != 'ethos.current-objectives.v1':
            raise ValueError('unrecognized')
    except (OSError, ValueError):
        raise DeskError(f'no readable task record at {OBJECTIVES}; order {order} gets no reply until its task is '
                        f'admitted (objectives.py task --order {want}); nothing was sent') from None
    task = data.get('current_task')
    found = task.get('order') if isinstance(task, dict) else None
    if found != want:
        raise DeskError(f'order {order} is not the current task (current task order: {found or "none"}); a reply '
                        f'goes out only for the admitted task. Admit or resume its task first (objectives.py task '
                        f'--order {want}); nothing was sent')


def require_owner_send_allowed(root: Path) -> None:
    """Fail closed when an owner hold is active or the current Run record is unreadable."""
    record = root / OBJECTIVES
    try:
        if record.is_symlink() or not record.is_file():
            raise ValueError('missing')
        data = json.loads(record.read_bytes())
        run = data.get('run') if isinstance(data, dict) and data.get('schema') == 'ethos.current-objectives.v1' else None
        if not isinstance(run, dict) or run.get('owner_hold') is not False:
            raise ValueError('held or unknown')
    except (OSError, ValueError):
        raise DeskError('owner STOP is active or cannot be verified; no reply was sent') from None


def send(root: Path, *, order: str, to: str, from_address: str | None = None, smtp_host: str | None = None,
         smtp_port: int | None = None, dry_run: bool = False, transport=smtp_transport, mailpit: str | None = None,
         get=None) -> dict:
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
    if reply['state'] == ledger_module.NOT_POSSIBLE:
        raise DeskError(f'order {order} cannot be answered: {reply.get("reason")}. Its result stays in the output '
                        'folder; nothing was sent')
    if reply['state'] == ledger_module.NOT_REQUESTED:
        raise DeskError(f'order {order} gets no reply: {reply.get("reason")}. Its result stays in the output '
                        'folder; nothing was sent')
    done = _already(order, reply)
    if done:
        return done
    if reply['state'] == 'pending':
        raise Uncertain(f'an earlier reply for order {order} has an unknown outcome; run check before any retry')
    require_current_task(root, order)
    to = sandbox_address(to, 'recipient')
    if to.lower() != reply['to'].lower():
        raise DeskError(f'order {order} may be answered only to its original sender {reply["to"]}, not {to}')
    text = complete_order_text(root, order)
    target = ledger_module.reply_target(root, text, order)  # order + sender record
    if (target['to'], target['message_id']) != (reply['to'], reply['message_id']):
        raise DeskError(f'order {order} From:/Message-ID: no longer match the ledger; check the order and record')
    destination, why = ledger_module.reply_destination(root, order, text)  # recheck the captured veto before SMTP
    if destination != 'reply':
        raise DeskError(f'order {order} gets no reply: {why}. Its result stays in the output folder; nothing was sent')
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
    composed = message.get_content().replace('\r\n', '\n')
    if composed != body:   # check() hashes the body as composed and delivered, which must be the draft
        raise DeskError(f'composing the reply changed its body; nothing was sent for order {order}')
    data = message.as_bytes()
    copy = inside(root, Path('output') / 'replies' / f'{order}.eml', write=True)
    result = {'order': order, 'to': reply['to'], 'message_id': message['Message-ID'],
              'in_reply_to': reply['message_id'], 'copy': copy.relative_to(root).as_posix(),
              'body': draft.relative_to(root).as_posix()}
    if dry_run:
        # Under the lock and re-checked, so a dry run never overwrites the copy of a reservation made meanwhile.
        with ledger_module.locked(root):
            current_reply = ledger_module.find(ledger_module.load(root), order)[1]['reply']
            done, state = _already(order, current_reply), current_reply['state']
            if done:
                return done
            if state == 'pending':
                raise Uncertain(f'another reply for order {order} is in progress or has an unknown outcome; '
                                'run check before any retry')
            write_text(draft, body)
            write_bytes(copy, data)
        return dict(result, status='dry-run')
    # A retry of an owner-released reply first reads the destination for the released attempt (outside the
    # ledger lock, like check), and reserves only if that attempt is unchanged and nothing of it was found.
    require_owner_send_allowed(root)
    released = _released(reply)
    observed = _attempt(reply)
    if released:
        _confirm_release(root, order, observed, mailpit, get)
    # The reservation: under the ledger lock, re-read the ledger and record the reply as pending before any
    # SMTP. A second sender then finds it pending and refuses; a crash leaves it pending for the owner.
    with ledger_module.locked(root):
        ledger = ledger_module.load(root)
        record, entry = ledger_module.find(ledger, order)
        reply = entry['reply']
        done = _already(order, reply)
        if done:
            return done
        if reply['state'] == 'pending':
            raise Uncertain(f'another reply for order {order} is in progress or has an unknown outcome; run check '
                            'before any retry')
        if _released(reply) and (not released or _attempt(reply) != observed):
            raise DeskError(f'the reply for order {order} changed while the destination was read; nothing was '
                            'sent. Run send again')
        if entry['status'] not in ('new', 'revision') or record['current'] != order or \
                (target['to'], target['message_id']) != (reply['to'], reply['message_id']):
            raise DeskError(f'the ledger for order {order} changed while the reply was drafted; run send again')
        # What check() must later find in Mailpit before it may call this reply sent. ATTEMPT names this
        # reservation: an outcome or evidence for another attempt never settles it.
        attempt = uuid.uuid4().hex
        _archive_attempt(reply)
        reply.update(state='pending', attempt=attempt, reply_message_id=message['Message-ID'], copy=result['copy'],
                     subject_sent=message['Subject'], from_sent=from_address,
                     body_sha256=hashlib.sha256(composed.encode('utf-8')).hexdigest())
        ledger_module.save(root, ledger)
    write_text(draft, body)   # only the reserving sender writes the copies, so they are what was sent
    write_bytes(copy, data)
    try:
        require_owner_send_allowed(root)
    except DeskError:
        _record_state(root, order, 'not-sent', attempt)
        raise
    try:
        transport(host, port, from_address, [reply['to']], data)
    except (ConnectionRefusedError, smtplib.SMTPConnectError, smtplib.SMTPRecipientsRefused,
            smtplib.SMTPSenderRefused) as error:
        _record_state(root, order, 'not-sent', attempt)
        raise DeskError(f'reply not sent: {error}') from None
    except Exception as error:  # timeout or a broken connection mid-send: outcome unknown
        raise Uncertain(f'reply outcome unknown ({error}); run check, and never resend on your own') from None
    # SMTP acceptance is not delivery: only destination proof, under check's rules, records "sent".
    _record_state(root, order, 'accepted', attempt)
    return _verify_after_send(root, order, result, mailpit, get)


def _released(reply: dict) -> bool:
    """An owner settlement stands on this reply (a pre-ECH-6 one recorded only settled_by_owner)."""
    return reply['state'] == 'not-sent' and bool(reply.get('settled_from') or reply.get('settled_by_owner'))


def _confirm_release(root: Path, order: str, observed: tuple, mailpit, get) -> None:
    """Before a retry of an owner-released reply: run check for the released attempt. Only absent evidence
    lets the retry go ahead. Any proven copy revokes the release (check records it); a destination that
    cannot be read contests it. Raises, having sent nothing, in every other case."""
    try:
        endpoint = mailpit_endpoint(root, mailpit)
        mailpit_getter(endpoint)
    except DeskError as error:   # nothing was learned about the destination: refused, nothing recorded
        raise DeskError(f'order {order} was released by the owner, but there is no usable Mailpit to confirm '
                        f'that the released attempt never arrived ({error}); nothing was sent') from None
    try:
        checked = check(root, order=order, mailpit=endpoint, get=get)
    except (DeskError, OSError, http.client.HTTPException, ValueError) as error:
        _contest_release(root, order, observed, {'current_proof': 'unknown', 'proven': None, 'matched': None,
                                                 'error': str(error)})
        raise DeskError(f'order {order}: the destination could not be read before the retry ({error}); the '
                        'owner release is contested and nothing was sent') from None
    if checked['current_proof'] != 'absent':
        raise DeskError(f'order {order}: before the retry the destination shows the released attempt as '
                        f'{checked["current_proof"]} (proven copies: {checked["proven"]}; the reply is now '
                        f'{checked["state"]}); nothing was sent')


def _contest_record(current_proof: str, proven, matched, **extra) -> dict:
    return dict(current_proof=current_proof, proven=proven, matched=matched,
                at=datetime.now(timezone.utc).isoformat(timespec='seconds'), **extra)


def _contest_release(root: Path, order: str, observed: tuple, facts: dict) -> None:
    """Record that the destination could not rule out delivery of a released attempt; never overwrites."""
    with ledger_module.locked(root):
        ledger = ledger_module.load(root)
        reply = ledger_module.find(ledger, order)[1]['reply']
        if _attempt(reply) != observed or not _released(reply) or reply.get('release_contested'):
            return
        reply['release_contested'] = _contest_record(**facts)
        ledger_module.save(root, ledger)


def _verify_after_send(root: Path, order: str, result: dict, mailpit, get) -> dict:
    """Run check a few times (loopback Mailpit only, as check allows) for a reply SMTP has just accepted.
    "sent" only on unique proof; otherwise "accepted" with the next step. Never resends."""
    accepted = dict(result, status='accepted', note='accepted by the SMTP server but not yet proven at the '
                    'destination: run check; never resend')
    try:
        endpoint = mailpit_endpoint(root, mailpit)
    except DeskError:
        return accepted   # no Mailpit address recorded: the Worker runs check later
    checked = None
    for number in range(VERIFY_ATTEMPTS):
        if number:
            time.sleep(VERIFY_DELAY)
        try:
            checked = check(root, order=order, mailpit=endpoint, get=get)
        except (DeskError, OSError, http.client.HTTPException, ValueError) as error:
            return dict(accepted, check_error=str(error))
        if checked['state'] != 'accepted' or checked['flags'] or (checked.get('matched') or 0) > 0:
            break      # settled, flagged, or found but not provable: more waiting will not help
    if checked['state'] == 'sent' and checked.get('destination_copy'):
        return dict(result, status='sent', destination_copy=checked['destination_copy'])
    return dict(accepted, destination_state=checked['state'], flags=checked['flags'])


# What belongs to one attempt only: archived under previous_attempts when the owner-released reply is reserved
# again, so the retry starts with no settlement, late outcome, flag or destination evidence of its own.
PER_ATTEMPT = ('attempt', 'reply_message_id', 'subject_sent', 'from_sent', 'body_sha256', 'copy', 'state',
               'settled_from', 'settled_by_owner', 'late_outcomes', 'check_flags', 'destination',
               'settlement_revoked', 'release_contested', 'resolved_contests', 'previous_revocations',
               'proven_delivery')


def _archive_attempt(reply: dict) -> None:
    if not reply.get('attempt') and not reply.get('reply_message_id'):
        return    # nothing was attempted before
    previous = {field: reply[field] for field in PER_ATTEMPT if field in reply}
    reply.setdefault('previous_attempts', []).append(previous)
    for field in PER_ATTEMPT[PER_ATTEMPT.index('settled_from'):]:
        reply.pop(field, None)


def _already(order: str, reply: dict) -> dict | None:
    """The result for a reply that must never be sent again, or None when a send may go ahead. A release that
    check has contested is refused outright until the owner settles it again."""
    state, message_id = reply['state'], reply.get('reply_message_id')
    if state == 'not-sent' and reply.get('release_contested'):
        raise DeskError(f'the owner release of order {order} is contested: the destination could not rule out '
                        'delivery. Nothing is resent until the owner settles it again')
    if state == 'sent':
        return {'status': 'already-sent', 'order': order, 'message_id': message_id}
    if state == 'duplicate':
        return {'status': 'already-delivered', 'order': order, 'message_id': message_id,
                'note': 'more than one copy reached the destination; flagged for the owner. Never resend'}
    if state == 'accepted':
        return {'status': 'already-accepted', 'order': order, 'message_id': message_id,
                'note': 'the SMTP server accepted this reply; run check to verify it at the destination. Never resend'}
    if reply.get('proven_delivery'):   # recorded proof outlasts any later state, e.g. a pre-DATA refusal of a retry
        return {'status': 'already-delivered', 'order': order, 'message_id': message_id,
                'note': f'check once proved this attempt delivered (state now {state}); flagged for the owner. Never resend'}
    return None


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
ATTEMPT = ('attempt', 'reply_message_id', 'body_sha256', 'to', 'subject_sent', 'message_id', 'from_sent')
RAW_READ_WORKERS = 6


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
    # Each call connects independently to this validated numeric loopback origin.
    # A caller-injected getter is serial unless it explicitly supports overlap.
    get.parallel_raw_reads = True
    return get


def mailpit_matches(get, reply: dict) -> tuple[int, int]:
    """Summary-only matching, kept for calendar/invite.py; reply.check classifies by raw message instead.
    (exact, partial): Mailpit messages matching the reply's Message-ID AND recipient AND subject, and
    messages with only the Message-ID (which prove nothing)."""
    exact, partial = mailpit_rows(get, reply)
    return len(exact), partial


def mailpit_rows(get, reply: dict) -> tuple[list, int]:
    """mailpit_matches with the exact rows themselves."""
    exact, others = mailpit_id_rows(get, reply)
    return exact, len(others)


def mailpit_id_rows(get, reply: dict) -> tuple[list, list]:
    """Every Mailpit row with the reply's Message-ID: (rows whose listed To and Subject also match, the others)."""
    wanted, exact, others, start = reply['reply_message_id'].strip('<>'), [], [], 0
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
                others.append(row)
        start += len(rows)
        if not rows or start >= page.get('total', 0):
            return exact, others


def mailpit_listing(get) -> tuple[list, str | None]:
    """Every row Mailpit lists, and None, or the rows read and why the listing cannot be trusted as complete
    (a malformed page, no total, a total that changes, or more or fewer rows than the total)."""
    rows, start, total = [], 0, None
    while True:
        try:
            page = json.loads(get('/api/v1/messages?' + urlencode({'start': start, 'limit': 200})))
        except (json.JSONDecodeError, UnicodeDecodeError):   # transport errors (DeskError, OSError) propagate
            return rows, 'a listing page is not JSON'
        if not isinstance(page, dict) or not isinstance(page.get('messages'), list) \
                or not all(isinstance(row, dict) for row in page['messages']):
            return rows, 'a listing page is malformed'
        reported = page.get('total')
        if not isinstance(reported, int) or isinstance(reported, bool) or reported < 0:
            return rows, 'the listing gives no total'
        if total is not None and reported != total:
            return rows, 'the listing total changed while it was read'
        total = reported
        rows += page['messages']
        start += len(page['messages'])
        if start == total:
            return rows, None
        if start > total:
            return rows, f'the listing holds more messages ({start}) than its total ({total})'
        if not page['messages']:
            return rows, f'the listing ended after {start} of {total} messages'


def mailpit_raw(get, row: dict) -> bytes | None:
    """The raw message Mailpit holds for ROW (the message-detail route /api/v1/message/ID/raw, as the inbox
    reads it), or None when it cannot be read."""
    row_id = row.get('ID')
    if not isinstance(row_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', row_id):
        return None
    try:
        raw = get('/api/v1/message/' + quote(row_id, safe='') + '/raw')
    except (DeskError, OSError, http.client.HTTPException, LookupError, ValueError, TypeError, AttributeError):
        return None
    return raw if isinstance(raw, bytes) else None


def _body_sha256(message) -> str | None:
    try:
        body = message.get_content()
    except (LookupError, ValueError, TypeError, AttributeError):
        return None
    if not isinstance(body, str):
        return None
    return hashlib.sha256(body.replace('\r\n', '\n').encode('utf-8')).hexdigest()


def mailpit_body_sha256(get, row: dict) -> str | None:
    """The SHA-256 of the text body Mailpit holds for ROW, read from its raw message, with line ends as
    drafted. None when it cannot be read."""
    raw = mailpit_raw(get, row)
    try:
        return None if raw is None else _body_sha256(message_from_bytes(raw, policy=policy.default))
    except (LookupError, ValueError, TypeError, AttributeError):
        return None


def _one(message, name: str) -> str | None:
    """The single value of header NAME with folding whitespace collapsed; None when absent or repeated."""
    values = message.get_all(name) or []
    return ' '.join(str(values[0]).split()) if len(values) == 1 else None


def _addresses(message, name: str) -> list:
    return [address.casefold() for _, address in getaddresses([str(v) for v in message.get_all(name) or []])]


def destination_checks(raw: bytes, reply: dict, expected_from: str | None) -> dict | None:
    """Each fact the destination copy must show, True or False (None: cannot be told), or None when the raw
    message cannot be parsed. The actual From, To, Subject, In-Reply-To and References and the body digest."""
    try:
        message = message_from_bytes(raw, policy=policy.default)
        thread = reply['message_id']
        return {
            'Message-ID': _one(message, 'Message-ID') == reply['reply_message_id'],
            'From': None if not expected_from else _addresses(message, 'From') == [expected_from.casefold()],
            'To': _addresses(message, 'To') == [reply['to'].casefold()]
                  and not any(message.get_all(h) for h in ('Cc', 'Bcc', 'Resent-To', 'Resent-Cc', 'Resent-Bcc')),
            'Subject': _one(message, 'Subject') == ' '.join(str(reply.get('subject_sent') or '').split()),
            'In-Reply-To': _one(message, 'In-Reply-To') == thread,
            'References': _one(message, 'References') == thread,
            'body': (lambda digest: None if digest is None else digest == reply.get('body_sha256'))(_body_sha256(message)),
        }
    except (LookupError, ValueError, TypeError, AttributeError, UnicodeError):
        return None


HEADER_LINE = re.compile(rb'[!-9;-~]+:.*|[ \t].*', re.DOTALL)   # "Name: value", or a folded continuation
THREAD_HEADERS = ('In-Reply-To', 'References')


def raw_identity(raw: bytes | None, wanted: str) -> str | None:
    """'ours' when RAW cleanly parses with WANTED as its single Message-ID, 'other' when it cleanly parses with
    one different Message-ID (or none) and WANTED appears nowhere but in its thread headers, and None when it
    cannot be classified: unreadable, any header-block or header defect, more than one Message-ID, or WANTED
    appearing anywhere it is not the parsed Message-ID or a thread reference (it could be a hidden copy).

    A message whose raw bytes do not contain WANTED's token at all is 'other' before any defect check: it
    cannot be the reply or a copy of it, so one malformed unrelated email never holds the delivery check."""
    if raw is None:
        return None
    if wanted.strip('<>').encode('utf-8', 'replace') not in raw:
        return 'other'
    head = re.split(rb'\r?\n\r?\n', raw, maxsplit=1)[0]
    lines = re.split(rb'\r?\n', head)
    if not lines or not all(HEADER_LINE.fullmatch(line) for line in lines) or lines[0][:1] in (b' ', b'\t'):
        return None
    try:
        message = message_from_bytes(raw, policy=policy.default)
        if message.defects:
            return None
        values = {name: [' '.join(str(v).split()) for v in message.get_all(name) or []]
                  for name in ('Message-ID',) + THREAD_HEADERS}
        if any(getattr(v, 'defects', None) for name in message.keys() for v in message.get_all(name) or []):
            return None
    except (LookupError, ValueError, TypeError, AttributeError, UnicodeError):
        return None
    ids = values['Message-ID']
    if len(ids) > 1:
        return None
    token = wanted.strip('<>').encode('utf-8', 'replace')
    in_thread = sum(value.count(wanted.strip('<>')) for name in THREAD_HEADERS for value in values[name])
    if ids == [wanted]:
        return 'ours' if raw.count(token) == 1 + in_thread else None
    return 'other' if raw.count(token) == in_thread else None


def _read_raw_rows(get, rows):
    if not getattr(get, 'parallel_raw_reads', False) or len(rows) <= 1:
        for row in rows:
            yield row, mailpit_raw(get, row)
        return
    # Concurrency helps busy local inboxes, but there is intentionally no
    # cross-check cache: the listing ID is not authenticated raw identity.
    with ThreadPoolExecutor(max_workers=RAW_READ_WORKERS, thread_name_prefix='reply-proof') as pool:
        for offset in range(0, len(rows), RAW_READ_WORKERS):
            block = rows[offset:offset + RAW_READ_WORKERS]
            for row, raw in zip(block, pool.map(lambda candidate: mailpit_raw(get, candidate), block)):
                yield row, raw


def destination_evidence(get, reply: dict, expected_from: str | None) -> dict:
    """What the destination shows for REPLY, classified by each message's raw Message-ID (the listing's
    summary ID is not trusted). 'held' names why the count is unknown: an incomplete listing, or a message
    whose identity, or one of whose facts, cannot be read. Proven copies carry their raw bytes."""
    rows, held = mailpit_listing(get)
    found, proven, mismatched, unclassified, unknown, body_verified = 0, [], [], 0, 0, 0
    for row, raw in _read_raw_rows(get, rows):
        identity = raw_identity(raw, reply['reply_message_id'])
        if identity is None:
            unclassified += 1
            continue
        if identity == 'other':
            continue          # cleanly parsed, and another message
        found += 1
        checks = destination_checks(raw, reply, expected_from)
        if checks is None:
            unknown += 1
            continue
        body_verified += checks['body'] is True
        wrong = [name for name, ok in checks.items() if ok is False]
        if wrong:
            mismatched.append(wrong)
        elif all(checks.values()):
            proven.append((row, raw))
        else:
            unknown += 1    # a fact that cannot be told (no recorded From): proves nothing, flags nothing
    if held is None and unclassified:
        held = f'{unclassified} message(s) at the destination could not be read or identified'
    if held is None and unknown:
        held = f'{unknown} copy(ies) of the reply could not be fully read'
    if held:
        status = 'held'
    elif mismatched:
        status = 'mismatch'
    elif not proven:
        status = 'none'
    else:
        status = 'unique' if len(proven) == 1 else 'duplicate'
    return {'status': status, 'held': held, 'found': None if held else found, 'proven': proven,
            'mismatched': mismatched, 'unclassified': unclassified, 'body_verified': body_verified,
            'listed': len(rows)}


DESTINATION_COPY = 'output/replies/{order}-destination.eml'


def verified_destination_copy(root: Path, order: str, reply: dict) -> str | None:
    """The sealed unique raw copy still proves this exact attempt, or no proof."""
    dest = reply.get('destination')
    path = DESTINATION_COPY.format(order=order)
    if (reply.get('state') != 'sent' or not reply.get('attempt') or not isinstance(dest, dict)
            or dest.get('unique') is not True or dest.get('count') != 1
            or dest.get('status') != 'unique' or dest.get('copy') != path):
        return None
    try:
        with inside(root, path).open('rb') as stream:
            raw = stream.read(1_048_577)
        if not 0 < len(raw) <= 1_048_576 or hashlib.sha256(raw).hexdigest() != dest.get('sha256'):
            return None
        if raw_identity(raw, reply['reply_message_id']) != 'ours':
            return None
        checks = destination_checks(raw, reply, reply.get('from_sent'))
    except (KeyError, OSError, ValueError, TypeError):
        return None
    return path if checks and all(checks.values()) else None
# States check may settle from destination evidence. "sent" with no destination record is a reply recorded
# sent before ECH-6 (SMTP acceptance only): check may add proof to it, never take it back to resendable.
CHECKABLE = ('pending', 'accepted', 'sent')


CURRENT_PROOF = {'unique': 'verified', 'duplicate': 'duplicate', 'mismatch': 'mismatch', 'none': 'absent',
                 'held': 'unknown'}


def check(root: Path, *, order: str, mailpit: str | None = None, get=None) -> dict:
    """Destination check. Only exactly one message proven by its actual headers and body, in a complete
    listing where every message could be identified, records "sent"; two proven copies are a duplicate; a
    mismatch is flagged and proves nothing; anything unreadable holds the result with the count unknown.

    The ledger state is history (what SMTP and earlier checks established; it never becomes resendable).
    reply.destination is the latest evidence: a later check that contradicts an earlier unique proof, or
    cannot read the destination, replaces it with a non-unique record and flags it for the owner."""
    # An explicit --mailpit is the operator's own argument: a malformed one is refused before anything is read.
    # The configured default (DESK/mail.json) is part of the destination: if it is missing or invalid, an
    # earlier proof can no longer be confirmed, so it is demoted like any other unreadable destination.
    default, endpoint_error = None, None
    if mailpit is not None:
        default = mailpit_getter(mailpit)   # validates the endpoint even when a test supplies GET
    else:
        try:
            default = mailpit_getter(mailpit_endpoint(root, None))
        except DeskError as error:
            endpoint_error = error
    get = get or default
    _, entry = ledger_module.find(ledger_module.load(root), order)
    reply = entry.get('reply') or {}
    if not reply.get('reply_message_id'):
        if endpoint_error:
            raise endpoint_error
        return {'order': order, 'state': reply.get('state', 'none'), 'found': 0, 'proven': 0, 'matched': 0,
                'current_proof': 'absent', 'note': 'no reply was attempted'}
    observed = _attempt(reply)   # the attempt this evidence is about
    if endpoint_error:
        _demote_on_error(root, order, observed, endpoint_error)   # recorded first; the error still reaches the caller
        raise endpoint_error
    expected_from = reply.get('from_sent') or desk_mailbox(root)   # a pre-ECH-6 reservation recorded no From
    try:
        evidence = destination_evidence(get, reply, expected_from)
    except (DeskError, OSError, http.client.HTTPException) as error:
        _demote_on_error(root, order, observed, error)   # recorded first; the error still reaches the caller
        raise
    proven, status = evidence['proven'], evidence['status']
    flags = list(dict.fromkeys(f'a message with this reply\'s Message-ID differs at the destination in: '
                               f'{", ".join(wrong)}' for wrong in evidence['mismatched']))
    if len(proven) > 1:
        flags.append(f'the reply was delivered {len(proven)} times')
    outcome = {'unique': 'sent', 'duplicate': 'duplicate'}.get(status)
    copy_path = DESTINATION_COPY.format(order=order)
    with ledger_module.locked(root):
        ledger = ledger_module.load(root)
        reply = ledger_module.find(ledger, order)[1]['reply']
        current = _attempt(reply) == observed   # reserved again while Mailpit was read: apply nothing
        before = reply.get('destination') or {}
        proven_before = before.get('unique') or before.get('superseded_copy')   # proof, current or demoted
        if current and proven_before and status in ('held', 'mismatch', 'duplicate', 'none'):
            flags.append('the earlier unique destination proof no longer holds: '
                         + (evidence['held'] or {'mismatch': 'a mismatching copy', 'duplicate': 'a second copy',
                                                 'none': 'the reply is no longer found'}[status])
                         + '; the reply is not reported as sent until a check proves it again')
        # An owner settlement of this same attempt rests on "not delivered" (re-reservation archives it, so a
        # settlement here is always this attempt's; a pre-ECH-6 release recorded only settled_by_owner). Once
        # any copy of the attempt is proven delivered, whatever else the destination shows, nothing is resent:
        # the release is revoked, to sent or duplicate, or to accepted (still unverified) when the proven copy
        # sits beside a mismatching or unreadable one. When no copy is proven and the destination cannot rule
        # delivery out (unknown, or only mismatching copies) the release is contested: a lasting record that
        # later checks never clear, and send refuses until the owner settles again.
        settled = current and reply['state'] == 'not-sent' and bool(reply.get('settled_from')
                                                                    or reply.get('settled_by_owner'))
        contest = False
        if settled and proven and not outcome:
            outcome = 'accepted'
        elif settled and not proven and status in ('mismatch', 'held'):
            flags.append('the owner release of this reply is contested: '
                         + (evidence['held']
                            or "a copy with this reply's Message-ID was delivered with other content")
                         + '; nothing is resent until the owner settles it again')
            contest = 'release_contested' not in reply
            if contest:
                reply['release_contested'] = _contest_record(CURRENT_PROOF[status], len(proven), evidence['found'])
        # The first positive proof of this attempt is kept for good (settle reads it); destination, flags and
        # counts are latest evidence and are overwritten. A refusal before DATA is never reopened.
        prove = (current and bool(proven) and not reply.get('proven_delivery')
                 and (reply['state'] != 'not-sent' or settled))
        if prove:
            reply['proven_delivery'] = {'proven': len(proven), 'matched': evidence['found'], 'evidence': status,
                                        'at': datetime.now(timezone.utc).isoformat(timespec='seconds')}
        changed = current and (contest or prove or reply.get('check_flags', []) != flags)
        already = reply['state'] == 'sent' and before.get('unique')
        if current and outcome and (reply['state'] in CHECKABLE or settled) and not (outcome == 'sent' and already):
            if settled:
                reply['settlement_revoked'] = {'settled_from': reply.pop('settled_from', None),
                                               'settled_by_owner': reply.pop('settled_by_owner', None),
                                               'evidence': status, 'proven': len(proven),
                                               'matched': evidence['found']}
                if 'release_contested' in reply:
                    reply['settlement_revoked']['release_contested'] = reply.pop('release_contested')
                flags.append('the owner release of this reply is revoked: the destination shows this attempt '
                             + {'sent': 'delivered once', 'duplicate': f'delivered {len(proven)} times',
                                'accepted': 'delivered, though not provably once'}[outcome]
                             + '; never resend')
            destination = {'unique': outcome == 'sent', 'count': len(proven), 'status': status,
                           'mailpit_ids': [row.get('ID') for row, _ in proven]}
            if outcome == 'sent':
                (_, raw), = proven
                write_bytes(inside(root, copy_path, write=True), raw)   # the raw destination copy, as delivered
                destination.update(copy=copy_path, sha256=hashlib.sha256(raw).hexdigest())
            reply['state'], reply['destination'], changed = outcome, destination, True
        elif current and proven_before and status in ('held', 'mismatch', 'none'):
            # Demote what is reported; the state (history) stays, so nothing becomes resendable.
            demoted = {'unique': False, 'count': evidence['found'], 'status': status,
                       'superseded_copy': before.get('copy') or before.get('superseded_copy')}
            changed = changed or demoted != before
            reply['destination'] = demoted
        if changed:
            reply['check_flags'] = flags
            ledger_module.save(root, ledger)
    # found counts copies proven now, and is None whenever the result is not a clean count (unknown, or a
    # mismatch beside any proven copy), so it never reads as verification; proven and matched keep the counts.
    # current_proof names what the destination shows now, whatever the (historical) state.
    result = {'order': order, 'message_id': reply['reply_message_id'],
              'found': None if status in ('held', 'mismatch') else len(proven), 'proven': len(proven),
              'matched': evidence['found'],
              'current_proof': CURRENT_PROOF[status],
              'partial': len(evidence['mismatched']), 'body_verified': evidence['body_verified'],
              'verified': len(proven), 'unclassified': evidence['unclassified'], 'held': bool(evidence['held']),
              'state': reply['state'], 'flags': flags}
    destination = reply.get('destination') or {}
    if reply['state'] == 'sent' and destination.get('unique') and destination.get('copy'):
        result['destination_copy'] = destination['copy']
    notes = []
    if evidence['held']:
        notes.append(f'The destination could not be fully read ({evidence["held"]}), so the number of copies is '
                     'unknown.')
    if reply['state'] in ('pending', 'accepted') or (evidence['held'] and 'destination_copy' not in result):
        notes.append('Delivery is still uncertain: not finding the reply, or not being able to read it, does not '
                     'prove it was not sent. Do not resend; record a dependency for the Director or the owner.')
    if flags:
        notes.append('Flagged for the owner: ' + '; '.join(flags) + '.')
    if notes:
        result['note'] = ' '.join(notes)
    if not current:
        result.pop('destination_copy', None)
        result.update(found=None, proven=None, matched=None, current_proof='unknown', partial=0, body_verified=0, verified=0,
                      unclassified=0, held=True, flags=[], note=(
            'the reply was reserved again while Mailpit was read, so this evidence was about an earlier attempt and '
            'was not applied. Run check again; do not resend'))
    return result


def _demote_on_error(root: Path, order: str, observed: tuple, error: Exception) -> None:
    """The destination could not be read at all: an earlier unique proof is no longer current evidence. The
    state (history) is kept, so the reply never becomes resendable."""
    with ledger_module.locked(root):
        ledger = ledger_module.load(root)
        reply = ledger_module.find(ledger, order)[1]['reply']
        before = reply.get('destination') or {}
        if _attempt(reply) != observed or not (before.get('unique') or before.get('superseded_copy')):
            return
        reply['destination'] = {'unique': False, 'count': None, 'status': 'unknown',
                                'superseded_copy': before.get('copy') or before.get('superseded_copy')}
        reply['check_flags'] = [f'the earlier unique destination proof no longer holds: the destination could not '
                                f'be read ({error}); the reply is not reported as sent until a check proves it again']
        ledger_module.save(root, ledger)


def settle_not_sent(root: Path, *, order: str, owner_confirmed: bool = False, reference: str = '') -> dict:
    """Owner-only: release a pending or SMTP-accepted (unverified) reply for one resend after the owner says it
    was not delivered, or re-confirm a release that check contested. A reply proven at the destination (sent,
    duplicate) is never released, and neither is any attempt check has once proven delivered (proven_delivery,
    or a revocation with proven copies): a mailbox that later shows nothing never erases a proven delivery."""
    if not owner_confirmed or not reference.strip():
        raise DeskError('only the owner may declare an uncertain reply undelivered; pass --owner-confirmed with '
                        '--reference naming the owner instruction')
    with ledger_module.locked(root):
        ledger = ledger_module.load(root)
        _, entry = ledger_module.find(ledger, order)
        reply = entry.get('reply') or {}
        contested = reply.get('state') == 'not-sent' and reply.get('release_contested')
        if reply.get('state') not in ('pending', 'accepted') and not contested:
            raise DeskError(f'order {order} reply is {reply.get("state", "none")}, not pending or accepted')
        # Positive proof recorded for this attempt is durable (all of these are per attempt: a new reservation
        # archives them), so the owner's settle never opens a resend for it.
        revocations = [reply.get('settlement_revoked') or {}] + list(reply.get('previous_revocations') or [])
        if reply.get('proven_delivery') or any((revoked.get('proven') or 0) >= 1 for revoked in revocations):
            raise DeskError(f'order {order} reply: a copy of this attempt was proven delivered at the destination, '
                            'so it is never released for a resend, even if the mailbox no longer shows it')
        if contested:   # the owner settles again after the contest: it is kept as history, then cleared
            reply.setdefault('resolved_contests', []).append(dict(reply.pop('release_contested'),
                                                                  settled_by_owner=reply.get('settled_by_owner')))
        else:
            if reply.get('settlement_revoked'):   # an earlier revocation stays on record
                reply.setdefault('previous_revocations', []).append(reply.pop('settlement_revoked'))
            reply['settled_from'] = reply['state']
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
