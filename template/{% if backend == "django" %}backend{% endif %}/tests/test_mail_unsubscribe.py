from collections.abc import Iterator

import pytest
from django.core.mail import EmailMessage, mailers
from django.test import override_settings

from tests.mail_fakes import FakeRelay, relays

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _relays() -> Iterator[None]:
    FakeRelay.reset()
    with override_settings(
        MAILERS=relays(),
        MAIL_UNSUBSCRIBE_MAILTO="stop@example.com",
        MAIL_UNSUBSCRIBE_URL="",
    ):
        yield


def _send(headers: dict[str, str] | None = None) -> dict[str, str]:
    message = EmailMessage(
        subject="Hello",
        body="Body",
        from_email="site@example.com",
        to=["alice@example.com"],
        headers=headers,
    )
    mailers.default.send_messages([message])
    return FakeRelay.sent[0][1].extra_headers


def test_every_mail_carries_the_site_list_unsubscribe() -> None:
    headers = _send()

    assert headers["List-Unsubscribe"] == "<mailto:stop@example.com?subject=Unsubscribe>"
    assert "List-Unsubscribe-Post" not in headers


@override_settings(MAIL_UNSUBSCRIBE_URL="https://example.com/unsubscribe/abc")
def test_a_one_click_url_comes_first_with_its_post_header() -> None:
    headers = _send()

    assert headers["List-Unsubscribe"] == (
        "<https://example.com/unsubscribe/abc>, <mailto:stop@example.com?subject=Unsubscribe>"
    )
    assert headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"


def test_a_header_the_caller_set_is_kept() -> None:
    headers = _send({"List-Unsubscribe": "<mailto:own@example.com>"})

    assert headers["List-Unsubscribe"] == "<mailto:own@example.com>"


def test_the_header_is_set_before_the_relay_sees_the_mail() -> None:
    _send()

    assert FakeRelay.calls == ["primary"]
    assert "List-Unsubscribe" in FakeRelay.sent[0][1].extra_headers
