"""Cloudflare Turnstile anti-bot check: off without a key, fails open on Cloudflare outage."""

import json
from http.client import IncompleteRead, RemoteDisconnected
from typing import Self
from urllib.error import URLError
from urllib.parse import parse_qs
from urllib.request import Request

import pytest
from django.test import RequestFactory
from pytest_django import Settings

from config import captcha
from config.api import handle_app_error
from config.captcha import VERIFY_URL, CaptchaError, captcha_enabled, require_captcha
from config.errors import AppError


class _FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_disabled_when_secret_key_is_empty(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.TURNSTILE_SECRET_KEY = ""
    called = False

    def fail_if_called(*args: object, **kwargs: object) -> None:
        nonlocal called
        called = True

    monkeypatch.setattr(captcha, "urlopen", fail_if_called)

    assert captcha_enabled() is False
    require_captcha("", "203.0.113.1")
    assert called is False


def test_missing_token_raises_required(settings: Settings) -> None:
    settings.TURNSTILE_SECRET_KEY = "secret-key"

    with pytest.raises(CaptchaError) as exc_info:
        require_captcha("", "203.0.113.1")

    assert exc_info.value.code == "CAPTCHA_REQUIRED"


def test_valid_token_passes(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    settings.TURNSTILE_SECRET_KEY = "secret-key"
    captured: dict[str, object] = {}

    def fake_urlopen(request: Request, *, timeout: int) -> _FakeResponse:
        captured["url"] = request.full_url
        captured["method"] = request.get_method()
        captured["body"] = request.data
        captured["timeout"] = timeout
        return _FakeResponse(json.dumps({"success": True}).encode("utf-8"))

    monkeypatch.setattr(captcha, "urlopen", fake_urlopen)

    require_captcha("valid-token", "203.0.113.1")

    assert captured["url"] == VERIFY_URL
    assert captured["method"] == "POST"
    assert isinstance(captured["body"], bytes)
    assert parse_qs(captured["body"].decode("utf-8")) == {
        "secret": ["secret-key"],
        "response": ["valid-token"],
        "remoteip": ["203.0.113.1"],
    }


def test_rejected_token_raises_failed(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    settings.TURNSTILE_SECRET_KEY = "secret-key"
    monkeypatch.setattr(
        captcha,
        "urlopen",
        lambda request, *, timeout: _FakeResponse(json.dumps({"success": False}).encode("utf-8")),
    )

    with pytest.raises(CaptchaError) as exc_info:
        require_captcha("bad-token", "203.0.113.1")

    assert exc_info.value.code == "CAPTCHA_FAILED"


@pytest.mark.parametrize(
    "outcome",
    [
        URLError("network down"),
        TimeoutError("timed out"),
        RemoteDisconnected("closed without a response"),
        ConnectionResetError("reset by peer"),
        IncompleteRead(b""),
        _FakeResponse(b"not-json"),
        _FakeResponse(b'{"success": false, "error-codes": ["internal-error"]}'),
    ],
)
def test_cloudflare_outage_fails_open(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, outcome: object
) -> None:
    settings.TURNSTILE_SECRET_KEY = "secret-key"

    def fake_urlopen(request: Request, *, timeout: int) -> _FakeResponse:
        if isinstance(outcome, BaseException):
            raise outcome
        assert isinstance(outcome, _FakeResponse)
        return outcome

    monkeypatch.setattr(captcha, "urlopen", fake_urlopen)

    require_captcha("any-token", "203.0.113.1")


def test_refusal_is_an_api_error_not_a_crash(settings: Settings, rf: RequestFactory) -> None:
    settings.TURNSTILE_SECRET_KEY = "secret-key"

    with pytest.raises(AppError) as exc_info:
        require_captcha("")
    response = handle_app_error(rf.post("/api/contact"), exc_info.value)

    assert response.status_code == 400
    assert json.loads(response.content)["code"] == "CAPTCHA_REQUIRED"
