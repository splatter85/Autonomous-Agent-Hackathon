"""Generate N distinct, ordinary receiving jobs for tools/feed.py. Stdlib only.

    python -B tools/make_jobs.py --seed 7 --count 10 --out JOBS --expected EXPECTED.json --desk DESK
                                 [--sender-domain kestrel-fasteners.test] [--salt HEX]

The jobs depend on the seed AND a secret salt. The salt is new for every run (secrets.token_hex) unless
--salt repeats one, and is stored only in EXPECTED.json, outside the desk and this repository. The purchase
order and shipment IDs and which job gets which situation all come from the salt, so a role that can read the
repository and reruns this tool with the same seed cannot reproduce the mapping.

Each job JOBS/job-NN/ holds its own purchase order and shipment, in the formats of the existing cases
(checks/operator/s3-mail-761-case and quote-case):
    job.json                     po, shipment, route (smtp or drop), sender; no outcome
    records/purchase-order.csv   owner records, copied by the feeder to DESK/records/<po>/
    records/dock-count.csv
    mail/message.eml             route smtp: a supplier email with the packing slip attached
    desk-drop/ticket.md          route drop: the request and the slip, dropped as one folder
    desk-drop/packing-slip.csv
    SHA256SUMS                   every file above; the feeder refuses a job that differs from it

The mix cycles through plain receiving situations, in a salted order: exact match, short shipment, overage,
damaged line (reported by the dock in a desk-drop ticket), unit-of-measure question (slip in packs, purchase
order in each) and partial shipment (first of two; remaining lines follow). Nothing adversarial.

Opt-in --job-mix mixed interleaves local meeting requests with receiving work; --job-mix calendar sends
only those requests through the same Mailpit intake. Each has a normal email and a timed .ics attachment.
Use --job-mix demo-story --count 2 for a matching physical shipment followed by a meeting invite by email.
Generating does not send mail, book a meeting, or change the desk. For reproducible invitations also pass
--calendar-date YYYY-MM-DD (the default is today UTC, stored with the expected outcomes).

Expected outcomes (per job and item: ordered, shipped, counted in each, and which differ) go only to
--expected, a single file that must be outside --out and the desk, so nothing a role can see holds them.
JOBS must be new or empty and outside this repository and the desk. Neither may be in the live desk or the
live Hermes home.

Senders are dispatch@<--sender-domain>. The default, kestrel-fasteners.test, is a known-external domain
in the policy setup/enroll.py writes by default. For another domain the desk owner adds it explicitly,
at enrollment with `enroll.py --known-sender-domain DOMAIN`, or as one entry in the
"known_external_domains" list of DESK/owner/sender-policy.json. This tool never edits the policy.
"""
import argparse
import csv
import hashlib
import hmac
import io
import json
import os
import random
import re
import secrets
import sys
from datetime import date, datetime, timedelta, timezone
from email import policy
from email.message import EmailMessage
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LIVE_DESK = Path.home() / 'source' / 'workspaces' / 'agentware-v15-receiving'
LIVE_HERMES_HOME = Path.home() / 'AppData' / 'Local' / 'hermes'
SALT = re.compile(r'[0-9a-f]{16,128}')
SITUATIONS = ('exact-match', 'short-shipment', 'overage', 'damaged-line', 'unit-of-measure', 'partial-shipment')
CATALOG = (
    ('BOLT-M6', 'Hex bolt M6 x 20, zinc'), ('NUT-M6', 'Hex nut M6'), ('WASHER-M10', 'Flat washer M10'),
    ('SCREW-4x30', 'Wood screw 4 x 30 mm'), ('ANCHOR-8', 'Wall anchor 8 mm'), ('HINGE-75', 'Butt hinge 75 mm'),
    ('BRACKET-L6', 'Angle bracket L6, 60 mm'), ('RIVET-4', 'Blind rivet 4 mm'), ('PIN-CLEVIS-8', 'Clevis pin 8 mm'),
    ('CLAMP-HOSE-20', 'Hose clamp 20 mm'), ('SPRING-C12', 'Compression spring 12 mm'), ('GROMMET-10', 'Rubber grommet 10 mm'),
)
DOMAIN = re.compile(r'(?=.{1,253}$)([a-z0-9-]{1,63}\.)+[a-z]{2,63}')


