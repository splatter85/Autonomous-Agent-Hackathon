"""Send the judge sample: one synthetic supplier shipment email with a packing slip, through Mailpit.

  python -B setup/sample.py --desk DESK [--dry-run]     put the owner records in place and send the email
  python -B setup/sample.py --desk DESK --check         read-only: how far the sample has got

The case is checks/operator/s3-mail-761-case (the same data as the live Stage 3 run S3-MAIL-761):
purchase order PO-OP3-761, shipment SH-OP3-761, five items. Its files are verified against the case's
SHA256SUMS and copied byte for byte: the purchase order and dock count to DESK/records/PO-OP3-761/, the
packing slip as the email attachment. The email comes from dispatch@kestrel-fasteners.test, a domain
setup/enroll.py lists as known-external in DESK/owner/sender-policy.json. No web research is needed.

The inbox watcher must be running (`inbox.py ... watch`, not `scan`): the Worker's reply is sent From the
desk mailbox that the watcher records in DESK/.inbox-watch.json, and this script sends To that mailbox.
SMTP goes only to the loopback Mailpit named in DESK/mail.json (written by Setup.cmd).
"""
import argparse
import hashlib
import ipaddress
import json
import smtplib
import sys
import uuid
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
from shown_path import shown_path  # noqa: E402
CASE = REPO / 'checks' / 'operator' / 's3-mail-761-case'
PO, SHIPMENT = 'PO-OP3-761', 'SH-OP3-761'
SLIP = 'mail/packing-slip-SH-OP3-761.csv'
OWNER_RECORDS = ('owner-records/purchase-order.csv', 'owner-records/dock-count.csv')
SENDER = 'dispatch@kestrel-fasteners.test'
REPORT = f'output/receiving-report-{PO}.md'
BODY = f"""Hello,

Shipment {SHIPMENT} against your purchase order {PO} left our warehouse and should be with you now.
The packing slip is attached (CSV).

Please let us know if anything does not match what you received.

Kestrel Fasteners dispatch
(synthetic test message for the Agentware receiving desk sample)
"""


class SampleError(Exception):
    pass


