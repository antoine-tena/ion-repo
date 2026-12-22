"""Cloudflare Turnstile anti-bot check.

Frictionless for humans, with no ad tracking. Active only when `TURNSTILE_SECRET_KEY` is set;
a Cloudflare outage never blocks a public form (rate limits stay in place).
"""

import json
from http.client import HTTPException
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import structlog
from django.conf import settings

from config.errors import AppError

logger = structlog.get_logger(__name__)

VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
TIMEOUT_SECONDS = 5
# Cloudflare's own failure, answered as a refusal: as much an outage as no answer at all.
CLOUDFLARE_FAILURE_CODE = "internal-error"


class CaptchaError(AppError):
    """The Turnstile token is missing or rejected by Cloudflare: an API refusal (HTTP 400)."""

    code = "CAPTCHA_FAILED"
    message = "Anti-bot verification failed: please try again."


def captcha_enabled() -> bool:
    """Return True when Turnstile verification is configured."""
    return bool(settings.TURNSTILE_SECRET_KEY)


def require_captcha(token: str, client_ip: str = "") -> None:
    """Verify a Turnstile token; fail open if Cloudflare cannot be reached."""
    if not captcha_enabled():
        return
    if not token:
        raise CaptchaError(code="CAPTCHA_REQUIRED", message="Anti-bot verification is required.")
    payload = {"secret": settings.TURNSTILE_SECRET_KEY, "response": token}
    if client_ip:
        payload["remoteip"] = client_ip
    body = urlencode(payload).encode()
    try:
        with urlopen(
            Request(VERIFY_URL, data=body, method="POST"),
            timeout=TIMEOUT_SECONDS,
        ) as response:
            verdict = json.loads(response.read().decode("utf-8"))
    # OSError: unreachable, timeout, reset; HTTPException: a truncated answer.
    except (OSError, HTTPException, ValueError):
        logger.warning("captcha.verification_unavailable")
        return
    if not isinstance(verdict, dict):
        raise CaptchaError()
    if verdict.get("success"):
        return
    if CLOUDFLARE_FAILURE_CODE in verdict.get("error-codes", []):
        logger.warning("captcha.verification_unavailable")
        return
    raise CaptchaError()
