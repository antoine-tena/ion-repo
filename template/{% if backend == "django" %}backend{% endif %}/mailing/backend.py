"""The `default` mailer: sends through the first relay that still has a quota and a taker.

`OPTIONS["relays"]` lists the other mailers of `MAILERS` in order, each with its daily limit
(`NO_LIMIT`, 0, for none). A mail goes to the first relay with a free slot today; a relay that
refuses it for quota (4xx) is closed for the day and the next one is tried. When every relay is
full or down the mail raises a temporary refusal (451): the caller retries it, nothing is lost.

A permanent refusal (5xx) of a recipient marks the address (`mailing.bounces`) and ends the send
without an error: there is nothing left to retry. Marked addresses are dropped from later mails.
"""

import smtplib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import structlog
from django.core.mail import EmailMessage, mailers
from django.core.mail.backends.base import BaseEmailBackend

from mailing import quota
from mailing.bounces import drop_bounced_recipients, is_temporary, record_refusals
from mailing.unsubscribe import add_site_unsubscribe

logger = structlog.get_logger(__name__)

ALL_RELAYS_FULL_CODE = 451
ALL_RELAYS_FULL_MESSAGE = b"4.3.0 Daily quota reached at every relay"


@dataclass(frozen=True)
class Relay:
    mailer: str
    daily_limit: int


class EmailBackend(BaseEmailBackend):
    def __init__(self, *, relays: Sequence[dict[str, Any]], alias: str | None = None) -> None:
        super().__init__(alias=alias)
        self.relays = [
            Relay(relay["mailer"], relay.get("daily_limit", quota.NO_LIMIT)) for relay in relays
        ]

    def send_messages(self, email_messages: Sequence[EmailMessage]) -> int:
        return sum(self._send_one(message) for message in email_messages)

    def _send_one(self, message: EmailMessage) -> int:
        if not drop_bounced_recipients(message):
            return 0
        add_site_unsubscribe(message)
        last_error: Exception | None = None
        for relay in self.relays:
            if not quota.take_slot(relay.mailer, relay.daily_limit):
                continue
            try:
                return mailers[relay.mailer].send_messages([message])
            except smtplib.SMTPRecipientsRefused as exc:
                quota.release_slot(relay.mailer)
                if record_refusals(exc):
                    raise
                return 0
            except (smtplib.SMTPException, OSError) as exc:
                quota.release_slot(relay.mailer)
                if isinstance(exc, smtplib.SMTPResponseException) and is_temporary(exc.smtp_code):
                    quota.mark_exhausted(relay.mailer, relay.daily_limit)
                logger.warning("mail.relay_failed", relay=relay.mailer, error=type(exc).__name__)
                last_error = exc
        logger.warning("mail.all_relays_unavailable")
        raise last_error or smtplib.SMTPResponseException(
            ALL_RELAYS_FULL_CODE, ALL_RELAYS_FULL_MESSAGE
        )
