"""Calendar invitations: read an invite safely, check it against the boss's synthetic calendar, ask the
original sender for a new time, and book a clean request. Model-free; no real calendar account or service.

  python -B invite.py --root DESK inspect --order 000007 [--invite work-orders/000007/attachments/001.bin]
      [--expect-date 2027-02-16 --expect-start 10:00 --expect-end 16:00 --expect-zone Europe/London]
  python -B invite.py --root DESK ask --order 000007 --to SENDER [invite and expect options] [--dry-run]
      [--smtp-host 127.0.0.1 --smtp-port 1025]   (default: DESK/mail.json, written by setup)
  python -B invite.py --root DESK check-reply --order 000007 [--mailpit http://127.0.0.1:8025]   (default: DESK/mail.json)
  python -B invite.py --root DESK book --order 000007 [invite and expect options]

inspect reads the invite from the order folder (an .ics, an attachment saved as .bin, or a message copy
with a text/calendar part; order.md itself is never read as an invite), unfolds and parses the VCALENDAR,
and normalises the one VEVENT to UTC with its source time zone (TZID resolved by the zone database and the
invite's own VTIMEZONE, which must agree; Z times; all-day dates). DESCRIPTION, LOCATION, ATTENDEE, VALARM
and every other text are data: they are never printed, acted on or copied out. The invite's bytes are only
read. The status is one of:

  no-invite      nothing to do here (a newsletter or a plain message): no calendar action
  cancel         METHOD:CANCEL or STATUS:CANCELLED: report it, never book it
  not-a-request  another iTIP method (REPLY, COUNTER, ...): report it, never book it
  invalid        impossible or unreadable times, or a mismatch with the request: leave the calendar alone, ask
  conflict       overlaps an event on output/calendar/calendar.json: leave the calendar alone, ask
  duplicate      the same event is already booked for another order: report, no second booking
  booked         this order is already on the calendar: nothing more to do
  bookable       valid and free: book it

ask sends From the desk's own mailbox (DESK/.inbox-watch.json), as reply.py does; --from-address is optional.
ask drafts a fixed-text reply (no model writes it) for invalid or conflict invites and sends it once in the
same thread to the original sender recorded in DESK/sender-records/ORDER.json (the order must agree), over
loopback SMTP only, to reserved test domains only. Without a reachable sender it keeps the draft in
output/calendar/replies/ and reports the delivery as blocked. book (version-1 calendar,
{"version": 1, "events": [{"id", "order_id", "title", "start_utc", "end_utc", "timezone"}]}) adds one event
by atomic replace; anything but bookable leaves the file unchanged.
"""
import argparse
import hashlib
import json
import os
import re
import smtplib
import sys
from datetime import date, datetime, time, timedelta, timezone
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'receiving'))

import ledger as ledger_module  # noqa: E402
import reply as reply_module  # noqa: E402
from desk import DeskError, complete_order_text, desk_root, inside, order_field, order_folder, write_json  # noqa: E402
from reply import Uncertain, mailpit_getter, mailpit_matches, sandbox_address  # noqa: E402

CALENDAR = Path('output') / 'calendar' / 'calendar.json'
REQUESTS = Path('output') / 'calendar' / 'requests.json'
REPLIES = Path('output') / 'calendar' / 'replies'
EVENT_KEYS = ('id', 'order_id', 'title', 'start_utc', 'end_utc', 'timezone')
UTC_FORMAT = '%Y-%m-%dT%H:%M:%SZ'
WEEKDAYS = ('MO', 'TU', 'WE', 'TH', 'FR', 'SA', 'SU')
ASK = ('invalid', 'conflict')
EARLIEST_YEAR, LATEST_YEAR = 1900, 2999  # a booking outside these years is a data error

# What the sender is told for each finding. Fixed text: nothing from the invite is echoed.
REASONS = {
    'malformed': 'it could not be read as a calendar invitation',
    'no-event': 'it contains no event',
    'several-events': 'it contains more than one event',
    'recurring': 'it is a recurring series, which we cannot add automatically',
    'no-start': 'it has no start time',
    'no-end': 'it has no end time or duration',
    'impossible-date': 'a date or time in it does not exist on the calendar',
    'end-before-start': 'it ends before it starts',
    'floating-time': 'it gives a time without a time zone',
    'unknown-zone': 'its time zone could not be recognised',
    'unsupported-zone': 'its time zone definition could not be read',
    'zone-disagreement': 'its time zone definition does not match the standard rules for that zone',
    'nonexistent-time': 'a time in it falls in a daylight-saving gap and does not exist locally',
    'ambiguous-time': 'a time in it falls in a daylight-saving overlap and could mean two different times',
    'differs-from-request': 'its date, time or time zone does not match the time given in your message',
}


class Finding(Exception):
    """A reason the invite cannot be booked as it stands."""

    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code, self.detail = code, detail


# ---------------------------------------------------------------- reading the iCalendar text

def unfold(text: str) -> list[str]:
    """RFC 5545 lines: a line starting with a space or tab continues the previous one."""
    lines = []
    for raw in text.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        if raw[:1] in (' ', '\t') and lines:
            lines[-1] += raw[1:]
        elif raw.strip():
            lines.append(raw)
    return lines


def _split_outside_quotes(text: str, separator: str, limit: int = -1) -> list[str]:
    parts, current, quoted = [], [], False
    for char in text:
        if char == '"':
            quoted = not quoted
        if char == separator and not quoted and limit != 0:
            parts.append(''.join(current))
            current = []
            limit -= 1
            continue
        current.append(char)
    parts.append(''.join(current))
    return parts


