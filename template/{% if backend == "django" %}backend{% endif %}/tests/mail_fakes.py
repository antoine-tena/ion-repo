"""Scripted relays for the mail tests: each call pops the next outcome of its relay's script."""

from collections.abc import Sequence
from typing import ClassVar

from django.core.mail import EmailMessage
from django.core.mail.backends.base import BaseEmailBackend

type Outcome = Exception | None


class FakeRelay(BaseEmailBackend):
    script: ClassVar[dict[str, list[Outcome]]] = {}
    sent: ClassVar[list[tuple[str, EmailMessage]]] = []
    calls: ClassVar[list[str]] = []

    def send_messages(self, email_messages: Sequence[EmailMessage]) -> int:
        alias: str = getattr(self, "alias", None) or ""
        self.calls.append(alias)
        queue = self.script.get(alias, [])
        outcome = queue.pop(0) if queue else None
        if outcome is not None:
            raise outcome
        self.sent.extend((alias, message) for message in email_messages)
        return len(email_messages)

    @classmethod
    def reset(cls) -> None:
        cls.script = {}
        cls.sent = []
        cls.calls = []


def relays(primary_limit: int = 300, fallback_limit: int = 100) -> dict[str, dict[str, object]]:
    fake: dict[str, object] = {"BACKEND": "tests.mail_fakes.FakeRelay"}
    return {
        "default": {
            "BACKEND": "mailing.backend.EmailBackend",
            "OPTIONS": {
                "relays": [
                    {"mailer": "primary", "daily_limit": primary_limit},
                    {"mailer": "fallback", "daily_limit": fallback_limit},
                ]
            },
        },
        "primary": fake,
        "fallback": fake,
    }
