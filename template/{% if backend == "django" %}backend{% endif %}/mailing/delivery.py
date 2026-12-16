"""Send with retries: temporary failures are tried again, permanent ones never.

The default mailer ends a permanent recipient refusal quietly (the address is marked), so only
what can still succeed reaches the retry loop: a 4xx answer, a dropped connection.
"""

import smtplib
import time
from collections.abc import Callable

from django.core.mail import EmailMessage, mailers

from mailing.bounces import is_temporary

DEFAULT_ATTEMPTS = 3
BACKOFF_SECONDS = 30


def is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return any(is_temporary(code) for code, _ in exc.recipients.values())
    if isinstance(exc, smtplib.SMTPResponseException):
        return is_temporary(exc.smtp_code)
    return isinstance(exc, smtplib.SMTPServerDisconnected | smtplib.SMTPConnectError | OSError)


def send_with_retries(
    message: EmailMessage,
    *,
    attempts: int = DEFAULT_ATTEMPTS,
    backoff_seconds: float = BACKOFF_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Number of mails sent (0 when every recipient is marked); raises once retries run out."""
    for attempt in range(1, attempts + 1):
        try:
            return mailers.default.send_messages([message])
        except (smtplib.SMTPException, OSError) as exc:
            if attempt == attempts or not is_retryable(exc):
                raise
            sleep(backoff_seconds * attempt)
    return 0  # unreachable: the last attempt returns or raises
