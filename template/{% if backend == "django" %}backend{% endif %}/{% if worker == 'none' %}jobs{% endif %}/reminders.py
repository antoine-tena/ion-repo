"""Day-before reminders: a registry of sources, the project's own (a booking, a class, a delivery).

The template knows no booking model. A project declares in the `jobs_handlers.py` of its app a
function that, given the calendar day to remind, returns what must be sent:

    @reminder_source("bookings")
    def booking_reminders(day: date) -> Iterable[Reminder]:
        for booking in Booking.objects.filter(starts_on=day):
            yield Reminder(ref=str(booking.pk), event_type="mail.send", payload={...})

The scheduler runs `send_day_before_reminders` once a day, at `REMINDER_HOUR` in `TIME_ZONE`
("the day before" is a calendar day, not 24 hours). Each reminder goes into the Outbox with the key
`reminder:<source>:<day>:<ref>`: the job running again, or the scheduler restarting, sends nothing
twice. Nothing is sent for a booking made after that hour: the next run looks at the day after.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

import structlog
from django.db import transaction
from django.utils import timezone

from jobs.publisher import publish

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class Reminder:
    ref: str  # stable id of the thing reminded (the booking's pk): the idempotency key's tail
    event_type: str  # an Outbox handler (`mail.send`)
    payload: dict[str, Any] = field(default_factory=dict)


type ReminderSource = Callable[[date], Iterable[Reminder]]

_SOURCES: dict[str, ReminderSource] = {}


def reminder_source(name: str) -> Callable[[ReminderSource], ReminderSource]:
    def register(source: ReminderSource) -> ReminderSource:
        if name in _SOURCES and _SOURCES[name] is not source:
            raise ValueError(f"Reminder source already registered: {name}")
        _SOURCES[name] = source
        return source

    return register


def reminder_key(source: str, day: date, ref: str) -> str:
    return f"reminder:{source}:{day.isoformat()}:{ref}"


def send_day_before_reminders(*, today: date | None = None) -> int:
    """Queue tomorrow's reminders of every source; the number of reminders asked for."""
    target = (today or timezone.localdate()) + timedelta(days=1)
    queued = 0
    for name, source in sorted(_SOURCES.items()):
        with transaction.atomic():
            for reminder in source(target):
                publish(
                    reminder.event_type,
                    reminder.payload,
                    idempotency_key=reminder_key(name, target, reminder.ref),
                )
                queued += 1
        logger.info("reminders.queued", source=name, day=target.isoformat(), total=queued)
    return queued
