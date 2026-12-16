"""Write an event into the Outbox, in the caller's transaction ([OUTBOX])."""

import uuid
from datetime import datetime
from typing import Any

from jobs.handlers import UnknownEventTypeError, is_registered
from jobs.models import OutboxEvent

DEFAULT_MAX_RETRIES = 5


def publish(
    event_type: str,
    payload: dict[str, Any],
    *,
    idempotency_key: str | None = None,
    not_before: datetime | None = None,
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> OutboxEvent:
    """Create the event row; call it inside the `transaction.atomic()` of the business change.

    The row is committed or rolled back with that change: a side effect never leaves for a change
    that did not happen. The same `idempotency_key` published twice keeps the first row. An
    unknown `event_type` fails here, in the request, not later in the dispatcher.
    """
    if not is_registered(event_type):
        raise UnknownEventTypeError(event_type)
    key = idempotency_key or uuid.uuid4().hex
    event, _ = OutboxEvent.objects.get_or_create(
        idempotency_key=key,
        defaults={
            "event_type": event_type,
            "payload": payload,
            "next_attempt_at": not_before,
            "max_retries": max_retries,
        },
    )
    return event
