"""Validate a single iCalendar event without taking any calendar action."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class CalendarValidationError(ValueError):
    """The event cannot be validated against the approved window."""


class UnsupportedCalendarError(CalendarValidationError):
    """The event needs semantics or time-zone data outside this parser."""


@dataclass(frozen=True)
class EventWindow:
    """A half-open interval. All-day values have dates and no timezone."""

    start: date | datetime
    end: date | datetime
    timezone: str | None


_PROPERTY = re.compile(r"([A-Za-z0-9-]+)(?=[:;])")
_PARAMETER = r';([A-Za-z0-9-]+)=(?:"([^"]*)"|([^;:"\s]+))'
_DATE_LINE = re.compile(r"[A-Za-z0-9-]+(?P<params>(?:" + _PARAMETER + r")*):(?P<value>.*)")
_DATE = re.compile(r"[0-9]{8}")
_TIMESTAMP = re.compile(r"[0-9]{8}T[0-9]{6}Z?")
_EXTENDING = {"DURATION", "RRULE", "RDATE", "EXDATE", "EXRULE", "RECURRENCE-ID"}


def _lines(text):
    if isinstance(text, bytes):
        try:
            text = text.decode("utf-8-sig")
        except UnicodeError as exc:
            raise CalendarValidationError("Calendar text must be UTF-8") from exc
    if not isinstance(text, str):
        raise CalendarValidationError("Calendar text must be a string or UTF-8 bytes")
    # Unfold only RFC content-line folds. Escaped newlines remain inert text.
    text = re.sub(r"\r?\n[ \t]", "", text.removeprefix("\ufeff")).replace("\r\n", "\n")
    if "\r" in text or "\x00" in text:
        raise CalendarValidationError("Invalid calendar line endings")
    return text.rstrip("\n").split("\n")


def _local_time(clock, name):
    try:
        zone = ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
        raise UnsupportedCalendarError("IANA time zone is unknown or unavailable") from exc
    valid = {}
    for fold in (0, 1):
        candidate = clock.replace(tzinfo=zone, fold=fold)
        try:
            utc = candidate.astimezone(timezone.utc)
            if utc.astimezone(zone).replace(tzinfo=None) == clock:
                valid.setdefault(utc, candidate)
        except OverflowError as exc:
            raise CalendarValidationError("Local time is outside the supported range") from exc
    if len(valid) != 1:
        raise CalendarValidationError("Local time is ambiguous or nonexistent")
    return next(iter(valid.values()))


def _endpoint(line):
    parsed = _DATE_LINE.fullmatch(line)
    if parsed is None:
        raise CalendarValidationError("Malformed event date or time property")
    params = {}
    for key, quoted, bare in re.findall(_PARAMETER, parsed["params"]):
        key = key.upper()
        if key in params:
            raise CalendarValidationError("Repeated event date or time parameter")
        params[key] = quoted or bare
    tzid = params.get("TZID")
    value, kind = parsed["value"], params.get("VALUE", "DATE-TIME").upper()
    if kind == "DATE" and tzid is None and _DATE.fullmatch(value):
        try:
            return datetime.strptime(value, "%Y%m%d").date(), None
        except ValueError as exc:
            raise CalendarValidationError("Invalid event date") from exc
    if kind != "DATE-TIME" or not _TIMESTAMP.fullmatch(value):
        raise CalendarValidationError("Invalid event date or time form")
    is_utc = value.endswith("Z")
    if is_utc and tzid is not None:
        raise CalendarValidationError("UTC event time also specifies a time zone")
    try:
        clock = datetime.strptime(value.removesuffix("Z"), "%Y%m%dT%H%M%S")
    except ValueError as exc:
        raise CalendarValidationError("Invalid event date or time") from exc
    if is_utc:
        return clock.replace(tzinfo=timezone.utc), "UTC"
    if not tzid:
        raise UnsupportedCalendarError("Floating event times need an explicit time zone")
    return _local_time(clock, tzid), tzid


def _comparable(value):
    if isinstance(value, datetime):
        try:
            if value.utcoffset() is None:
                raise CalendarValidationError("Timestamps must be time-zone aware")
            return value.astimezone(timezone.utc)
        except OverflowError as exc:
            raise CalendarValidationError("Timestamp is outside the supported range") from exc
    if isinstance(value, date):
        return value
    raise CalendarValidationError("Expected a date or a time-zone-aware timestamp")


def _bounds(start, end):
    first, last = _comparable(start), _comparable(end)
    if type(first) is not type(last) or first >= last:
        raise CalendarValidationError("Event endpoints must be the same kind and end after start")
    return first, last


def parse_event(text):
    """Extract one explicit interval from a bare VEVENT or one VCALENDAR wrapper."""
    lines = _lines(text)
    if lines[0].upper() == "BEGIN:VCALENDAR" and lines[-1].upper() == "END:VCALENDAR":
        lines = lines[1:-1]
    inside = ended = False
    endpoints = {}
    for line in lines:
        prop = _PROPERTY.match(line)
        if prop is None:
            raise CalendarValidationError("Malformed calendar content line")
        name = prop[1].upper()
        if line.upper() == "BEGIN:VEVENT" and not inside and not ended:
            inside = True
        elif line.upper() == "END:VEVENT" and inside:
            inside, ended = False, True
        elif name in {"BEGIN", "END"}:
            raise UnsupportedCalendarError("Only one plain VEVENT is supported")
        elif name in {"DTSTART", "DTEND"}:
            if not inside or name in endpoints:
                raise CalendarValidationError("Misplaced or repeated event endpoint")
            endpoints[name] = _endpoint(line)
        elif inside and name in _EXTENDING:
            raise UnsupportedCalendarError("Recurrence and duration properties are unsupported")
    if not ended or set(endpoints) != {"DTSTART", "DTEND"}:
        raise CalendarValidationError("A complete event requires explicit start and end")
    start, start_zone = endpoints["DTSTART"]
    end, end_zone = endpoints["DTEND"]
    if start_zone != end_zone:
        raise CalendarValidationError("Event endpoints specify different time zones")
    _bounds(start, end)
    return EventWindow(start, end, start_zone)


def _approved(value):
    if isinstance(value, str):
        try:
            return date.fromisoformat(value) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else datetime.fromisoformat(value)
        except ValueError as exc:
            raise CalendarValidationError("Approved date or timestamp is invalid") from exc
    return value


def validate_event(text, *, expected_start, expected_end, expected_timezone=None):
    """Require the approved instants or dates and, if given, the explicit zone."""
    event = parse_event(text)
    approved = _bounds(_approved(expected_start), _approved(expected_end))
    if _bounds(event.start, event.end) != approved:
        raise CalendarValidationError("Event does not match the approved start and end")
    if expected_timezone is not None and event.timezone != expected_timezone:
        raise CalendarValidationError("Event does not match the approved time zone")
    return event


def windows_overlap(left, right):
    """Compare half-open intervals of the same kind, using UTC for timestamps."""
    first, last = _bounds(left.start, left.end)
    other_first, other_last = _bounds(right.start, right.end)
    if type(first) is not type(other_first):
        raise UnsupportedCalendarError("All-day and timed windows require a shared calendar time zone")
    return first < other_last and other_first < last
