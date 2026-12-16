import datetime
import smtplib
from collections.abc import Iterator

import pytest
from django.core.mail import EmailMessage, mailers
from django.test import override_settings
from django.utils import timezone

from mailing.models import RelayDailyCount
from mailing.quota import sent_today
from tests.mail_fakes import FakeRelay, relays

pytestmark = pytest.mark.django_db

PRIMARY_LIMIT = 300
FALLBACK_LIMIT = 100


@pytest.fixture(autouse=True)
def _relays() -> Iterator[None]:
    FakeRelay.reset()
    with override_settings(MAILERS=relays(PRIMARY_LIMIT, FALLBACK_LIMIT)):
        yield


def _mail(to: str = "alice@example.com") -> EmailMessage:
    return EmailMessage(subject="Hello", body="Body", from_email="site@example.com", to=[to])


def _seed(relay: str, count: int) -> None:
    RelayDailyCount.objects.create(relay=relay, day=timezone.localdate(), count=count)


def test_the_main_relay_is_used_while_it_has_quota() -> None:
    assert mailers.default.send_messages([_mail()]) == 1

    assert [alias for alias, _ in FakeRelay.sent] == ["primary"]
    assert sent_today("primary") == 1
    assert sent_today("fallback") == 0


def test_the_second_relay_takes_over_when_the_main_quota_of_300_is_reached() -> None:
    _seed("primary", PRIMARY_LIMIT)

    assert mailers.default.send_messages([_mail()]) == 1

    assert [alias for alias, _ in FakeRelay.sent] == ["fallback"]
    assert FakeRelay.calls == ["fallback"]
    assert sent_today("primary") == PRIMARY_LIMIT
    assert sent_today("fallback") == 1


def test_the_299th_mail_still_goes_through_the_main_relay() -> None:
    _seed("primary", PRIMARY_LIMIT - 1)

    mailers.default.send_messages([_mail()])

    assert [alias for alias, _ in FakeRelay.sent] == ["primary"]
    assert sent_today("primary") == PRIMARY_LIMIT


def test_a_quota_refusal_of_the_main_relay_closes_it_for_the_day() -> None:
    FakeRelay.script["primary"] = [smtplib.SMTPResponseException(451, b"4.7.0 daily limit")]

    mailers.default.send_messages([_mail()])
    mailers.default.send_messages([_mail("bob@example.com")])

    assert [alias for alias, _ in FakeRelay.sent] == ["fallback", "fallback"]
    # One call to the main relay (the refusal), none after it.
    assert FakeRelay.calls == ["primary", "fallback", "fallback"]
    assert sent_today("primary") == PRIMARY_LIMIT


def test_a_relay_that_is_down_hands_over_without_closing_for_the_day() -> None:
    FakeRelay.script["primary"] = [smtplib.SMTPServerDisconnected("down")]

    mailers.default.send_messages([_mail()])

    assert [alias for alias, _ in FakeRelay.sent] == ["fallback"]
    assert sent_today("primary") == 0


def test_when_both_relays_are_full_the_mail_raises_a_temporary_refusal() -> None:
    _seed("primary", PRIMARY_LIMIT)
    _seed("fallback", FALLBACK_LIMIT)

    with pytest.raises(smtplib.SMTPResponseException) as refused:
        mailers.default.send_messages([_mail()])

    assert refused.value.smtp_code == 451
    assert FakeRelay.sent == []


def test_the_counter_follows_the_paris_day_not_utc(monkeypatch: pytest.MonkeyPatch) -> None:
    late_utc = datetime.datetime(2026, 12, 7, 23, 30, tzinfo=datetime.UTC)  # 00:30 in Paris
    monkeypatch.setattr(timezone, "now", lambda: late_utc)

    with override_settings(TIME_ZONE="Europe/Paris"):
        mailers.default.send_messages([_mail()])
        assert RelayDailyCount.objects.get().day == datetime.date(2026, 12, 8)

        monkeypatch.setattr(timezone, "now", lambda: late_utc + datetime.timedelta(hours=24))
        mailers.default.send_messages([_mail()])

    days = sorted(RelayDailyCount.objects.values_list("day", "count"))
    assert days == [(datetime.date(2026, 12, 8), 1), (datetime.date(2026, 12, 9), 1)]


def test_no_limit_never_refuses_but_still_counts() -> None:
    with override_settings(MAILERS=relays(primary_limit=0)):
        for _ in range(3):
            mailers.default.send_messages([_mail()])

    assert [alias for alias, _ in FakeRelay.sent] == ["primary"] * 3
    assert sent_today("primary") == 3