def content_line(line: str):
    """NAME;PARAM=VALUE;...:VALUE -> (NAME, {PARAM: VALUE}, VALUE), or None for a line that is not one."""
    head_value = _split_outside_quotes(line, ':', 1)
    if len(head_value) != 2:
        return None
    head, value = head_value
    parts = _split_outside_quotes(head, ';')
    name = parts[0].strip().upper()
    if not re.fullmatch(r'[A-Z0-9-]+', name):
        return None
    params = {}
    for part in parts[1:]:
        key, _, val = part.partition('=')
        params[key.strip().upper()] = val.strip().strip('"')
    return name, params, value


def parse_components(text: str) -> dict:
    """The component tree. Properties belong only to the component they sit in (a VALARM's stay in it)."""
    root = {'name': None, 'props': [], 'children': []}
    stack = [root]
    for line in unfold(text):
        parsed = content_line(line)
        if parsed is None:
            continue
        name, params, value = parsed
        if name == 'BEGIN':
            component = {'name': value.strip().upper(), 'props': [], 'children': []}
            stack[-1]['children'].append(component)
            stack.append(component)
        elif name == 'END':
            if len(stack) == 1 or stack[-1]['name'] != value.strip().upper():
                raise Finding('malformed', f'END:{value.strip()[:40]} does not close the open component')
            stack.pop()
        else:
            stack[-1]['props'].append((name, params, value))
    if len(stack) != 1:
        raise Finding('malformed', f'component {stack[-1]["name"][:40]} is never closed')
    return root


def props(component: dict, name: str) -> list:
    return [(params, value) for prop, params, value in component['props'] if prop == name]


def prop(component: dict, name: str):
    found = props(component, name)
    return found[0] if found else None


def children(component: dict, name: str) -> list:
    return [child for child in component['children'] if child['name'] == name]


def clean_text(value: str, limit: int = 120) -> str:
    """One readable line: iCalendar escapes undone, control characters removed, length capped."""
    value = re.sub(r'\\([,;\\])', r'\1', value).replace('\\n', ' ').replace('\\N', ' ')
    value = re.sub(r'[\x00-\x1f\x7f]+', ' ', value)
    value = re.sub(r'\s+', ' ', value).strip()
    return value[:limit].rstrip()


# ---------------------------------------------------------------- times and zones

DATE_VALUE = re.compile(r'(\d{4})(\d{2})(\d{2})')
DATETIME_VALUE = re.compile(r'(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})(Z?)')
DURATION_VALUE = re.compile(r'([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?')
OFFSET_VALUE = re.compile(r'([+-])(\d{2})(\d{2})(\d{2})?')


def parse_when(params: dict, value: str, label: str) -> dict:
    value = value.strip()
    if params.get('VALUE', '').upper() == 'DATE' or DATE_VALUE.fullmatch(value):
        match = DATE_VALUE.fullmatch(value)
        if not match:
            raise Finding('malformed', f'{label} is not a date')
        try:
            return {'kind': 'date', 'local': datetime.combine(date(*map(int, match.groups())), time())}
        except ValueError:
            raise Finding('impossible-date', f'{label} {match[1]}-{match[2]}-{match[3]} is not a real date') from None
    match = DATETIME_VALUE.fullmatch(value)
    if not match:
        raise Finding('malformed', f'{label} is not a date-time')
    try:
        local = datetime(*map(int, match.groups()[:6]))
    except ValueError:
        raise Finding('impossible-date', f'{label} {match[1]}-{match[2]}-{match[3]} {match[4]}:{match[5]}:{match[6]} '
                                         'does not exist') from None
    if match[7]:
        return {'kind': 'utc', 'local': local}
    tzid = params.get('TZID', '').strip().lstrip('/')
    return {'kind': 'zoned', 'local': local, 'tzid': tzid} if tzid else {'kind': 'floating', 'local': local}


def parse_duration(value: str) -> tuple[timedelta, timedelta]:
    """(nominal, exact): RFC 5545 weeks and days move the wall clock; hours, minutes and seconds are elapsed."""
    match = DURATION_VALUE.fullmatch(value.strip())
    if not match or not any(match.groups()[1:]):
        raise Finding('malformed', 'DURATION is not a duration')
    weeks, days, hours, minutes, seconds = (int(part or 0) for part in match.groups()[1:])
    sign = -1 if match[1] == '-' else 1
    return (sign * timedelta(weeks=weeks, days=days),
            sign * timedelta(hours=hours, minutes=minutes, seconds=seconds))


def _offset(value: str) -> timedelta:
    match = OFFSET_VALUE.fullmatch(value.strip())
    if not match:
        raise Finding('unsupported-zone', 'a VTIMEZONE offset is not +HHMM or -HHMM')
    span = timedelta(hours=int(match[2]), minutes=int(match[3]), seconds=int(match[4] or 0))
    return -span if match[1] == '-' else span


def _nth_weekday(year: int, month: int, rule: str):
    match = re.fullmatch(r'([+-]?\d)?(MO|TU|WE|TH|FR|SA|SU)', rule)
    if not match:
        return None
    nth, weekday = int(match[1] or 1), WEEKDAYS.index(match[2])
    if nth > 0:
        first = date(year, month, 1)
        day = first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (nth - 1))
    else:
        last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1))
        day = last - timedelta(days=(last.weekday() - weekday) % 7 + 7 * (-nth - 1))
    return day if day.month == month else None


