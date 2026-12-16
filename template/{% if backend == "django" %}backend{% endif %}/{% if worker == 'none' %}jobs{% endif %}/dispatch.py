"""Run the Outbox events that are due: claim a batch, call each handler, record the outcome.

At-least-once: a handler that succeeded but whose row was not marked (the process died) runs again
once its claim expires, so every handler is idempotent ([OUTBOX]). Several dispatchers never take
the same row (`SKIP LOCKED` on PostgreSQL; SQLite, used for development, has one writer at a time).
"""

from datetime import datetime, timedelta

import structlog
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from jobs.handlers import handler_for
from jobs.models import OutboxEvent, OutboxStatus

logger = structlog.get_logger(__name__)

BATCH_SIZE = 50
# A claim older than this is a dispatcher that died: the row is due again.
LOCK_TIMEOUT = timedelta(minutes=5)
RETRY_BASE_DELAY = timedelta(seconds=30)
RETRY_MAX_DELAY = timedelta(hours=1)
LAST_ERROR_MAX_LENGTH = 200


def retry_delay(retry_count: int) -> timedelta:
    """30 s, 1 min, 2 min, 4 min… up to an hour."""
    return min(RETRY_BASE_DELAY * (1 << (retry_count - 1)), RETRY_MAX_DELAY)


def claim_due(now: datetime, *, batch_size: int = BATCH_SIZE) -> list[int]:
    """Mark the oldest due events as claimed and return their ids."""
    due = Q(status=OutboxStatus.PENDING) & (
        Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now)
    )
    unclaimed = Q(locked_at__isnull=True) | Q(locked_at__lt=now - LOCK_TIMEOUT)
    with transaction.atomic():
        rows = OutboxEvent.objects.select_for_update(skip_locked=True).filter(due, unclaimed)
        ids = list(rows.order_by("created_at", "pk").values_list("pk", flat=True)[:batch_size])
        OutboxEvent.objects.filter(pk__in=ids).update(locked_at=now)
    return ids


def run_event(event: OutboxEvent, now: datetime) -> None:
    """Call the handler; success blanks the payload, an error is written in the row."""
    try:
        handler_for(event.event_type)(event.payload)
    except Exception as exc:  # a handler's failure is recorded in its row, never raised here
        record_failure(event, exc, now)
        return
    OutboxEvent.objects.filter(pk=event.pk).update(
        status=OutboxStatus.DONE, payload={}, processed_at=now, locked_at=None, last_error=""
    )
    logger.info("outbox.done", event_id=event.pk, event_type=event.event_type)


def record_failure(event: OutboxEvent, exc: Exception, now: datetime) -> None:
    attempts = event.retry_count + 1
    final = attempts >= event.max_retries
    OutboxEvent.objects.filter(pk=event.pk).update(
        retry_count=attempts,
        locked_at=None,
        last_error=type(exc).__name__[:LAST_ERROR_MAX_LENGTH],
        status=OutboxStatus.FAILED if final else OutboxStatus.PENDING,
        failed_at=now if final else None,
        next_attempt_at=None if final else now + retry_delay(attempts),
    )
    logger.warning(
        "outbox.failed" if final else "outbox.retry",
        event_id=event.pk,
        event_type=event.event_type,
        attempts=attempts,
        error=type(exc).__name__,
    )


def dispatch_due(*, now: datetime | None = None, batch_size: int = BATCH_SIZE) -> int:
    """Run the due events; the number of events run (done or failed)."""
    moment = now or timezone.now()
    ids = claim_due(moment, batch_size=batch_size)
    for event in OutboxEvent.objects.filter(pk__in=ids).order_by("created_at", "pk"):
        run_event(event, moment)
    return len(ids)
