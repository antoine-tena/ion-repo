"""Cloudflare Turnstile anti-bot check.

Frictionless for humans, with no ad tracking. Active only when `TURNSTILE_SECRET_KEY` is set;
a Cloudflare outage never blocks a public form (rate limits stay in place).
"""

import json
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import structlog
from django.conf import settings

logger = structlog.get_logger(__name__)

VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
TIMEOUT_SECONDS = 5


class CaptchaError(Exception):
    """Raised when the Turnstile token is missing or rejected by Cloudflare."""

    def __init__(self, message: str, *, code: str) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def captcha_enabled() -> bool:
    """Return True when Turnstile verification is configured."""
    return bool(settings.TURNSTILE_SECRET_KEY)


def require_captcha(token: str, client_ip: str = "") -> None:
    """Verify a Turnstile token; fail open if Cloudflare cannot be reached."""
    if not captcha_enabled():
        return
    if not token:
        raise CaptchaError("Anti-bot verification is required.", code="CAPTCHA_REQUIRED")
    payload = {"secret": settings.TURNSTILE_SECRET_KEY, "response": token}
    if client_ip:
        payload["remoteip"] = client_ip
    body = urlencode(payload).encode()
    try:
        with urlopen(
            Request(VERIFY_URL, data=body, method="POST"),
            timeout=TIMEOUT_SECONDS,
        ) as response:
            verify_response = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, ValueError):
        logger.warning("captcha.verification_unavailable")
        return
    if not isinstance(verify_response, dict) or not verify_response.get("success"):
        raise CaptchaError(
            "Anti-bot verification failed: please try again.",
            code="CAPTCHA_FAILED",
        )
