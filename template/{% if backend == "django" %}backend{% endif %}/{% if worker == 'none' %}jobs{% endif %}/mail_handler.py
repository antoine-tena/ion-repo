"""`mail.send`: a mail that must survive a restart, sent through `mailers.default` ([MAIL]).

Payload: `{"subject": …, "body": …, "to": [...], "html": … (optional)}`. The outbox retries a
temporary failure itself (`send_with_retries` would block the scheduler's thread while it sleeps);
a permanent refusal marks the address and ends quietly, as everywhere else in `mailing`.
"""

from typing import Any

from django.core.mail import EmailMultiAlternatives, mailers

from jobs.handlers import handler


@handler("mail.send")
def send_mail(payload: dict[str, Any]) -> None:
    message = EmailMultiAlternatives(
        subject=payload["subject"], body=payload["body"], to=list(payload["to"])
    )
    if payload.get("html"):
        message.attach_alternative(payload["html"], "text/html")
    mailers.default.send_messages([message])