def verified_case() -> dict[str, bytes]:
    """{relative name: bytes} for every file in SHA256SUMS, each checked against its digest."""
    files = {}
    for line in (CASE / 'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.lstrip('*')
        data = (CASE / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SampleError(f'{name} does not match SHA256SUMS; restore {CASE.relative_to(REPO).as_posix()}')
        files[name] = data
    if set(files) != {SLIP, *OWNER_RECORDS}:
        raise SampleError('the sample case does not hold the expected three files')
    return files


def read_json(path: Path, what: str) -> dict:
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        raise SampleError(f'{shown_path(path)} is missing: {what}') from None
    except (OSError, ValueError) as exc:
        raise SampleError(f'{shown_path(path)} cannot be read: {exc}') from None
    if not isinstance(data, dict):
        raise SampleError(f'{shown_path(path)} is not a JSON object')
    return data


def desk_mailbox(desk: Path) -> str:
    watch = read_json(desk / '.inbox-watch.json',
                      'start the inbox watcher first (inbox.py --root DESK --mailpit URL --mailbox ADDRESS watch); '
                      'the reply From address comes from it, and `scan` does not record one')
    mailbox = watch.get('mailbox')
    if not isinstance(mailbox, str) or '@' not in mailbox:
        raise SampleError('the inbox watcher recorded no mailbox: start it with --mailpit (watch, not scan)')
    return mailbox


def smtp_endpoint(desk: Path) -> tuple[str, int, str]:
    mail = read_json(desk / 'mail.json', 'run Setup.cmd (with Docker) so it starts Mailpit and writes this file')
    host, port, http = mail.get('smtp_host'), mail.get('smtp_port'), mail.get('mailpit_http', '')
    try:
        loopback = host == 'localhost' or ipaddress.ip_address(str(host)).is_loopback
    except ValueError:
        loopback = False
    if not loopback or type(port) is not int:
        raise SampleError(f'mail.json names {host!r}:{port!r}; only a loopback Mailpit is allowed')
    return host, port, http


def place_records(desk: Path, files: dict, dry_run: bool) -> list[str]:
    folder = desk / 'records' / PO
    done = []
    for name in OWNER_RECORDS:
        target = folder / Path(name).name
        if target.exists():
            if target.read_bytes() != files[name]:
                raise SampleError(f'{shown_path(target, desk)} exists with other content; use a fresh desk')
            done.append(f'kept {shown_path(target, desk)} (same bytes)')
            continue
        done.append(f'{"would copy" if dry_run else "copied"} {name} -> {shown_path(target, desk)}')
        if not dry_run:
            folder.mkdir(parents=True, exist_ok=True)
            with open(target, 'xb') as handle:
                handle.write(files[name])
    return done


def build_message(mailbox: str, slip: bytes) -> EmailMessage:
    message = EmailMessage()
    message['From'] = f'Kestrel Fasteners dispatch <{SENDER}>'
    message['To'] = mailbox
    message['Subject'] = f'Shipment {SHIPMENT} for {PO}: packing slip'
    message['Date'] = formatdate(localtime=True)
    message['Message-ID'] = f'<judge-sample-761-{uuid.uuid4().hex[:12]}@kestrel-fasteners.test>'
    message.set_content(BODY)
    message.add_attachment(slip, maintype='text', subtype='csv', filename=Path(SLIP).name)
    return message


def captured(desk: Path) -> list[tuple[str, str]]:
    """Captured items (folder, number) whose email names the sample purchase order."""
    numbers = []
    for folder in ('inbox', 'originals', 'no-work'):
        for item in sorted((desk / folder).glob('[0-9]*')):
            try:
                if PO in (item / 'message.eml').read_text(encoding='utf-8', errors='replace'):
                    numbers.append((folder, item.name))
            except OSError:
                continue
    return numbers


def check(desk: Path) -> int:
    """Read-only progress report for the sample."""
    rows = []
    records = all((desk / 'records' / PO / Path(n).name).is_file() for n in OWNER_RECORDS)
    rows.append(('owner records in records/' + PO, records))
    numbers = captured(desk)
    rows.append(('email captured: ' + (', '.join(f'{f}/{n}' for f, n in numbers) or 'not yet'), bool(numbers)))
    orders = [n for _, n in numbers if (desk / 'work-orders' / n / 'order.md').is_file()]
    rows.append(('Intake work order: ' + (', '.join(f'work-orders/{n}/order.md' for n in orders) or 'not yet'), bool(orders)))
    rows.append((f'receiving report {REPORT}', (desk / REPORT).is_file()))
    replies = [f'output/replies/{n}.eml' for n in orders if (desk / 'output' / 'replies' / f'{n}.eml').is_file()]
    rows.append(('reply copy: ' + (', '.join(replies) or 'not yet'), bool(replies)))
    closed = []
    try:
        record = json.loads((desk / 'current-objectives.json').read_bytes())
        for task in record.get('closed_tasks') or []:
            parts = str(task.get('order') or '').split('/') if isinstance(task, dict) else []
            if len(parts) == 3 and parts[1] in orders:
                closed.append(task.get('id'))
    except (OSError, ValueError, AttributeError):
        pass
    rows.append(('Worker task closed: ' + (', '.join(map(str, closed)) or 'not yet'), bool(closed)))
    for text, ok in rows:
        print(f'  [{"x" if ok else " "}] {text}')
    finished = all(ok for _, ok in rows)
    print('SAMPLE COMPLETE: read the report and the reply, then check the reply in Mailpit.' if finished else
          'Not finished yet: the roles take a few minutes. Also see monitor.py --status.')
    return 0 if finished else 3


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--desk', required=True, type=Path)
    ap.add_argument('--dry-run', action='store_true', help='show what would be copied and sent; send nothing')
    ap.add_argument('--check', action='store_true', help='read-only progress report')
    ap.add_argument('--again', action='store_true',
                    help='send the sample even though the desk already captured one (makes a second work item)')
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # Hermes prints symbols a cp1252 console cannot show
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')
    desk = args.desk.resolve()
    try:
        if not (desk / 'role-bindings.json').is_file():
            raise SampleError(f'{shown_path(desk)} is not an enrolled desk (no role-bindings.json); '
                              'run Setup.cmd and setup/enroll.py first')
        if args.check:
            return check(desk)
        earlier = captured(desk)
        if earlier and not args.again:
            raise SampleError(f'the desk already captured the sample ({", ".join(f"{f}/{n}" for f, n in earlier)}); '
                              'follow it with --check, or pass --again to send a second one')
        try:
            if 'Remain in standby' in (desk / 'AGENTS.md').read_text(encoding='utf-8', errors='replace'):
                print('WARNING: this desk has held (standby) role notes, so the roles will not act on the sample. '
                      'Run setup/enroll.py --desk DESK --resume --qualified-notes first (see README).')
        except OSError:
            pass
        files = verified_case()
        host, port, http = smtp_endpoint(desk)
        mailbox = desk_mailbox(desk)
        for line in place_records(desk, files, args.dry_run):
            print(line)
        message = build_message(mailbox, files[SLIP])
        print(f'{"would send" if args.dry_run else "sending"}: {message["Subject"]!r} from {SENDER} to {mailbox} '
              f'via {host}:{port}, Message-ID {message["Message-ID"]}')
        if not args.dry_run:
            with smtplib.SMTP(host, port, timeout=30) as smtp:
                smtp.send_message(message)
        py = f'"{shown_path(sys.executable)}" -B'
        d = shown_path(desk)
        tilde = ('\n(~ stands for your user profile folder.)' if any(
            x.startswith('~') for x in (py[1:], d, shown_path(__file__))) else '')
        print(f"""
{'DRY RUN: nothing was copied or sent.' if args.dry_run else 'SENT.'} What happens next (a few minutes with the default model):
  the watcher captures the email as inbox/NNNNNN; the monitor wakes Intake, which writes
  work-orders/NNNNNN/order.md; the monitor wakes the Worker, which writes {REPORT},
  replies in the same thread (copy in output/replies/NNNNNN.eml) and closes its task.
Check progress : {py} "{shown_path(__file__)}" --desk "{d}" --check
Monitor status : {py} "{shown_path(REPO / 'runtime/ethos/monitor.py')}" --root "{d}" --status
Mailpit web UI : {http or '(see DESK/mail.json)'}  (the email and the Worker's reply, threaded)
Expected data  : the purchase order, dock count and slip disagree on several items; the report should
                 list each difference without deciding what to do about it.{tilde}""")
        return 0
    except (SampleError, OSError, smtplib.SMTPException) as exc:
        print(f'SAMPLE FAILED: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
