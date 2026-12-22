"""Verified payment webhooks: idempotency lock, durable WebhookEvent trace and Outbox routing."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import stripe
import structlog
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from jobs.handlers import is_registered
from jobs.models import OutboxEvent, OutboxStatus
from jobs.publisher import publish
from payments.models import PaymentProvider, WebhookEvent, WebhookEventStatus
from payments.stripe_client import as_record

logger = structlog.get_logger(__name__)

LOCK_PROCESSED = "processed"
PROCESSING_TTL_SECONDS = 30
PROCESSED_TTL_SECONDS = 7200
ERROR_MESSAGE_LIMIT = 1000
HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_SERVER_ERROR = 500
REFERENCE_LOG_LIMIT = 20
REFERENCE_MAX_LENGTH = 100
EVENT_HELLOASSO_NOTIFICATION = "payments.helloasso.notification"


@dataclass(frozen=True)
class EventLock:
    """Two-level cache lock preventing concurrent or duplicate webhook delivery."""

    acquired: bool
    mark_processed: Callable[[], object]
    release: Callable[[], object]


def acquire_event_lock(provider: str, event_id: str) -> EventLock:
    """Acquire a short-lived processing lock unless `event_id` is already marked processed."""
    lock_key = f"payments_webhook_lock:{provider}:{event_id}"
    already_processed = cache.get(lock_key) == LOCK_PROCESSED
    acquired = bool(cache.add(lock_key, "processing", timeout=PROCESSING_TTL_SECONDS))
    return EventLock(
        acquired=acquired and not already_processed,
        mark_processed=lambda: cache.set(lock_key, LOCK_PROCESSED, timeout=PROCESSED_TTL_SECONDS),
        release=lambda: cache.delete(lock_key),
    )


def stripe_outbox_event_type(stripe_event_type: str) -> str:
    """Map a Stripe event type (e.g. `checkout.session.completed`) to its Outbox event name."""
    return f"payments.stripe.{stripe_event_type}"


def verify_stripe_signature(body: bytes, signature: str, secret: str) -> dict[str, Any] | None:
    """Cryptographically verify a Stripe webhook payload; return None if invalid."""
    try:
        event = stripe.Webhook.construct_event(  # type: ignore[no-untyped-call]
            body, signature, secret
        )
        return as_record(event)
    except ValueError, stripe.SignatureVerificationError:
        logger.warning("payments.stripe_invalid_signature")
        return None


def _event_record(provider: str, event: dict[str, Any], event_id: str) -> WebhookEvent:
    record, _ = WebhookEvent.objects.get_or_create(
        provider=provider,
        event_id=event_id,
        defaults={
            "event_type": str(event.get("type") or ""),
            "livemode": bool(event.get("livemode")),
        },
    )
    WebhookEvent.objects.filter(pk=record.pk).update(attempts=F("attempts") + 1)
    return record


def _finish_record(record: WebhookEvent, status: str, error: str = "") -> None:
    WebhookEvent.objects.filter(pk=record.pk).update(
        status=status,
        error=error[:ERROR_MESSAGE_LIMIT],
        processed_at=timezone.now(),
    )


def dispatch_stripe_webhook(body: bytes, signature: str) -> int:
    """Verify, record and queue a Stripe webhook event into the Outbox; return HTTP status."""
    secret: str = getattr(settings, "STRIPE_WEBHOOK_SECRET", "")
    if not secret:
        logger.error("payments.stripe_webhook_secret_missing")
        return HTTP_SERVER_ERROR
    event = verify_stripe_signature(body, signature, secret)
    if event is None:
        return HTTP_BAD_REQUEST
    return _handle_verified_stripe_event(event)


def _handle_verified_stripe_event(event: dict[str, Any]) -> int:
    event_id = str(event.get("id") or event.get("data", {}).get("object", {}).get("id") or "")
    if not event_id:
        return HTTP_BAD_REQUEST
    lock = acquire_event_lock(PaymentProvider.STRIPE, event_id)
    if not lock.acquired:
        logger.info("payments.stripe_event_already_handled", event_id=event_id)
        return HTTP_OK

    record = _event_record(PaymentProvider.STRIPE, event, event_id)
    if record.status in (WebhookEventStatus.PROCESSED, WebhookEventStatus.IGNORED):
        lock.mark_processed()
        return HTTP_OK

    outbox_type = stripe_outbox_event_type(str(event.get("type") or ""))
    try:
        if is_registered(outbox_type):
            with transaction.atomic():
                publish(
                    outbox_type,
                    {"event": event},
                    idempotency_key=f"webhook:stripe:{event_id}",
                )
                _finish_record(record, WebhookEventStatus.PROCESSED)
        else:
            _finish_record(record, WebhookEventStatus.IGNORED)
    except Exception as exc:
        logger.exception("payments.stripe_webhook_failed", event_id=event_id)
        _finish_record(record, WebhookEventStatus.FAILED, f"{exc.__class__.__name__}: {exc}")
        lock.release()
        return HTTP_SERVER_ERROR

    lock.mark_processed()
    return HTTP_OK


def queue_helloasso_notification(reference: object) -> bool:
    """Queue a HelloAsso notification for API verification in the Outbox.

    HelloAsso does not sign notifications: the reference only tells the worker which record
    to read back from HelloAsso's API. It sends several per order (order, payment, refund), and
    anyone can send one: a reference is merged only with one still waiting, never with one already
    read, or an early or forged call would hide the payment that follows.
    """
    ref = str(reference or "").strip()
    if not ref or len(ref) > REFERENCE_MAX_LENGTH:
        logger.info("payments.helloasso_notification_ignored", reference=ref[:REFERENCE_LOG_LIMIT])
        return False
    is_waiting = OutboxEvent.objects.filter(
        event_type=EVENT_HELLOASSO_NOTIFICATION,
        status=OutboxStatus.PENDING,
        locked_at__isnull=True,
        payload__reference=ref,
    ).exists()
    if not is_waiting:
        publish(EVENT_HELLOASSO_NOTIFICATION, {"reference": ref})
    return True
