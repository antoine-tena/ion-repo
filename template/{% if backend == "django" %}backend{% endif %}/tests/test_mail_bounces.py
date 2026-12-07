import smtplib
from collections.abc import Iterator

import pytest
from django.core.mail import EmailMessage, mailers
from django.test import override_settings

from mailing.bounces import forget_bounce, is_bounced
from mailing.delivery import send_with_retries
from mailing.models import BouncedAddress
from mailing.quota import sent_today
from tests.mail_fakes import FakeRelay, relays

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _relays() -> Iterator[None]:
    FakeRelay.reset()
    with override_settings(MAILERS=relays()):
        yield


def _mail(*to: str) -> EmailMessage:
    return EmailMessage(
        subject="Hello",
        body="Body",
        from_email="site@example.com",
        to=list(to or ["Dead@Example.com"]),
    )


def _refused(code: int, address: str = "Dead@Example.com") -> smtplib.SMTPRecipientsRefused:
    return smtplib.SMTPRecipientsRefused({address: (code, b"refused")})


def test_a_550_marks_the_address_and_is_not_retried() -> None:
    FakeRelay.script["primary"] = [_refused(550)]
    sleeps: list[float] = []

    sent = send_with_retries(_mail(), sleep=sleeps.append)

    assert sent == 0
    assert FakeRelay.calls == ["primary"]  # one try: no retry, no fallback relay
    assert sleeps == []
    bounced = BouncedAddress.objects.get()
    assert (bounced.email, bounced.smtp_code) == ("dead@example.com", 550)
    assert sent_today("primary") == 0  # the slot went back: nothing was sent


def test_a_marked_address_receives_nothing_more() -> None:
    BouncedAddress.objects.create(email="dead@example.com", smtp_code=550)

    assert mailers.default.send_messages([_mail("DEAD@example.com")]) == 0

    assert FakeRelay.calls == []


def test_the_other_recipients_of_a_mail_still_get_it() -> None:
    BouncedAddress.objects.create(email="dead@example.com", smtp_code=550)
    message = _mail("dead@example.com", "alive@example.com")

    assert mailers.default.send_messages([message]) == 1

    assert FakeRelay.sent[0][1].to == ["alive@example.com"]


def test_a_4xx_refusal_is_retried_and_marks_nothing() -> None:
    FakeRelay.script["primary"] = [_refused(450), None]
    sleeps: list[float] = []

    sent = send_with_retries(_mail("alive@example.com"), sleep=sleeps.append)

    assert sent == 1
    assert FakeRelay.calls == ["primary", "primary"]
    assert sleeps == [30]
    assert BouncedAddress.objects.count() == 0
    assert sent_today("primary") == 1  # the failed try's slot went back


def test_a_4xx_that_never_clears_stops_after_three_attempts() -> None:
    FakeRelay.script["primary"] = [_refused(450)] * 3

    with pytest.raises(smtplib.SMTPRecipientsRefused):
        send_with_retries(_mail("alive@example.com"), sleep=lambda _seconds: None)

    assert FakeRelay.calls == ["primary"] * 3
    assert BouncedAddress.objects.count() == 0


def test_a_mixed_refusal_marks_the_dead_address_and_retries_the_busy_one() -> None:
    mixed = smtplib.SMTPRecipientsRefused(
        {"dead@example.com": (550, b"no"), "busy@example.com": (452, b"full")}
    )
    FakeRelay.script["primary"] = [mixed]

    with pytest.raises(smtplib.SMTPRecipientsRefused):
        mailers.default.send_messages([_mail("dead@example.com", "busy@example.com")])

    assert list(BouncedAddress.objects.values_list("email", flat=True)) == ["dead@example.com"]


def test_forgetting_an_address_erases_its_row() -> None:
    BouncedAddress.objects.create(email="dead@example.com", smtp_code=550)

    assert forget_bounce("Dead@Example.com") == 1
    assert is_bounced("dead@example.com") is False
