"""[PERSONAL-DATA] Error reporting: off without a DSN, and nothing personal sent when on."""

from typing import Any, cast

import pytest
import sentry_sdk

from config import observability
from config.observability import init_error_tracking, scrub_event

DSN = "https://public@errors.example.com/1"


def start(dsn: str) -> bool:
    return init_error_tracking(dsn=dsn, environment="test", release="dev", traces_sample_rate=0.0)


def test_an_empty_dsn_does_not_initialise_the_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(sentry_sdk, "init", lambda **options: calls.append(options))

    assert start("") is False
    assert calls == []


def test_the_settings_leave_the_sdk_off_without_a_dsn() -> None:
    from django.conf import settings

    assert settings.SENTRY_DSN == ""
    assert not sentry_sdk.get_client().is_active()


def test_a_dsn_starts_the_sdk_without_personal_data(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(sentry_sdk, "init", lambda **options: calls.append(options))

    assert start(DSN) is True

    assert len(calls) == 1
    options = calls[0]
    assert options["dsn"] == DSN
    assert options["send_default_pii"] is False
    assert options["max_request_body_size"] == "never"
    assert options["before_send"] is observability.scrub_event
    assert options["before_send_transaction"] is observability.scrub_event


def test_before_send_drops_cookies_credentials_user_and_body() -> None:
    event = {
        "message": "boom",
        "user": {"id": "7", "email": "jane@example.com", "ip_address": "203.0.113.9"},
        "request": {
            "url": "https://example.com/api/orders",
            "method": "POST",
            "cookies": {"sessionid": "secret-session"},
            "data": {"password": "hunter2"},
            "query_string": "token=abc&email=jane@example.com",
            "headers": {
                "Authorization": "Bearer secret-token",
                "Cookie": "sessionid=secret-session",
                "X-CSRFToken": "secret-csrf",
                "Accept": "application/json",
            },
        },
    }

    scrubbed = cast("dict[str, Any]", scrub_event(cast("Any", event), cast("Any", {})))

    assert scrubbed["message"] == "boom"
    assert "user" not in scrubbed
    assert scrubbed["request"] == {
        "url": "https://example.com/api/orders",
        "method": "POST",
        "headers": {"Accept": "application/json"},
    }


def test_before_send_keeps_an_event_without_request() -> None:
    event = {"message": "boom", "level": "error"}

    assert scrub_event(cast("Any", event), cast("Any", {})) == {"message": "boom", "level": "error"}