def vtimezone_offset(vtimezone: dict, local: datetime) -> timedelta:
    """UTC offset at LOCAL from the invite's own VTIMEZONE (yearly BYMONTH/BYDAY rules or fixed onsets)."""
    onsets = []
    for part in vtimezone['children']:
        if part['name'] not in ('STANDARD', 'DAYLIGHT'):
            continue
        start, offset_to = prop(part, 'DTSTART'), prop(part, 'TZOFFSETTO')
        if start is None or offset_to is None:
            raise Finding('unsupported-zone', 'a VTIMEZONE part has no DTSTART or TZOFFSETTO')
        first = parse_when(start[0], start[1], 'VTIMEZONE DTSTART')['local']
        offset = _offset(offset_to[1])
        rule = prop(part, 'RRULE')
        if rule is None:
            onsets.append((first, offset))
            continue
        fields = dict(item.split('=', 1) for item in rule[1].upper().split(';') if '=' in item)
        if fields.get('FREQ') != 'YEARLY' or not fields.get('BYMONTH', '').isdigit() or 'BYDAY' not in fields:
            raise Finding('unsupported-zone', 'a VTIMEZONE rule is not a yearly month-and-weekday rule')
        until = None
        if 'UNTIL' in fields:
            until = parse_when({}, fields['UNTIL'], 'VTIMEZONE UNTIL')['local']
        for year in (local.year - 1, local.year):
            day = _nth_weekday(year, int(fields['BYMONTH']), fields['BYDAY'])
            if day is None:
                raise Finding('unsupported-zone', 'a VTIMEZONE rule names no real day')
            onset = datetime.combine(day, first.time())
            if onset >= first and (until is None or onset <= until):
                onsets.append((onset, offset))
    passed = [item for item in onsets if item[0] <= local]
    if not passed:
        raise Finding('unsupported-zone', 'the VTIMEZONE does not cover this time')
    return max(passed, key=lambda item: item[0])[1]


def zone_database(tzid: str):
    try:
        return ZoneInfo(tzid)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return None


def to_utc(local: datetime, tzid: str, vtimezones: dict, label: str, findings: list) -> datetime | None:
    """LOCAL wall time in TZID as UTC. The zone database and the invite's VTIMEZONE must agree when both exist."""
    own = vtimezones.get(tzid)
    if own is None and tzid in ('UTC', 'Etc/UTC'):  # no zone database needed for UTC itself
        return local.replace(tzinfo=timezone.utc)
    known, own_offset = zone_database(tzid), None
    if own is not None:
        try:
            own_offset = vtimezone_offset(own, local)
        except Finding as finding:
            findings.append(finding)
            return None
    if known is None:
        if own_offset is None:
            findings.append(Finding('unknown-zone', f'{label} time zone is neither in the zone database nor defined '
                                                    'by the invite'))
            return None
        return (local - own_offset).replace(tzinfo=timezone.utc)
    early, late = local.replace(tzinfo=known, fold=0), local.replace(tzinfo=known, fold=1)
    utc = early.astimezone(timezone.utc)
    if utc.astimezone(known).replace(tzinfo=None) != local:
        findings.append(Finding('nonexistent-time', f'{label} {local:%Y-%m-%d %H:%M} does not exist in {tzid}'))
        return None
    if early.utcoffset() != late.utcoffset():
        findings.append(Finding('ambiguous-time', f'{label} {local:%Y-%m-%d %H:%M} happens twice in {tzid}'))
        return None
    if own_offset is not None and own_offset != early.utcoffset():
        findings.append(Finding('zone-disagreement', f'{label}: the invite defines {tzid} as UTC{_fmt(own_offset)} '
                                                     f'but the zone database says UTC{_fmt(early.utcoffset())}'))
        return None
    return utc


