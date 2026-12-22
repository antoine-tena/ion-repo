"""HelloAsso API v5 client (urllib only): OAuth token, checkout intents, refunds."""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, TypedDict, cast

import structlog
from django.conf import settings
from django.core.cache import cache

logger = structlog.get_logger(__name__)

HELLOASSO_TIMEOUT_SECONDS = 8
HELLOASSO_REQUEST_BUDGET_SECONDS = 20
DEFAULT_TOKEN_LIFETIME_SECONDS = 1800
TOKEN_SAFETY_MARGIN_SECONDS = 60
ERROR_BODY_LIMIT = 500
TOKEN_CACHE_KEY = "payments:helloasso:access_token"

_deadline: ContextVar[float | None] = ContextVar("helloasso_deadline", default=None)


class HelloAssoError(Exception):
    """Refusal or failure of the HelloAsso API; `status` is 0 on network/timeout errors."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(f"HelloAsso {status}: {detail}")
        self.status = status
        self.detail = detail


class CheckoutPayer(TypedDict, total=False):
    firstName: str
    lastName: str
    email: str


class CheckoutIntentRequest(TypedDict, total=False):
    totalAmount: int
    initialAmount: int
    itemName: str
    backUrl: str
    errorUrl: str
    returnUrl: str
    containsDonation: bool
    payer: CheckoutPayer
    metadata: dict[str, str]


@contextmanager
def helloasso_time_budget(seconds: float = HELLOASSO_REQUEST_BUDGET_SECONDS) -> Iterator[None]:
    """Cap the total time all HelloAsso calls inside this block may take together."""
    token = _deadline.set(time.monotonic() + seconds)
    try:
        yield
    finally:
        _deadline.reset(token)


def _call_timeout() -> float:
    deadline = _deadline.get()
    if deadline is None:
        return float(HELLOASSO_TIMEOUT_SECONDS)
    seconds_left = deadline - time.monotonic()
    if seconds_left <= 0:
        raise HelloAssoError(0, "time budget spent")
    return min(float(HELLOASSO_TIMEOUT_SECONDS), seconds_left)


def _send(request: urllib.request.Request) -> dict[str, Any]:
    user_agent: str = getattr(settings, "HELLOASSO_USER_AGENT", "ion-api/1.0")
    request.add_header("User-Agent", user_agent)
    request.add_header("Accept", "application/json")
    timeout_seconds = _call_timeout()
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            body: bytes = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:ERROR_BODY_LIMIT].decode(errors="replace")
        raise HelloAssoError(exc.code, detail) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise HelloAssoError(0, str(exc)) from exc
    return cast("dict[str, Any]", json.loads(body)) if body else {}


def access_token() -> str:
    """Return a cached OAuth2 `client_credentials` access token."""
    cached = cache.get(TOKEN_CACHE_KEY)
    if isinstance(cached, str):
        return cached
    form = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": settings.HELLOASSO_CLIENT_ID,
            "client_secret": settings.HELLOASSO_CLIENT_SECRET,
        }
    ).encode()
    request = urllib.request.Request(settings.HELLOASSO_OAUTH_URL, data=form, method="POST")
    request.add_header("Content-Type", "application/x-www-form-urlencoded")
    granted = _send(request)
    token = str(granted["access_token"])
    raw_lifetime = int(granted.get("expires_in", DEFAULT_TOKEN_LIFETIME_SECONDS))
    lifetime = raw_lifetime - TOKEN_SAFETY_MARGIN_SECONDS
    cache.set(TOKEN_CACHE_KEY, token, timeout=max(lifetime, 1))
    return token


def _call(method: str, path: str, payload: object = None) -> dict[str, Any]:
    body_bytes = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        f"{settings.HELLOASSO_API_URL}{path}", data=body_bytes, method=method
    )
    request.add_header("Authorization", f"Bearer {access_token()}")
    if body_bytes is not None:
        request.add_header("Content-Type", "application/json")
    return _send(request)


def _organization_path() -> str:
    return f"/organizations/{urllib.parse.quote(settings.HELLOASSO_ORGANIZATION_SLUG)}"


def create_checkout_intent(intent: CheckoutIntentRequest) -> dict[str, Any]:
    """Open a HelloAsso checkout intent; response includes `id` and `redirectUrl`."""
    return _call("POST", f"{_organization_path()}/checkout-intents", intent)


def get_checkout_intent(intent_id: int) -> dict[str, Any]:
    """Fetch a checkout intent; `order` is present once the payment is authorised."""
    return _call("GET", f"{_organization_path()}/checkout-intents/{intent_id}")


def get_payment(payment_id: int) -> dict[str, Any]:
    """Fetch a payment including its `refundOperations`."""
    return _call("GET", f"/payments/{payment_id}")


def refund_payment(payment_id: int, *, comment: str) -> dict[str, Any]:
    """Refund a HelloAsso payment in full (requires `RefundManagement` scope on the API key)."""
    query = urllib.parse.urlencode({"comment": comment, "sendRefundMail": "true"})
    return _call("POST", f"/payments/{payment_id}/refund?{query}")
