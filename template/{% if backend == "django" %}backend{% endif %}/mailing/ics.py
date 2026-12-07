"""An RFC 5545 event attached to a mail: the confirmation that lands in the customer's calendar.

Written by hand rather than with a library: the format is three rules (line folding, escaping,
UTC stamps) and one more dependency is one more thing to keep up to date.

- The `UID` is stable (`event_uid`): an update carries the same UID and a higher `SEQUENCE`, a
  cancellation the same UID again with `METHOD:CANCEL` and `STATUS:CANCELLED`, so the calendar
  replaces the event instead of adding a second one.
- Times are UTC (`...Z`): a `TZID` needs a `VTIMEZONE` block that calendars read differently.
  A wall-clock time typed by a person goes through `local_to_utc` ([LOCAL-TIME]); the zone is
  also announced in `X-WR-TIMEZONE`, so the calendar shows the event in the venue's time.
- A confirmed event has a `VALARM` (`ACTION:DISPLAY`) reminder; a cancelled one has none.
- The mail leaves through `send_event_mail`, so `mailers.default` (relays, quota, bounces) applies.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.mime.text import MIMEText

from config.timeutils import local_to_utc
from django.conf import settings
from django.core.mail import EmailMessage

from mailing.delivery import send_with_retries

ICS_LINE_OCTETS = 75
PRODID = "-//Ion//Booking//EN"
DEFAULT_REMINDER = timedelta(hours=1)
FILENAME = "event.ics"


@dataclass(frozen=True)
class CalendarEvent:
    """What the calendar shows; `start` and `end` are naive wall-clock times (project zone)."""

    key: str
    summary: str
    start: datetime
    end: datetime
    description: str = ""
    location: str = ""
    url: str = ""
    sequence: int = 0
    reminder: timedelta = DEFAULT_REMINDER


def event_uid(key: str, domain: str) -> str:
    """The UID never changes for one booking: `key` is its stable identifier (not its date)."""
    return f"{key}@{domain}"


def _escape(value: str) -> str:
    """Backslash first, or the escapes of the characters after it would be escaped again."""
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _fold(line: str) -> str:
    """Fold at 75 octets (not characters), never inside a UTF-8 sequence."""
    raw = line.encode("utf-8")
    if len(raw) <= ICS_LINE_OCTETS:
        return line
    chunks: list[bytes] = []
    start = 0
    limit = ICS_LINE_OCTETS
    while start < len(raw):
        end = min(start + limit, len(raw))
        while end > start and end < len(raw) and (raw[end] & 0xC0) == 0x80:  # continuation byte
            end -= 1
        chunks.append(raw[start:end])
        start = end
        limit = ICS_LINE_OCTETS - 1  # the leading space of a continuation line counts
    return "\r\n ".join(chunk.decode("utf-8") for chunk in chunks)


def _stamp(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _trigger(delta: timedelta) -> str:
    minutes = int(delta.total_seconds() // 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    day_part = f"{days}D" if days else ""
    time_part = "".join(f"{value}{unit}" for value, unit in ((hours, "H"), (minutes, "M")) if value)
    if not day_part and not time_part:
        return "PT0S"
    return f"-P{day_part}" + (f"T{time_part}" if time_part else "")


def build_ics(
    event: CalendarEvent, *, domain: str, cancel: bool = False, now: datetime | None = None
) -> str:
    """The `.ics` text (CRLF, folded); `cancel`: `METHOD:CANCEL`, `STATUS:CANCELLED`."""
    stamp = _stamp(now or datetime.now(UTC))
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        f"METHOD:{'CANCEL' if cancel else 'PUBLISH'}",
        f"X-WR-TIMEZONE:{settings.TIME_ZONE}",
        "BEGIN:VEVENT",
        f"UID:{event_uid(event.key, domain)}",
        f"SEQUENCE:{event.sequence}",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{_stamp(local_to_utc(event.start))}",
        f"DTEND:{_stamp(local_to_utc(event.end))}",
        f"SUMMARY:{_escape(event.summary)}",
    ]
    if event.description:
        lines.append(f"DESCRIPTION:{_escape(event.description)}")
    if event.location:
        lines.append(f"LOCATION:{_escape(event.location)}")
    if event.url:
        lines.append(f"URL:{_escape(event.url)}")
    lines.append(f"STATUS:{'CANCELLED' if cancel else 'CONFIRMED'}")
    if not cancel:
        lines += [
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            f"TRIGGER:{_trigger(event.reminder)}",
            f"DESCRIPTION:{_escape(event.summary)}",
            "END:VALARM",
        ]
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def attach_event(
    message: EmailMessage, event: CalendarEvent, *, domain: str, cancel: bool = False
) -> None:
    """Attach the event as `text/calendar; method=PUBLISH` (`CANCEL` when cancelling)."""
    method = "CANCEL" if cancel else "PUBLISH"
    part = MIMEText(build_ics(event, domain=domain, cancel=cancel), "calendar", "utf-8")
    part.set_param("method", method)
    part.add_header("Content-Disposition", "attachment", filename=FILENAME)
    message.attach(part)


def send_event_mail(
    message: EmailMessage, event: CalendarEvent, *, domain: str, cancel: bool = False
) -> int:
    """Attach the event and send through `mailers.default` with retries."""
    attach_event(message, event, domain=domain, cancel=cancel)
    return send_with_retries(message)
