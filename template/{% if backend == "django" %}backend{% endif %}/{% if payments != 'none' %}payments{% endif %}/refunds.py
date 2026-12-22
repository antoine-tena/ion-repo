"""Idempotent Stripe and HelloAsso refund helpers called from the Outbox."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import stripe
import structlog

from payments.models import PaymentProvider
from payments.stripe_client import as_dict, as_record, as_records, get_stripe_client

if TYPE_CHECKING:
    from stripe.params import RefundCreateParams

logger = structlog.get_logger(__name__)

REFUND_LIST_LIMIT = 100
DEAD_REFUND_STATES = ("failed", "canceled")


@dataclass(frozen=True)
class RefundOutcome:
    """What a refund did: `is_manual` means no money moved yet, someone must pay it back by hand."""

    is_manual: bool
    # Total refunded on the payment so far; None when the provider did not say.
    cumulative_cents: int | None = None


def cumulative_refunded_cents(client: stripe.StripeClient, refund: object) -> int | None:
    """Read back the cumulative refunded cents on the Stripe charge after issuing a refund."""
    refund_data = as_dict(refund)
    charge_id = refund_data.get("charge") if isinstance(refund_data, dict) else None
    if not isinstance(charge_id, str):
        return None
    try:
        charge = client.v1.charges.retrieve(charge_id)
    except stripe.StripeError:
        logger.warning("payments.refund_cumulative_unavailable", charge_id=charge_id)
        return None
    amount = as_record(charge).get("amount_refunded")
    return amount if isinstance(amount, int) else None


def resolve_payment_intent_id(
    client: stripe.StripeClient,
    *,
    payment_intent_id: str | None = None,
    checkout_session_id: str | None = None,
) -> str | None:
    """Return `payment_intent_id` directly or read it back from the Stripe Checkout session."""
    if payment_intent_id:
        return payment_intent_id
    if not checkout_session_id:
        return None
    session = client.v1.checkout.sessions.retrieve(checkout_session_id)
    resolved = as_record(session).get("payment_intent")
    return resolved if isinstance(resolved, str) and resolved else None


def existing_refund(
    client: stripe.StripeClient, payment_intent_id: str, idempotency_key: str
) -> dict[str, Any] | None:
    """Return an already-created Stripe refund matching `idempotency_key` in metadata, or None.

    A failed lookup raises, so the Outbox retries: Stripe forgets an idempotency key after about a
    day, and refunding without knowing could refund twice.
    """
    refunds = client.v1.refunds.list(
        params={"payment_intent": payment_intent_id, "limit": REFUND_LIST_LIMIT}
    )
    for refund in as_records(getattr(refunds, "data", None)) or []:
        metadata = refund.get("metadata") or {}
        if metadata.get("idempotency_key") == idempotency_key and (
            refund.get("status") not in DEAD_REFUND_STATES
        ):
            logger.info("payments.refund_reused_existing", idempotency_key=idempotency_key)
            return refund
    return None


def issue_stripe_refund(
    *,
    amount_cents: int,
    idempotency_key: str,
    payment_intent_id: str | None = None,
    checkout_session_id: str | None = None,
) -> int | None:
    """Create or reuse a Stripe refund; return cumulative refunded cents or None."""
    client = get_stripe_client()
    resolved_intent = resolve_payment_intent_id(
        client, payment_intent_id=payment_intent_id, checkout_session_id=checkout_session_id
    )
    if resolved_intent is None:
        raise ValueError("Refund without a Stripe payment to refund.")
    params: RefundCreateParams = {
        "amount": amount_cents,
        "metadata": {"idempotency_key": idempotency_key},
        "payment_intent": resolved_intent,
    }
    refund = existing_refund(client, resolved_intent, idempotency_key) or client.v1.refunds.create(
        params=params, options={"idempotency_key": idempotency_key}
    )
    return cumulative_refunded_cents(client, refund)


def issue_refund(
    *,
    provider: str,
    amount_cents: int,
    idempotency_key: str,
    payment_intent_id: str | None = None,
    checkout_session_id: str | None = None,
) -> RefundOutcome:
    """Refund through Stripe; for HelloAsso nothing is sent, the outcome says it is manual."""
    if provider == PaymentProvider.HELLOASSO:
        logger.warning("payments.refund_to_pay_by_hand", idempotency_key=idempotency_key)
        return RefundOutcome(is_manual=True)
    cumulative = issue_stripe_refund(
        amount_cents=amount_cents,
        idempotency_key=idempotency_key,
        payment_intent_id=payment_intent_id,
        checkout_session_id=checkout_session_id,
    )
    return RefundOutcome(is_manual=False, cumulative_cents=cumulative)
