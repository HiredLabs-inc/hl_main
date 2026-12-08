"""The calendar invite for a session's classes: one weekly repeating event on
the class days, from the start date through the end date. Written by hand to
RFC 5545, so it needs no library."""

from datetime import datetime, time
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.utils import timezone

from .models import parse_class_days

TZID = "America/Los_Angeles"
PACIFIC = ZoneInfo(TZID)
TITLE = "Hired Labs coding boot camp"
FILENAME = "boot-camp.ics"
MIMETYPE = "text/calendar"

# The US Pacific rules since 2007, so calendars that don't know TZID can still
# place the classes
VTIMEZONE = [
    "BEGIN:VTIMEZONE",
    f"TZID:{TZID}",
    "BEGIN:DAYLIGHT",
    "TZOFFSETFROM:-0800",
    "TZOFFSETTO:-0700",
    "TZNAME:PDT",
    "DTSTART:20070311T020000",
    "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU",
    "END:DAYLIGHT",
    "BEGIN:STANDARD",
    "TZOFFSETFROM:-0700",
    "TZOFFSETTO:-0800",
    "TZNAME:PST",
    "DTSTART:20071104T020000",
    "RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU",
    "END:STANDARD",
    "END:VTIMEZONE",
]


def uid(session) -> str:
    return f"bootcamp-session-{session.pk}@hiredlabs.org"


def _local(value: datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%S")


def _utc(value: datetime) -> str:
    return value.astimezone(ZoneInfo("UTC")).strftime("%Y%m%dT%H%M%SZ")


def escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def fold(line: str) -> str:
    """Lines longer than 75 octets continue on the next line after a space"""
    data = line.encode()
    if len(data) <= 75:
        return line
    parts, start, limit = [], 0, 75
    while start < len(data):
        end = min(start + limit, len(data))
        # Don't split a UTF-8 character
        while end < len(data) and (data[end] & 0xC0) == 0x80:
            end -= 1
        parts.append(data[start:end].decode())
        start, limit = end, 74
    return "\r\n ".join(parts)


def _times(session):
    start = datetime.combine(session.start_date, session.class_start_time)
    end = datetime.combine(session.start_date, session.class_end_time)
    return start, end


def _rrule(session) -> str:
    days = ",".join(parse_class_days(session.class_days))
    # UNTIL is in UTC when DTSTART has a time zone: the end of the last day
    last = datetime.combine(session.end_date, time(23, 59, 59), tzinfo=PACIFIC)
    return f"FREQ=WEEKLY;BYDAY={days};UNTIL={_utc(last)}"


def _description(session) -> str:
    lines = [session.schedule_text, f"Join on Zoom: {session.meeting_url}"]
    if session.location_note:
        lines.append(session.location_note)
    return "\n".join(line for line in lines if line)


def build(session, sequence: int = 0, now=None) -> str:
    """The .ics for session. Its UID stays the same, so a later invite with a
    higher sequence updates the event in people's calendars."""
    start, end = _times(session)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Hired Labs//Boot camp//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        *VTIMEZONE,
        "BEGIN:VEVENT",
        f"UID:{uid(session)}",
        f"SEQUENCE:{sequence}",
        f"DTSTAMP:{_utc(now or timezone.now())}",
        f"DTSTART;TZID={TZID}:{_local(start)}",
        f"DTEND;TZID={TZID}:{_local(end)}",
        f"RRULE:{_rrule(session)}",
        f"SUMMARY:{escape(TITLE)}",
        f"DESCRIPTION:{escape(_description(session))}",
        f"LOCATION:{escape(session.meeting_url)}",
        f"URL:{session.meeting_url}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "".join(fold(line) + "\r\n" for line in lines)


def attachment(session, sequence: int = 0, now=None):
    """(filename, content, mimetype) for an email"""
    return (FILENAME, build(session, sequence, now), MIMETYPE)


def google_link(session) -> str:
    """A link that adds the classes to Google Calendar"""
    start, end = _times(session)
    query = {
        "action": "TEMPLATE",
        "text": TITLE,
        "dates": f"{_local(start)}/{_local(end)}",
        "ctz": TZID,
        "recur": f"RRULE:{_rrule(session)}",
        "details": _description(session),
        "location": session.meeting_url,
    }
    return "https://calendar.google.com/calendar/render?" + urlencode(query)


def ready(session) -> bool:
    """The session has what an invite needs"""
    return bool(
        session.end_date
        and session.class_start_time
        and session.class_end_time
        and session.meeting_url
    )
