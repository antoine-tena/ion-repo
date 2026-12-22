"""Thread-safe Stripe client with bounded timeouts and plain-dict normalisation."""

from typing import TYPE_CHECKING, Any, cast

import stripe
from django.conf import settings

if TYPE_CHECKING:
    from stripe._base_address import BaseAddresses

STRIPE_TIMEOUT_SECONDS = 10
CHECKOUT_STRIPE_TIMEOUT_SECONDS = 5
PAID_SESSION_STATUSES = ("paid", "no_payment_required")


def get_stripe_client(
    *, timeout: int = STRIPE_TIMEOUT_SECONDS, max_network_retries: int = 1
) -> stripe.StripeClient:
    """Return a thread-safe, instance-bound StripeClient."""
    api_base: str = getattr(settings, "STRIPE_API_BASE", "")
    base_addresses: BaseAddresses = {"api": api_base} if api_base else {}
    return stripe.StripeClient(
        api_key=settings.STRIPE_SECRET_KEY,
        base_addresses=base_addresses,
        http_client=stripe.new_default_http_client(timeout=timeout),
        max_network_retries=max_network_retries,
    )


def as_dict(value: object) -> object:
    """Convert a StripeObject (and nested objects) into plain Python dicts and lists."""
    if isinstance(value, stripe.StripeObject):
        value = value.to_dict()
    if isinstance(value, dict):
        return {key: as_dict(item) for key, item in value.items()}
    if isinstance(value, list):
        return [as_dict(item) for item in value]
    return value


def as_record(value: object) -> dict[str, Any]:
    """Convert a single StripeObject into a typed `dict`."""
    return cast("dict[str, Any]", as_dict(value))


def as_records(value: object) -> list[dict[str, Any]]:
    """Convert a list of StripeObjects (e.g. `.data`) into a list of plain `dict`s."""
    return cast("list[dict[str, Any]]", as_dict(value))