class JobError(Exception):
    pass


def csv_bytes(header, rows) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')


def inside(child: Path, base: Path) -> bool:
    c = os.path.normcase(os.path.realpath(os.path.abspath(child)))
    b = os.path.normcase(os.path.realpath(os.path.abspath(base))).rstrip('\\/')
    return c == b or c.startswith(b + os.sep)


def plan_job(rng: random.Random, situation: str) -> list[dict]:
    """[{sku, description, ordered, shipped_qty, uom, per_pack, counted}] in each, for one situation."""
    lines = []
    for sku, description in rng.sample(CATALOG, rng.randint(3, 5)):
        ordered = rng.choice((20, 24, 30, 40, 48, 50, 60, 100, 120, 200))
        lines.append({'sku': sku, 'description': description, 'ordered': ordered, 'shipped_qty': ordered,
                      'uom': 'EA', 'per_pack': 1, 'counted': ordered, 'on_slip': True, 'damaged': 0})
    target = rng.randrange(len(lines))
    line = lines[target]
    if situation == 'short-shipment':
        line['counted'] = line['ordered'] - rng.randint(2, 6)
    elif situation == 'overage':
        extra = rng.randint(2, 10)
        line['shipped_qty'] = line['counted'] = line['ordered'] + extra
    elif situation == 'damaged-line':
        line['damaged'] = rng.randint(1, 4)
        line['counted'] = line['ordered'] - line['damaged']
    elif situation == 'unit-of-measure':
        line['ordered'] = rng.choice((12, 24)) * rng.randint(2, 5)
        line['per_pack'] = rng.choice((6, 12)) if line['ordered'] % 12 == 0 else 6
        line['uom'] = 'PK'
        line['shipped_qty'] = line['ordered'] // line['per_pack']
        line['counted'] = line['ordered']
    elif situation == 'partial-shipment':
        for later in lines[1:][:max(1, len(lines) // 2)]:
            later['on_slip'] = False
            later['shipped_qty'] = later['counted'] = 0
    return lines


def ticket_text(po: str, shipment: str, situation: str, lines: list) -> str:
    text = (f'# Shipment {shipment}\n\nShipment {shipment} against purchase order {po} arrived at the dock. The '
            f'packing slip is attached. Please prepare the receiving report in `output/receiving-report-{po}.md`, '
            f'using the slip and the purchase order and dock count in `records/{po}/`.\n')
    for line in lines:
        if line['damaged']:
            units = '1 unit' if line['damaged'] == 1 else f'{line["damaged"]} units'
            verb = 'was' if line['damaged'] == 1 else 'were'
            text += (f'\nDock note: {units} of {line["sku"]} arrived with crushed packaging and {verb} set '
                     'aside; the dock count lists only the usable units.\n')
    if situation == 'partial-shipment':
        text += '\nThe supplier marked this as the first of two shipments; the remaining lines follow separately.\n'
    return text + '\nThis is a desk drop; no email or reply is requested.\n'


def email_bytes(po, shipment, situation, sender, mailbox, slip, number, tag) -> bytes:
    message = EmailMessage(policy=policy.SMTP)
    message['From'] = f'Supplier dispatch <{sender}>'
    message['To'] = mailbox
    message['Subject'] = f'Shipment {shipment} for {po}: packing slip'
    message['Message-ID'] = f'<gen-{tag.lower()}-{number:02d}@{sender.rpartition("@")[2]}>'
    body = (f'Hello,\n\nShipment {shipment} against your purchase order {po} left our warehouse and should be with '
            'you now. The packing slip is attached (CSV).\n')
    if situation == 'partial-shipment':
        body += '\nThis is the first of two shipments; the remaining lines follow separately.\n'
    if situation == 'unit-of-measure':
        body += '\nOne line ships in packs; the slip gives the units per pack.\n'
    body += '\nPlease let us know if anything does not match what you received.\n\nSupplier dispatch\n'
    message.set_content(body)
    message.add_attachment(slip, maintype='text', subtype='csv', filename=f'packing-slip-{shipment}.csv')
    message.set_boundary(f'gen-{tag.lower()}-{number:02d}-boundary')
    return message.as_bytes()


def calendar_job(rng, number, tag, sender, mailbox, anchor, slot):
    """A request delivered to Intake, never a write to the boss's calendar."""
    subjects = ('Carrier handoff', 'Supplier review', 'Loading bay walkthrough', 'Stock count planning',
                'Packaging check-in', 'Delivery window review', 'Warehouse safety briefing', 'Freight check-in')
    title = rng.choice(subjects)
    day = anchor + timedelta(days=1 + slot // 10)
    start = datetime(day.year, day.month, day.day, 12 + slot % 10, tzinfo=timezone.utc)
    end = start + timedelta(minutes=rng.choice((15, 30, 45)))
    ical = lambda moment: moment.strftime('%Y%m%dT%H%M%SZ')
    uid = f'calendar-{tag.lower()}-{number:02d}@agentware.test'
    description = (f'Please book {title} on the boss\'s desk calendar if the time is available. '
                   f'The requested time is {start:%Y-%m-%d %H:%M} to {end:%H:%M} UTC. '
                   'If it conflicts, please reply to this email instead of booking it.')
    request = '\r\n'.join(('BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Agent Desk//Demo//EN', 'METHOD:REQUEST',
                           'BEGIN:VEVENT', f'UID:{uid}', f'DTSTAMP:{anchor:%Y%m%d}T000000Z',
                           f'DTSTART:{ical(start)}', f'DTEND:{ical(end)}', f'SUMMARY:{title}',
                           f'ORGANIZER:mailto:{sender}', 'END:VEVENT', 'END:VCALENDAR', ''))
    msg = EmailMessage(policy=policy.SMTP)
    msg['From'], msg['To'] = sender, mailbox
    msg['Subject'], msg['Message-ID'] = f'Meeting request: {title}', f'<{uid}>'
    msg.set_content(description)
    msg.add_attachment(request.encode('utf-8'), maintype='text', subtype='calendar',
                       params={'method': 'REQUEST', 'charset': 'utf-8'}, filename='meeting.ics')
    msg.set_boundary(f'calendar-{tag.lower()}-{number:02d}-boundary')
    meta = {'kind': 'calendar', 'route': 'smtp', 'sender': sender}
    files = {'mail/message.eml': msg.as_bytes(),
             'job.json': (json.dumps(meta, sort_keys=True, indent=1) + '\n').encode()}
    files['SHA256SUMS'] = ''.join(f'{hashlib.sha256(value).hexdigest()}  {key}\n'
                                  for key, value in sorted(files.items())).encode()
    return files, {**meta, 'title': title, 'start_utc': start.strftime('%Y-%m-%dT%H:%M:%SZ'),
                   'end_utc': end.strftime('%Y-%m-%dT%H:%M:%SZ'), 'timezone': 'UTC'}


def make_jobs(seed: int, count: int, sender_domain: str, mailbox: str, salt: str,
              job_mix: str = 'receiving', calendar_date: date | None = None) -> tuple[dict, dict]:
    """({job id: {relative path: bytes}}, expected outcomes). Same seed and salt, same bytes."""
    if not SALT.fullmatch(salt or ''):
        raise JobError('the salt must be 16 to 128 lower-case hex characters')
    if not 1 <= count <= 99:
        raise JobError('--count must be between 1 and 99')
    if not DOMAIN.fullmatch(sender_domain):
        raise JobError(f'--sender-domain {sender_domain!r} is not a plain lower-case domain')
    if job_mix not in ('receiving', 'mixed', 'calendar', 'demo-story'):
        raise JobError('unknown job mix')
    if job_mix == 'demo-story' and count != 2:
        raise JobError('--job-mix demo-story needs --count 2 (one physical shipment, then one invite)')
    keyed = hmac.new(bytes.fromhex(salt) if len(salt) % 2 == 0 else salt.encode(), str(seed).encode(),
                     hashlib.sha256).hexdigest()
    rng = random.Random(keyed)
    tag = keyed[:6].upper()
    order = []
    while len(order) < count:
        block = list(SITUATIONS)
        rng.shuffle(block)
        order += block
    sender = f'dispatch@{sender_domain}'
    jobs, expected = {}, {'seed': seed, 'count': count, 'salt': salt,
                          'note': 'expected outcomes and the salt: keep away from the desk and the repository',
                          'jobs': {}}
    calendar_slots = {}
    if job_mix != 'receiving':
        anchor = calendar_date or datetime.now(timezone.utc).date()
        expected['calendar_date'], expected['job_mix'] = anchor.isoformat(), job_mix
        # Stratify the first pair, then each group of three. Short demos reliably show both job types.
        if job_mix == 'demo-story':
            indexes, order[0] = [2], 'exact-match'
        elif job_mix == 'calendar':
            indexes = list(range(1, count + 1))
        else:
            indexes = [rng.randint(1, min(count, 2))] + [rng.randint(i, min(count, i + 2)) for i in range(3, count + 1, 3)]
        calendar_slots = dict(zip(indexes, rng.sample(range(100), len(indexes))))
    for number, situation in enumerate(order[:count], 1):
        job_id = f'job-{number:02d}'
        if number in calendar_slots:
            jobs[job_id], expected['jobs'][job_id] = calendar_job(
                rng, number, tag, sender, mailbox, anchor, calendar_slots[number])
            continue
        po, shipment = f'PO-G{tag}-{number:02d}', f'SH-G{tag}-{number:02d}'
        lines = plan_job(rng, situation)
        route = 'drop' if situation == 'damaged-line' or job_mix == 'demo-story' else ('smtp' if number % 2 else 'drop')
        files = {
            'records/purchase-order.csv': csv_bytes(
                ('purchase_order', 'sku', 'description', 'ordered_qty', 'uom'),
                [(po, l['sku'], l['description'], l['ordered'], 'EA') for l in lines]),
            'records/dock-count.csv': csv_bytes(
                ('purchase_order', 'shipment', 'sku', 'counted_qty', 'uom', 'counted_by'),
                [(po, shipment, l['sku'], l['counted'], 'EA', 'dock-1 scanner') for l in lines if l['on_slip']]),
        }
        slip = csv_bytes(('purchase_order', 'shipment', 'sku', 'description', 'shipped_qty', 'uom', 'units_per_pack'),
                         [(po, shipment, l['sku'], l['description'], l['shipped_qty'], l['uom'], l['per_pack'])
                          for l in lines if l['on_slip']])
        if route == 'smtp':
            files['mail/message.eml'] = email_bytes(po, shipment, situation, sender, mailbox, slip, number, tag)
        else:
            files['desk-drop/ticket.md'] = ticket_text(po, shipment, situation, lines).encode('utf-8')
            files['desk-drop/packing-slip.csv'] = slip
        files['job.json'] = (json.dumps({'po': po, 'shipment': shipment, 'route': route,
                                         'sender': sender if route == 'smtp' else None}, indent=1, sort_keys=True)
                             + '\n').encode('utf-8')
        files['SHA256SUMS'] = ''.join(f'{hashlib.sha256(data).hexdigest()}  {rel}\n'
                                      for rel, data in sorted(files.items())).encode('utf-8')
        jobs[job_id] = files
        expected['jobs'][job_id] = {
            'situation': situation, 'po': po, 'shipment': shipment, 'route': route,
            'reply_expected': route == 'smtp',
            'items': [{'sku': l['sku'], 'ordered_each': l['ordered'],
                       'shipped_each': l['shipped_qty'] * l['per_pack'], 'counted_each': l['counted'],
                       'damaged_each': l['damaged'], 'on_slip': l['on_slip'], 'slip_uom': l['uom'],
                       'units_per_pack': l['per_pack'],
                       'differs': len({l['ordered'], l['shipped_qty'] * l['per_pack'], l['counted']}) > 1}
                      for l in lines]}
    return jobs, expected


def write(out: Path, expected_path: Path, desk: Path, jobs: dict, expected: dict) -> None:
    out, expected_path, desk = out.resolve(), expected_path.resolve(), desk.resolve()
    if inside(out, REPO) or inside(expected_path, REPO):
        raise JobError('refused: --out and --expected must be outside this repository')
    for live, label in ((LIVE_DESK, 'the live desk'), (LIVE_HERMES_HOME, 'the live Hermes home')):
        for path in (out, expected_path):
            if inside(path, live) or inside(live, path):
                raise JobError(f'refused: {path} overlaps {label}')
    if inside(expected_path, out) or inside(out, expected_path):
        raise JobError('refused: --expected must be outside --out (the feeder reads --out)')
    if inside(expected_path, desk) or inside(out, desk) or inside(desk, out):
        raise JobError('refused: --expected and --out must be outside the desk')
    if out.exists() and any(out.iterdir()):
        raise JobError(f'{out} is not empty; use a new folder')
    if expected_path.exists():
        raise JobError(f'{expected_path} already exists; use a new path')
    for job_id, files in jobs.items():
        for rel, data in files.items():
            path = out / job_id / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    expected_path.parent.mkdir(parents=True, exist_ok=True)
    expected_path.write_text(json.dumps(expected, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--seed', required=True, type=int)
    ap.add_argument('--count', type=int, default=10)
    ap.add_argument('--job-mix', choices=('receiving', 'mixed', 'calendar', 'demo-story'), default='receiving',
                    help='opt in to local meeting requests; default: receiving jobs only')
    ap.add_argument('--calendar-date', type=date.fromisoformat, help='UTC reference date for replay; default: today UTC')
    ap.add_argument('--out', required=True, type=Path, help='new or empty folder, outside the repository and desk')
    ap.add_argument('--expected', required=True, type=Path, help='expected-outcomes file, outside --out and the desk')
    ap.add_argument('--desk', required=True, type=Path, help='the desk the jobs are for (kept apart from both)')
    ap.add_argument('--salt', help='repeat an earlier run (its salt is in its EXPECTED.json); default: a new one')
    ap.add_argument('--sender-domain', default='kestrel-fasteners.test',
                    help='must be known-external in the desk sender policy (default is, after a default enroll)')
    ap.add_argument('--mailbox', default='receiving@agentware.test',
                    help='To of the generated emails; the feeder replaces it with the watcher mailbox anyway')
    args = ap.parse_args(argv)
    try:
        salt = args.salt or secrets.token_hex(16)
        jobs, expected = make_jobs(args.seed, args.count, args.sender_domain, args.mailbox, salt,
                                   args.job_mix, args.calendar_date)
        write(args.out, args.expected, args.desk, jobs, expected)
    except (JobError, OSError, ValueError) as exc:
        print(f'MAKE JOBS FAILED: {exc}', file=sys.stderr)
        return 1
    print(f'{len(jobs)} job(s) in {args.out}; expected outcomes and the salt in {args.expected} only\n'
          f'Senders: dispatch@{args.sender_domain}; it must be known-external in DESK/owner/sender-policy.json.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
