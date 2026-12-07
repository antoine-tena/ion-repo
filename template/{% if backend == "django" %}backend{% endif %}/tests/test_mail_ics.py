from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.core.mail import EmailMessage
from django.test import override_settings
from django.utils import timezone

from config.timeutils import local_to_utc
from mailing.ics import CalendarEvent, attach_event, build_ics, event_uid, send_event_mail
from tests.mail_fakes import FakeRelay, relays

PARIS = ZoneInfo("Europe/Paris")
DOMAIN = "example.com"
NOW = datetime(2027, 1, 1, 8, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _paris() -> Iterator[None]:
    with timezone.override(PARIS), override_settings(TIME_ZONE="Europe/Paris"):
        yield


def _event(**changes: object) -> CalendarEvent:
    fields: dict[str, object] = {
        "key": "booking-42",
        "summary": "Haircut",
        "start": datetime(2027, 1, 15, 14, 30),
        "end": datetime(2027, 1, 15, 15, 15),
        "description": "Bring a photo",
        "location": "1 rue de la Paix, Paris",
    }
    return CalendarEvent(**{**fields, **changes})  # type: ignore[arg-type]


def _lines(text: str) -> list[str]:
    return text.removesuffix("\r\n").split("\r\n")


def test_times_are_utc_and_match_local_to_utc() -> None:
    lines = _lines(build_ics(_event(), domain=DOMAIN, now=NOW))

    assert "DTSTART:20270115T133000Z" in lines
    assert "DTEND:20270115T141500Z" in lines
    assert "DTSTAMP:20270101T080000Z" in lines
    start = next(line for line in lines if line.startswith("DTSTART:"))
    assert start.endswith("Z")
    assert start == "DTSTART:" + local_to_utc(datetime(2027, 1, 15, 14, 30)).strftime(
        "%Y%m%dT%H%M%SZ"
    )
    assert "X-WR-TIMEZONE:Europe/Paris" in lines


def test_summer_time_shifts_the_utc_stamp() -> None:
    event = _event(start=datetime(2027, 7, 15, 14, 30), end=datetime(2027, 7, 15, 15, 0))

    assert "DTSTART:20270715T123000Z" in _lines(build_ics(event, domain=DOMAIN, now=NOW))


def test_a_confirmed_event_has_a_display_alarm_with_a_trigger() -> None:
    lines = _lines(build_ics(_event(), domain=DOMAIN, now=NOW))

    alarm = lines[lines.index("BEGIN:VALARM") : lines.index("END:VALARM") + 1]
    assert alarm == [
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        "TRIGGER:-PT1H",
        "DESCRIPTION:Haircut",
        "END:VALARM",
    ]


def test_the_reminder_lead_time_is_written_as_a_duration() -> None:
    event = _event(reminder=timedelta(days=1, hours=2, minutes=30))

    assert "TRIGGER:-P1DT2H30M" in _lines(build_ics(event, domain=DOMAIN, now=NOW))


def test_an_update_keeps_the_uid_and_raises_the_sequence() -> None:
    first = _lines(build_ics(_event(), domain=DOMAIN, now=NOW))
    moved = _event(
        start=datetime(2027, 1, 16, 10, 0), end=datetime(2027, 1, 16, 10, 45), sequence=1
    )
    second = _lines(build_ics(moved, domain=DOMAIN, now=NOW))

    assert "UID:booking-42@example.com" in first
    assert "UID:booking-42@example.com" in second
    assert event_uid("booking-42", DOMAIN) == "booking-42@example.com"
    assert "SEQUENCE:0" in first
    assert "SEQUENCE:1" in second
    assert "DTSTART:20270116T090000Z" in second


def test_a_cancellation_has_the_same_uid_and_no_alarm() -> None:
    lines = _lines(build_ics(_event(sequence=2), domain=DOMAIN, cancel=True, now=NOW))

    assert "METHOD:CANCEL" in lines
    assert "STATUS:CANCELLED" in lines
    assert "UID:booking-42@example.com" in lines
    assert "SEQUENCE:2" in lines
    assert "BEGIN:VALARM" not in lines


def test_lines_are_crlf_and_folded_at_75_octets() -> None:
    text = build_ics(
        _event(description="é" * 80 + ", long; text\nsecond line"), domain=DOMAIN, now=NOW
    )

    assert text.endswith("\r\n")
    assert "\n" not in text.replace("\r\n", "")
    physical = text.removesuffix("\r\n").split("\r\n")
    assert all(len(line.encode()) <= 75 for line in physical)
    assert any(line.startswith(" ") for line in physical)
    unfolded = text.replace("\r\n ", "")
    assert "DESCRIPTION:" + "é" * 80 + "\\, long\\; text\\nsecond line" in unfolded


def test_the_attachment_is_text_calendar_with_the_method() -> None:
    message = EmailMessage(subject="Confirmed", body="See you", to=["alice@example.com"])

    attach_event(message, _event(), domain=DOMAIN)

    part = message.attachments[0]
    assert part.get_content_type() == "text/calendar"
    assert part.get_param("method") == "PUBLISH"
    assert part.get_filename() == "event.ics"
    assert "BEGIN:VEVENT" in part.get_payload(decode=True).decode()
    assert "method=" in part["Content-Type"]


def test_a_cancellation_is_attached_with_method_cancel() -> None:
    message = EmailMessage(subject="Cancelled", body="Sorry", to=["alice@example.com"])

    attach_event(message, _event(), domain=DOMAIN, cancel=True)

    assert message.attachments[0].get_param("method") == "CANCEL"


@pytest.mark.django_db
def test_the_event_mail_leaves_through_the_default_mailer() -> None:
    FakeRelay.reset()
    message = EmailMessage(
        subject="Confirmed", body="See you", from_email="site@example.com", to=["alice@example.com"]
    )

    with override_settings(MAILERS=relays()):
        assert send_event_mail(message, _event(), domain=DOMAIN) == 1

    ((_, sent),) = FakeRelay.sent
    assert sent.attachments[0].get_content_type() == "text/calendar"