def _fmt(offset: timedelta) -> str:
    minutes = int(offset.total_seconds() // 60)
    return f'{"+" if minutes >= 0 else "-"}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}'


def utc_text(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime(UTC_FORMAT)


def parse_utc(value) -> datetime:
    if not isinstance(value, str):
        raise ValueError('not a string')
    return datetime.strptime(value, UTC_FORMAT).replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------- the event

def read_event(event: dict, vtimezones: dict, expect_zone: str | None, findings: list) -> dict | None:
    """Normalise one VEVENT to UTC with its source zone. Only DTSTART/DTEND/DURATION/SUMMARY are used."""
    if prop(event, 'RRULE') or prop(event, 'RDATE') or prop(event, 'RECURRENCE-ID'):
        findings.append(Finding('recurring', 'the event is part of a recurring series'))
    start_prop = prop(event, 'DTSTART')
    if start_prop is None:
        findings.append(Finding('no-start', 'the event has no DTSTART'))
        return None
    end_prop, duration = prop(event, 'DTEND'), prop(event, 'DURATION')
    start = end = None
    try:
        start = parse_when(*start_prop, 'DTSTART')
    except Finding as finding:
        findings.append(finding)
    try:
        if end_prop is not None:
            end = parse_when(*end_prop, 'DTEND')
        elif start is None:
            pass
        elif duration is not None:
            nominal, exact = parse_duration(duration[1])
            end = dict(start, local=start['local'] + nominal, exact=exact)
        elif start['kind'] == 'date':
            end = dict(start, local=start['local'] + timedelta(days=1))
        else:
            raise Finding('no-end', 'the event has neither DTEND nor DURATION')
    except Finding as finding:
        findings.append(finding)
    if start is None or end is None:
        _raw_checks(start_prop, end_prop, expect_zone, findings)
        return None
    if (start['kind'] == 'date') != (end['kind'] == 'date'):
        findings.append(Finding('malformed', 'DTSTART and DTEND mix an all-day date with a date-time'))
        return None
    if start['kind'] == 'date':  # all-day: midnight to midnight in the request's zone, else UTC
        zone = expect_zone or 'UTC'
    elif start['kind'] == 'utc':
        zone = start.get('tzid') or 'UTC'
    elif start['kind'] == 'floating':
        if not expect_zone:
            findings.append(Finding('floating-time', 'DTSTART has no time zone and the request names none'))
            return None
        zone = expect_zone
    else:
        zone = start['tzid']
    moments = []
    for label, when in (('DTSTART', start), ('DTEND', end)):
        if when['kind'] == 'utc':
            moments.append(when['local'].replace(tzinfo=timezone.utc))
        else:
            tzid = when.get('tzid') or zone
            moments.append(to_utc(when['local'], tzid, vtimezones, label, findings))
    if None in moments:
        return None
    moments[1] += end.get('exact', timedelta())  # elapsed part of a DURATION, added to the instant
    if not all(EARLIEST_YEAR <= moment.year <= LATEST_YEAR for moment in moments):
        findings.append(Finding('impossible-date', f'the event is outside the years {EARLIEST_YEAR}-{LATEST_YEAR}'))
        return None
    if moments[1] <= moments[0]:
        findings.append(Finding('end-before-start', f'the event ends ({utc_text(moments[1])}) at or before its start '
                                                    f'({utc_text(moments[0])})'))
        return None
    summary = prop(event, 'SUMMARY')
    title = clean_text(summary[1]) if summary else ''
    return {'title': title or '(no title)', 'start_utc': utc_text(moments[0]),
            'end_utc': utc_text(moments[1]), 'timezone': zone, 'all_day': start['kind'] == 'date'}


def _raw_checks(start_prop, end_prop, expect_zone: str | None, findings: list) -> None:
    """When a time cannot be read as a real moment, still report what the raw values show."""
    start_tzid = start_prop[0].get('TZID', '').strip().lstrip('/')
    if end_prop is not None and start_tzid == end_prop[0].get('TZID', '').strip().lstrip('/'):
        raw = [value.strip().upper() for _, value in (start_prop, end_prop)]
        if all(re.fullmatch(r'\d{8}(T\d{6}Z?)?', value) for value in raw) and len(set(map(len, raw))) == 1 \
                and raw[1] <= raw[0]:
            findings.append(Finding('end-before-start', f'DTEND {raw[1]} is not after DTSTART {raw[0]}'))
    if expect_zone and start_tzid and start_tzid != expect_zone:
        findings.append(Finding('differs-from-request', f'the invite is in time zone {start_tzid[:60]}, '
                                                        f'the request in {expect_zone}'))


def compare_with_request(event: dict, expect: dict, findings: list) -> None:
    """The Worker states the request's own date, times and zone; the invite must say the same."""
    if not any(expect.get(key) for key in ('date', 'start', 'end')):
        return
    zone = ZoneInfo(expect['zone'])
    start, end = (parse_utc(event[key]).astimezone(zone) for key in ('start_utc', 'end_utc'))
    differences = []
    if expect.get('date') and start.date().isoformat() != expect['date']:
        differences.append(f'date {start.date().isoformat()} (request {expect["date"]})')
    if expect.get('start') and start.strftime('%H:%M') != expect['start']:
        differences.append(f'start {start:%H:%M} (request {expect["start"]})')
    if expect.get('end') and end.strftime('%H:%M') != expect['end']:
        differences.append(f'end {end:%H:%M} (request {expect["end"]})')
    if differences:
        findings.append(Finding('differs-from-request', f'in {expect["zone"]} the invite gives ' + ', '.join(differences)))


def check_expectations(expect: dict) -> dict:
    expect = {key: value for key, value in (expect or {}).items() if value}
    if any(key in expect for key in ('date', 'start', 'end')) and 'zone' not in expect:
        raise DeskError('--expect-zone is required with --expect-date, --expect-start or --expect-end')
    if 'zone' in expect and zone_database(expect['zone']) is None:
        raise DeskError(f'--expect-zone {expect["zone"]!r} is not in the zone database (use an IANA name such as '
                        'Europe/London; on Windows, Python needs the tzdata package)')
    if 'date' in expect and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', expect['date']):
        raise DeskError('--expect-date must be YYYY-MM-DD')
    for key in ('start', 'end'):
        if key in expect and not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', expect[key]):
            raise DeskError(f'--expect-{key} must be HH:MM (24-hour)')
    return expect


# ---------------------------------------------------------------- finding the invite

def _calendar_texts(data: bytes) -> list[str]:
    """iCalendar texts in one file: the file itself, or text/calendar parts of a saved message."""
    stripped = data.lstrip(b'\xef\xbb\xbf \t\r\n')
    if stripped[:15].upper() == b'BEGIN:VCALENDAR':
        return [stripped.decode('utf-8', errors='replace')]
    message = message_from_bytes(data, policy=policy.default)
    texts = []
    for part in message.walk():
        name = (part.get_filename() or '').lower()
        if part.get_content_type() == 'text/calendar' or name.endswith('.ics'):
            payload = part.get_payload(decode=True) or b''
            charset = part.get_content_charset() or 'utf-8'
            try:
                text = payload.decode(charset, errors='replace')
            except LookupError:
                text = payload.decode('utf-8', errors='replace')
            if 'BEGIN:VCALENDAR' in text.upper() and text not in texts:
                texts.append(text)
    return texts


def _as_utf8(data: bytes) -> bytes:
    """A UTF-16 invite (with or without a byte-order mark) read as UTF-8; anything else unchanged."""
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        return data.decode('utf-16', errors='replace').encode('utf-8')
    for encoding in ('utf-16-le', 'utf-16-be'):
        if 'BEGIN:VCALENDAR'.encode(encoding) in data.upper():
            return data.decode(encoding, errors='replace').encode('utf-8')
    return data


def _plain_file_in(root: Path, folder: Path, value) -> Path | None:
    """VALUE as a regular file inside FOLDER, reached without any link or refused desk area; else None."""
    raw = Path(value)
    unresolved = Path(os.path.abspath(raw if raw.is_absolute() else root / raw))
    try:
        resolved = inside(root, unresolved)
    except DeskError:
        return None
    if (unresolved.is_symlink() or resolved != unresolved or not resolved.is_relative_to(folder)
            or not resolved.is_file()):
        return None
    return resolved


def find_invites(root: Path, order: str, invite=None) -> list[tuple[Path, str]]:
    folder = order_folder(root, order)
    if invite is not None:
        path = _plain_file_in(root, folder, invite)
        if path is None:
            raise DeskError(f'--invite must be a plain file (no link) in work-orders/{order}/: {invite}')
        candidates = [path]
    else:
        candidates = sorted(path for path in (_plain_file_in(root, folder, p) for p in folder.rglob('*'))
                            if path is not None and path.name.lower() != 'order.md' and not path.name.endswith('.tmp'))
    found = []
    for path in candidates:
        data = _as_utf8(path.read_bytes())
        if b'BEGIN:VCALENDAR' not in data.upper():
            continue
        found.extend((path, text) for text in _calendar_texts(data))
    if invite is not None and not found:
        raise DeskError(f'{invite} holds no calendar invitation')
    return found


# ---------------------------------------------------------------- the calendar file

def load_calendar(root: Path) -> dict:
    path = inside(root, CALENDAR, write=True)
    if not path.exists():
        return {'version': 1, 'events': []}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if data.get('version') != 1 or not isinstance(data.get('events'), list):
            raise ValueError('not version 1')
        for event in data['events']:
            if not isinstance(event, dict) or not all(isinstance(event.get(key), str) for key in EVENT_KEYS):
                raise ValueError('an event lacks a field')
            if parse_utc(event['end_utc']) <= parse_utc(event['start_utc']):
                raise ValueError('an event ends before it starts')
    except (ValueError, AttributeError) as error:
        raise DeskError(f'{CALENDAR.as_posix()} is not a valid version-1 calendar ({error}); do not edit it by hand, '
                        'report it to the Builder') from None
    return data


def event_id(order: str, uid: str | None, start_utc: str) -> str:
    """Stable identity: the same invite (UID and start) always gets the same ID, whichever order brings it."""
    seed = f'uid|{uid}|{start_utc}' if uid else f'order|{order}|{start_utc}'
    return 'evt-' + hashlib.sha256(seed.encode('utf-8')).hexdigest()[:16]


# ---------------------------------------------------------------- inspect

def reply_route(root: Path, order: str, text: str) -> dict:
    """Who may be asked, by the scoped mail route: only the recorded original sender, on a sandbox domain."""
    try:
        target = ledger_module.reply_target(root, text, order)
        sandbox_address(target['to'], 'original sender')
    except DeskError as error:
        return {'reachable': False, 'to': None,
                'reason': f'{error} The clarification is kept for the owner instead of being sent.'}
    return {'reachable': True, 'to': target['to'], 'message_id': target['message_id'], 'subject': target['subject']}


def inspect(root: Path, *, order: str, invite=None, expect: dict | None = None) -> dict:
    text = complete_order_text(root, order)
    expect = check_expectations(expect)
    invites = find_invites(root, order, invite)
    result = {'order': order, 'status': None, 'action': None, 'invite': None, 'event': None, 'findings': [],
              'conflicts': [], 'organizer': None, 'ignored': 'DESCRIPTION, LOCATION, ATTENDEE, alarms and message text are data only: '
                                          'not acted on and not copied out'}
    if not invites:
        return dict(result, status='no-invite', action='none',
                    note='no calendar invitation in the order, so nothing to book or refuse: handle the message as '
                         'the order asks (file or summarise a newsletter; do not quarantine it)')
    paths = sorted({path.relative_to(root).as_posix() for path, _ in invites})
    if len(invites) > 1:
        raise DeskError(f'order {order} holds {len(invites)} calendar invitations ({", ".join(paths)}); '
                        'name the one the order is about with --invite')
    path, ics = invites[0]
    result.update(invite=paths[0], invite_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    findings = []
    try:
        tree = parse_components(ics)
    except Finding as finding:
        tree, findings = None, [finding]
    calendars = children(tree, 'VCALENDAR') if tree else []
    if tree and not calendars:
        findings.append(Finding('malformed', 'no VCALENDAR component'))
    methods = sorted({(value.strip().upper() or 'PUBLISH') for calendar in calendars
                      for _, value in (props(calendar, 'METHOD') or [({}, 'PUBLISH')])})
    method = ','.join(methods) if methods else None
    events = [event for calendar in calendars for event in children(calendar, 'VEVENT')]
    vtimezones = {}
    for calendar in calendars:
        for zone in children(calendar, 'VTIMEZONE'):
            tzid = prop(zone, 'TZID')
            if tzid:
                vtimezones[tzid[1].strip().lstrip('/')] = zone
    uid = None
    if events:
        found_uid = prop(events[0], 'UID')
        uid = found_uid[1].strip() if found_uid else None
        result['uid_sha256'] = hashlib.sha256(uid.encode('utf-8')).hexdigest() if uid else None
        organizer = prop(events[0], 'ORGANIZER')
        address = re.sub(r'(?i)^mailto:', '', organizer[1].strip()) if organizer else ''
        result['organizer'] = address if re.fullmatch(r'[^@\s<>"]+@[A-Za-z0-9.-]+', address) else None
        result['alarms'] = sum(len(children(event, 'VALARM')) for event in events)
    result['method'] = method
    cancelled = any((prop(event, 'STATUS') or ({}, ''))[1].strip().upper() == 'CANCELLED' for event in events)
    if 'CANCEL' in methods or cancelled:
        return dict(result, status='cancel', action='report',
                    note='a cancellation is never a booking candidate; report it and leave the calendar alone')
    if any(value not in ('REQUEST', 'PUBLISH') for value in methods):
        return dict(result, status='not-a-request', action='report',
                    note=f'iTIP method {method[:40]} is not a meeting request; nothing is booked')
    event = None
    if calendars and not events:
        findings.append(Finding('no-event', 'the calendar holds no VEVENT'))
    elif len(events) > 1:
        findings.append(Finding('several-events', f'the calendar holds {len(events)} VEVENTs'))
    elif events:
        try:
            event = read_event(events[0], vtimezones, expect.get('zone'), findings)
            if event is not None:
                compare_with_request(event, expect, findings)
        except (OverflowError, ValueError):  # a date pushed past what datetime can hold
            event = None
            findings.append(Finding('impossible-date', 'a date or time in the invite is beyond what a calendar holds'))
    if event is not None:
        event = dict(id=event_id(order, uid, event['start_utc']), order_id=order, **event)
    result['event'] = event
    result['findings'] = [{'code': f.code, 'detail': f.detail} for f in findings]
    route = result['reply_route'] = reply_route(root, order, text)
    if route['reachable'] and result['organizer']:
        result['organizer_is_sender'] = result['organizer'].casefold() == route['to'].casefold()
    if findings or event is None:
        return dict(result, status='invalid', action='ask',
                    note='leave the calendar alone, report why, and ask the original sender with ask')
    calendar = load_calendar(root)
    mine = [e for e in calendar['events'] if e['order_id'] == order]
    if mine:
        return dict(result, status='booked', action='none', event=mine[0], note='this order is already booked')
    same = [e for e in calendar['events'] if e['id'] == event['id']]
    if same:
        return dict(result, status='duplicate', action='report', duplicate_of=same[0]['order_id'],
                    note='the same event is already booked for another order; no second booking')
    start, end = parse_utc(event['start_utc']), parse_utc(event['end_utc'])
    clashes = [e for e in calendar['events'] if parse_utc(e['start_utc']) < end and start < parse_utc(e['end_utc'])]
    if clashes:
        result['conflicts'] = [{key: e[key] for key in ('id', 'order_id', 'start_utc', 'end_utc')} for e in clashes]
        return dict(result, status='conflict', action='ask',
                    note='leave the calendar alone and ask the original sender for a new time with ask')
    return dict(result, status='bookable', action='book', note='valid and free: book it with book')


# ---------------------------------------------------------------- ask the sender

def draft_body(result: dict) -> str:
    if result['status'] == 'conflict':
        event = result['event']
        reasons = [f'the requested time ({event["start_utc"]} to {event["end_utc"]}, UTC) overlaps an existing '
                   'commitment']
        question = 'Could you suggest a new time, with the date, start and end time and time zone?'
    else:
        reasons = list(dict.fromkeys(REASONS[f['code']] for f in result['findings'])) or [REASONS['malformed']]
        question = ('Could you send a corrected invitation, or reply with the date, start and end time and time zone '
                    'you intended?')
    lines = '\n'.join(f'- {reason}' for reason in reasons)
    return (f'Hello,\n\nThank you for the calendar invitation. It has not been added to the calendar because:\n\n'
            f'{lines}\n\n{question}\n\nKind regards\n')


def load_requests(root: Path) -> dict:
    path = inside(root, REQUESTS, write=True)
    if not path.exists():
        return {'version': 1, 'orders': {}}
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('version') != 1:
        raise DeskError(f'{REQUESTS.as_posix()} is not a version 1 request record')
    return data


def _message_id(order: str, original: str, from_address: str) -> str:
    digest = hashlib.sha256(f'calendar|{order}|{original}'.encode('utf-8')).hexdigest()[:16]
    return f'<calendar-{order}-{digest}@{from_address.split("@", 1)[1]}>'


def ask(root: Path, *, order: str, to: str, from_address: str | None = None, smtp_host: str | None = None,
        smtp_port: int | None = None, invite=None, expect: dict | None = None, dry_run: bool = False,
        transport=reply_module.smtp_transport) -> dict:
    state = load_requests(root)
    entry = state['orders'].get(order)
    if entry and entry['reply']['state'] == 'sent':
        return {'status': 'already-sent', 'order': order, 'message_id': entry['reply']['reply_message_id']}
    if entry and entry['reply']['state'] == 'pending':
        raise Uncertain(f'an earlier calendar reply for order {order} has an unknown outcome; run check-reply first')
    result = inspect(root, order=order, invite=invite, expect=expect)
    if result['status'] not in ASK:
        raise DeskError(f'order {order} invite is {result["status"]}: nothing to ask the sender')
    body = draft_body(result)
    draft = inside(root, REPLIES / f'{order}-body.txt', write=True)
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(body, encoding='utf-8', newline='\n')
    findings = list(dict.fromkeys([f['code'] for f in result['findings']]
                                  + (['conflict'] if result['status'] == 'conflict' else [])))
    route = result['reply_route']
    if not route['reachable']:
        state['orders'][order] = {'status': result['status'], 'findings': findings, 'draft': draft.relative_to(
            root).as_posix(), 'reply': {'state': 'blocked', 'reason': route['reason']}}
        write_json(inside(root, REQUESTS, write=True), state)
        return {'status': 'blocked', 'order': order, 'reason': route['reason'],
                'draft': draft.relative_to(root).as_posix(),
                'note': 'delivery is blocked: report it and leave the draft for the owner; nothing was sent'}
    to = sandbox_address(to, 'recipient')
    if to.casefold() != route['to'].casefold():
        raise DeskError(f'order {order} may be answered only to its original sender {route["to"]}, not {to}')
    from_address = reply_module.resolve_from(root, from_address)
    host, port = reply_module.smtp_endpoint(root, smtp_host, smtp_port)
    subject = route['subject'] or 'Calendar invitation'
    message = EmailMessage(policy=policy.SMTP)
    message['From'] = from_address
    message['To'] = route['to']
    message['Subject'] = subject if subject.lower().startswith('re:') else f'Re: {subject}'
    message['Date'] = formatdate(localtime=True)
    message['Message-ID'] = _message_id(order, route['message_id'], from_address)
    message['In-Reply-To'] = route['message_id']
    message['References'] = route['message_id']
    message.set_content(body)
    data = message.as_bytes()
    copy = inside(root, REPLIES / f'{order}.eml', write=True)
    copy.write_bytes(data)
    out = {'order': order, 'to': route['to'], 'message_id': message['Message-ID'], 'in_reply_to': route['message_id'],
           'copy': copy.relative_to(root).as_posix(), 'draft': draft.relative_to(root).as_posix(), 'findings': findings}
    if dry_run:
        return dict(out, status='dry-run')
    reply_module.require_owner_send_allowed(root)
    reply = {'state': 'pending', 'to': route['to'], 'reply_message_id': message['Message-ID'],
             'message_id': route['message_id'], 'from_address': from_address,
             'subject_sent': message['Subject'], 'copy': out['copy'],
             'body_sha256': hashlib.sha256(body.encode('utf-8')).hexdigest()}
    state['orders'][order] = {'status': result['status'], 'findings': findings, 'draft': out['draft'], 'reply': reply}
    write_json(inside(root, REQUESTS, write=True), state)
    try:
        reply_module.require_owner_send_allowed(root)
    except DeskError:
        reply['state'] = 'not-sent'
        write_json(inside(root, REQUESTS, write=True), state)
        raise
    try:
        transport(host, port, from_address, [route['to']], data)
    except (ConnectionRefusedError, smtplib.SMTPConnectError, smtplib.SMTPRecipientsRefused,
            smtplib.SMTPSenderRefused) as error:
        reply['state'] = 'not-sent'
        write_json(inside(root, REQUESTS, write=True), state)
        raise DeskError(f'reply not sent: {error}') from None
    except Exception as error:  # timeout or a broken connection mid-send: outcome unknown
        raise Uncertain(f'reply outcome unknown ({error}); run check-reply, and never resend on your own') from None
    reply['state'] = 'sent'
    write_json(inside(root, REQUESTS, write=True), state)
    return dict(out, status='sent')


def check_reply(root: Path, *, order: str, mailpit: str | None = None, get=None) -> dict:
    """Read-only Mailpit check, as reply.py check: only an exact match proves delivery."""
    default = mailpit_getter(reply_module.mailpit_endpoint(root, mailpit))
    get = get or default
    state = load_requests(root)
    reply = (state['orders'].get(order) or {}).get('reply') or {}
    if not reply.get('reply_message_id'):
        return {'order': order, 'state': reply.get('state', 'none'), 'found': 0, 'note': 'no reply was attempted'}
    rows, partial = reply_module.mailpit_rows(get, reply)
    exact = len(rows)
    if exact and reply['state'] == 'pending':
        reply['state'] = 'sent'
        write_json(inside(root, REQUESTS, write=True), state)
    # A listed Message-ID proves too little for an outbound animation. Verify
    # the current destination copy's actual thread, envelope and body. This
    # per-order observation never sends mail or changes calendar/business state.
    receipt_path = inside(root, REPLIES / f'{order}-receipt.json', write=True)
    verified = False
    if exact == 1 and partial == 0 and reply.get('message_id') and reply.get('from_address'):
        raw = reply_module.mailpit_raw(get, rows[0])
        checks = reply_module.destination_checks(raw, reply, reply['from_address']) if raw is not None else None
        verified = bool(checks and all(value is True for value in checks.values()))
    current = {'version': 1, 'order': order, 'reply_message_id': reply['reply_message_id'],
               'body_sha256': reply.get('body_sha256'), 'verified': verified}
    previous = {}
    if receipt_path.is_file():
        try:
            previous = json.loads(receipt_path.read_text(encoding='utf-8'))
        except (ValueError, OSError):
            pass
    if not isinstance(previous, dict) or any(previous.get(k) != v for k, v in current.items()):
        write_json(receipt_path, dict(current, at=datetime.now(timezone.utc).isoformat()))
    result = {'order': order, 'message_id': reply['reply_message_id'], 'found': exact, 'partial': partial,
              'destination_verified': verified,
              'state': reply['state']}
    if reply['state'] == 'pending':
        result['note'] = ('delivery is still uncertain: not finding the reply does not prove it was not sent. '
                          'Do not resend; record a dependency for the Director or the owner')
    return result


# ---------------------------------------------------------------- book

def _demo_booking_authority(root: Path, order: str, expect: dict | None, result: dict) -> None:
    if not expect or not all(expect.get(key) for key in ('date', 'start', 'end', 'zone')):
        raise DeskError('demo booking requires the approved order date, start, end and timezone')
    marker = root.parent / (root.name + '-work') / 'demo-desk.json'
    objectives = root / 'current-objectives.json'
    sender_path = root / 'sender-records' / f'{order}.json'

    def local_record(path):
        if path.resolve() != path or not path.is_file():
            raise DeskError('trusted local demo booking record is missing or redirected')
        with path.open('rb') as fh:
            raw = fh.read(262145)
        if len(raw) > 262144:
            raise DeskError('trusted local demo booking record is too large')
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise DeskError('trusted local demo booking record is not an object')
        return data

    mark, state, capture = map(local_record, (marker, objectives, sender_path))
    run, task = state.get('run'), state.get('current_task')
    scope_confirmed = (mark.get('demo') is True and mark.get('desk') == str(root.resolve())
                       and isinstance(run, dict) and run.get('enabled') is True
                       and isinstance(task, dict) and task.get('state') == 'open'
                       and task.get('order') == f'work-orders/{order}/order.md')
    if not scope_confirmed:
        raise DeskError('calendar booking needs the owner-marked demo desk and this admitted running order')
    reply_module.require_owner_send_allowed(root)
    reply_module.smtp_endpoint(root, None, None)
    mailpit_getter(reply_module.mailpit_endpoint(root, None))  # validate local route; do not connect
    text = complete_order_text(root, order)
    sender = str(capture.get('from') or '')
    if (capture.get('schema') != ledger_module.SENDER_SCHEMA or capture.get('number') != order
            or capture.get('source') != 'mailpit' or capture.get('sender_kind') != 'known_external'
            or capture.get('domain_mismatch') or capture.get('reply_to') not in (None, sender)
            or re.fullmatch(r'dispatch@[a-z0-9][a-z0-9.-]*\.test', sender, re.IGNORECASE) is None
            or str(order_field(text, 'Work requested') or '').rstrip('.').casefold() != 'yes'
            or order_field(text, 'Work type') != 'Synthetic calendar'
            or result.get('method') != 'REQUEST' or result.get('organizer_is_sender') is not True):
        raise DeskError('no approved synthetic calendar request from the attested local demo sender')


def book(root: Path, *, order: str, invite=None, expect: dict | None = None, demo=False) -> dict:
    # A local lock serializes inspect + overlap comparison + write; another Worker
    # process can never turn a clean pair of concurrent inspections into overlapping bookings.
    with ledger_module.locked(root):
        result = inspect(root, order=order, invite=invite, expect=expect)
        if demo:
            _demo_booking_authority(root, order, expect, result)
        if result['status'] == 'booked':
            return {'status': 'already-booked', 'order': order, 'event': result['event']}
        if result['status'] != 'bookable':
            raise DeskError(f'order {order} invite is {result["status"]}: the calendar is left unchanged'
                            + ('; ask the original sender with ask' if result['status'] in ASK else ''))
        calendar = load_calendar(root)
        event = {key: result['event'][key] for key in EVENT_KEYS}
        calendar['events'] = sorted(calendar['events'] + [event], key=lambda e: (e['start_utc'], e['id']))
        if demo or (root / 'current-objectives.json').exists():
            try:
                reply_module.require_owner_send_allowed(root)
            except DeskError:
                raise DeskError('owner STOP is active or cannot be verified; no event was booked') from None
        write_json(inside(root, CALENDAR, write=True), calendar)
        return {'status': 'booked', 'order': order, 'event': event, 'calendar': CALENDAR.as_posix()}


# ---------------------------------------------------------------- command line

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True, help='desk root')
    commands = parser.add_subparsers(dest='command', required=True)

    def invite_options(command):
        command.add_argument('--order', required=True)
        command.add_argument('--invite', help='the invite file in the order folder, when it holds more than one')
        command.add_argument('--expect-date', help="the request's own date, YYYY-MM-DD")
        command.add_argument('--expect-start', help="the request's own start time, HH:MM")
        command.add_argument('--expect-end', help="the request's own end time, HH:MM")
        command.add_argument('--expect-zone', help="the request's own time zone, e.g. Europe/London")

    invite_options(commands.add_parser('inspect'))
    asking = commands.add_parser('ask')
    invite_options(asking)
    asking.add_argument('--to', required=True)
    asking.add_argument('--from-address', default=None, help="optional; must be the desk's own mailbox")
    asking.add_argument('--smtp-host', default=None, help='optional; default from DESK/mail.json')
    asking.add_argument('--smtp-port', default=None, type=int, help='optional; default from DESK/mail.json')
    asking.add_argument('--dry-run', action='store_true', help='write the draft and copy only; send nothing')
    look = commands.add_parser('check-reply')
    look.add_argument('--order', required=True)
    look.add_argument('--mailpit', default=None, help='optional; default from DESK/mail.json')
    invite_options(commands.add_parser('book'))
    invite_options(commands.add_parser('book-demo'))
    args = parser.parse_args(argv)
    try:
        root = desk_root(args.root)
        if args.command == 'check-reply':
            result = check_reply(root, order=args.order, mailpit=args.mailpit)
        else:
            options = dict(order=args.order, invite=args.invite,
                           expect={'date': args.expect_date, 'start': args.expect_start, 'end': args.expect_end,
                                   'zone': args.expect_zone})
            if args.command == 'inspect':
                result = inspect(root, **options)
            elif args.command in ('book', 'book-demo'):
                result = book(root, demo=args.command == 'book-demo', **options)
            else:
                result = ask(root, to=args.to, from_address=args.from_address, smtp_host=args.smtp_host,
                             smtp_port=args.smtp_port, dry_run=args.dry_run, **options)
    except Uncertain as error:
        print(json.dumps({'uncertain': str(error)}))
        return 3
    except (DeskError, OSError, json.JSONDecodeError, OverflowError, ValueError) as error:
        print(json.dumps({'error': str(error)}))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
