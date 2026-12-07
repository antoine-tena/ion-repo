"""Permanent refusals of the mail server ([PERSONAL-DATA]).

A dead address (closed mailbox, unknown domain) must not be tried again and again. A 5xx refusal
of a recipient marks the address: later mails skip it and the failure is not retried. A 4xx is
temporary (full mailbox, rate limit): the address is not marked and the send is retried.
"""

import smtplib

import structlog
from django.core.mail import EmailMessage

from mailing.models import BouncedAddress

logger = structlog.get_logger(__name__)

SMTP_PERMANENT_MIN_CODE = 500
SMTP_TEMPORARY_MIN_CODE = 400


def normalise(email: str) -> str:
    return email.strip().lower()


def is_permanent(code: int) -> bool:
    return code >= SMTP_PERMANENT_MIN_CODE


def is_temporary(code: int) -> bool:
    return SMTP_TEMPORARY_MIN_CODE <= code < SMTP_PERMANENT_MIN_CODE


def is_bounced(email: str) -> bool:
    return BouncedAddress.objects.filter(email=normalise(email)).exists()


def mark_bounced(email: str, smtp_code: int) -> None:
    # The address never goes to the logs: only the row's identifier does.
    row, created = BouncedAddress.objects.update_or_create(
        email=normalise(email), defaults={"smtp_code": smtp_code}
    )
    logger.warning("mail.address_bounced", bounced_address_id=row.pk, created=created)


def forget_bounce(email: str) -> int:
    """Erase the address (right to erasure, or the owner fixed the mailbox)."""
    deleted, _ = BouncedAddress.objects.filter(email=normalise(email)).delete()
    return deleted


def drop_bounced_recipients(message: EmailMessage) -> bool:
    """Remove marked addresses from the message; `False` when no recipient is left."""
    wanted = {normalise(a) for a in [*message.to, *message.cc, *message.bcc]}
    bounced = set(BouncedAddress.objects.filter(email__in=wanted).values_list("email", flat=True))
    if bounced:
        message.to = [a for a in message.to if normalise(a) not in bounced]
        message.cc = [a for a in message.cc if normalise(a) not in bounced]
        message.bcc = [a for a in message.bcc if normalise(a) not in bounced]
        logger.info("mail.recipients_skipped", skipped=len(bounced))
    return bool(message.recipients())


def record_refusals(exc: smtplib.SMTPRecipientsRefused) -> bool:
    """Mark the permanently refused addresses; `True` if one refusal was only temporary."""
    temporary = False
    for address, (code, _reason) in exc.recipients.items():
        if is_permanent(code):
            mark_bounced(address, code)
        else:
            temporary = True
    return temporary
