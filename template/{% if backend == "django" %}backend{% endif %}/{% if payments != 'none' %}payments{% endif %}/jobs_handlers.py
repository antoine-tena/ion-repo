"""Outbox handlers for payment side effects (refunds, Stripe coupons, HelloAsso readback)."""

from collections.abc import Callable
from typing import Any

import stripe
import structlog

from jobs.handlers import handler
from payments.models import PaymentProvider
from payments.refunds import RefundOutcome, issue_refund
from payments.stripe_client import get_stripe_client
from payments.webhooks import EVENT_HELLOASSO_NOTIFICATION

logger = structlog.get_logger(__name__)

EVENT_STRIPE_REFUND = "payments.stripe.refund"
EVENT_STRIPE_DELETE_COUPON = "payments.stripe.delete_coupon"
STRIPE_MISSING_CODE = "resource_missing"

type RefundCallback = Callable[[dict[str, Any], RefundOutcome], None]
type HelloAssoNotificationCallback = Callable[[str], None]

_refund_callbacks: list[RefundCallback] = []
_helloasso_callbacks: list[HelloAssoNotificationCallback] = []


def on_refund_issued(callback: RefundCallback) -> RefundCallback:
    """Register a project callback called after `issue_refund`, again on a retry: idempotent.

    With `outcome.is_manual` (HelloAsso) no money moved: never mark the order as refunded there.
    """
    _refund_callbacks.append(callback)
    return callback


def on_helloasso_notification(
    callback: HelloAssoNotificationCallback,
) -> HelloAssoNotificationCallback:
    """Register a project callback invoked to read back a HelloAsso checkout intent."""
    _helloasso_callbacks.append(callback)
    return callback


@handler(EVENT_STRIPE_REFUND)
def handle_stripe_refund(payload: dict[str, Any]) -> None:
    """Issue a refund idempotently via Stripe (or manual for HelloAsso) and notify callbacks."""
    outcome = issue_refund(
        provider=str(payload.get("provider", PaymentProvider.STRIPE)),
        amount_cents=int(payload["amount_cents"]),
        idempotency_key=str(payload["idempotency_key"]),
        payment_intent_id=payload.get("payment_intent_id"),
        checkout_session_id=payload.get("checkout_session_id"),
    )
    for callback in _refund_callbacks:
        callback(payload, outcome)


@handler(EVENT_STRIPE_DELETE_COUPON)
def handle_stripe_delete_coupon(payload: dict[str, Any]) -> None:
    """Delete a single-use Stripe coupon idempotently."""
    coupon_id = str(payload["coupon_id"])
    try:
        get_stripe_client().v1.coupons.delete(coupon_id)
    except stripe.InvalidRequestError as exc:
        if exc.code != STRIPE_MISSING_CODE:
            raise
        logger.info("payments.stripe_coupon_already_absent", coupon_id=coupon_id, error=str(exc))


@handler(EVENT_HELLOASSO_NOTIFICATION)
def handle_helloasso_notification(payload: dict[str, Any]) -> None:
    """Forward a queued HelloAsso notification reference to registered project callbacks."""
    reference = str(payload.get("reference") or "")
    if not _helloasso_callbacks:
        logger.info("payments.helloasso_notification_unhandled", reference=reference)
        return
    for callback in _helloasso_callbacks:
        callback(reference)
