"""Tests for scripts/daily_digest.py (ion-repo#T-349)."""

from __future__ import annotations

import io
import json
import smtplib
import sys
import tomllib
import urllib.error
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = str(ROOT / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import daily_digest  # type: ignore[import-not-found]  # noqa: E402


def test_build_digest_empty_day() -> None:
    since = datetime(2026, 12, 20, 7, 0, tzinfo=UTC)
    old_issue = {
        "number": 10,
        "title": "Old issue",
        "html_url": "https://github.com/antoine-tena/ion-repo/issues/10",
        "user": {"login": "alice"},
        "created_at": "2026-12-10T10:00:00Z",
        "updated_at": "2026-12-11T10:00:00Z",
    }
    data = daily_digest.build_digest([old_issue], [], since=since)
    assert data.is_empty
    assert data.total_items == 0


def test_build_digest_categorizes_all_sections() -> None:
    since = datetime(2026, 12, 20, 7, 0, tzinfo=UTC)
    issues_and_prs: list[dict[str, Any]] = [
        {
            "number": 101,
            "title": "Bug in charter",
            "html_url": "https://github.com/antoine-tena/ion-repo/issues/101",
            "user": {"login": "alice"},
            "created_at": "2026-12-21T01:00:00Z",
            "updated_at": "2026-12-21T01:00:00Z",
        },
        {
            "number": 102,
            "title": "Fix typo in README",
            "html_url": "https://github.com/antoine-tena/ion-repo/pull/102",
            "user": {"login": "bob"},
            "created_at": "2026-12-21T02:00:00Z",
            "updated_at": "2026-12-21T02:00:00Z",
            "pull_request": {"url": "https://api.github.com/..."},
            "requested_reviewers": [{"login": "antoine-tena"}],
            "draft": False,
        },
        {
            "number": 103,
            "title": "Draft PR",
            "html_url": "https://github.com/antoine-tena/ion-repo/pull/103",
            "user": {"login": "carol"},
            "created_at": "2026-12-15T00:00:00Z",
            "updated_at": "2026-12-21T03:00:00Z",
            "pull_request": {"url": "https://api.github.com/..."},
            "requested_reviewers": [{"login": "antoine-tena"}],
            "draft": True,
        },
        {
            "number": 104,
            "title": "Standard gap: celery",
            "html_url": "https://github.com/antoine-tena/ion-repo/issues/104",
            "user": {"login": "dave"},
            "created_at": "2026-12-21T04:00:00Z",
            "updated_at": "2026-12-21T04:00:00Z",
            "reactions": {"+1": 3},
        },
    ]
    discussions = [
        {
            "number": 55,
            "title": "How to adopt an existing monorepo?",
            "url": "https://github.com/antoine-tena/ion-repo/discussions/55",
            "createdAt": "2026-12-21T05:00:00Z",
            "author": {"login": "eve"},
        }
    ]

    data = daily_digest.build_digest(issues_and_prs, discussions, since=since)
    assert not data.is_empty
    assert [i.number for i in data.opened] == [101, 102, 55]
    assert [i.kind for i in data.opened] == ["Issue", "PR", "Discussion"]
    assert [i.number for i in data.waiting] == [102]
    assert [i.number for i in data.gap_reports] == [104]
    assert data.gap_reports[0].thumbs_up == 3


def test_format_digest_one_line_per_item_and_omits_empty_sections() -> None:
    data = daily_digest.DigestData(
        opened=[
            daily_digest.DigestItem(
                kind="Issue",
                number=1,
                title="First issue",
                url="https://github.com/antoine-tena/ion-repo/issues/1",
                author="alice",
            )
        ],
        gap_reports=[
            daily_digest.DigestItem(
                kind="Gap",
                number=2,
                title="Grid misfire: ruff-ann",
                url="https://github.com/antoine-tena/ion-repo/issues/2",
                author="bob",
                thumbs_up=2,
            )
        ],
    )
    subject, body = daily_digest.format_digest(
        data, repo="antoine-tena/ion-repo", date_str="2026-12-21"
    )
    assert subject == "[antoine-tena/ion-repo] Daily digest — 2026-12-21"
    assert (
        "Opened\n- Issue #1: First issue (by @alice) — "
        "https://github.com/antoine-tena/ion-repo/issues/1"
    ) in body
    assert "Waiting for" not in body
    assert (
        "Gap reports\n- Gap #2: Grid misfire: ruff-ann (👍 2) (by @bob) — "
        "https://github.com/antoine-tena/ion-repo/issues/2"
    ) in body


def test_mail_config_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("MAIL_HOST", "MAIL_PORT", "MAIL_USER", "MAIL_PASSWORD", "MAIL_FROM", "MAIL_TO"):
        monkeypatch.delenv(var, raising=False)
    assert daily_digest.MailConfig.from_env() is None

    monkeypatch.setenv("MAIL_HOST", "smtp.example.org")
    monkeypatch.setenv("MAIL_USER", "bot@example.org")
    monkeypatch.setenv("MAIL_PASSWORD", "secret")
    monkeypatch.setenv("MAIL_TO", "antoine@example.org")
    cfg = daily_digest.MailConfig.from_env()
    assert cfg is not None
    assert cfg.port == 587
    assert cfg.sender == "bot@example.org"


def test_summarize_with_github_models_success_and_fallback() -> None:
    assert daily_digest.summarize_with_github_models("body", token="") is None

    payload = {"choices": [{"message": {"content": "Two items need review."}}]}
    fake_resp = io.BytesIO(json.dumps(payload).encode("utf-8"))

    with patch("urllib.request.urlopen", return_value=fake_resp):
        assert daily_digest.summarize_with_github_models("body", token="tok") == (
            "Two items need review."
        )

    with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
        assert daily_digest.summarize_with_github_models("body", token="tok") is None


def _configure_mail(monkeypatch: pytest.MonkeyPatch) -> None:
    for var, value in (
        ("MAIL_HOST", "smtp.example.org"),
        ("MAIL_USER", "bot@example.org"),
        ("MAIL_PASSWORD", "pw"),
        ("MAIL_TO", "antoine@example.org"),
    ):
        monkeypatch.setenv(var, value)


def test_main_empty_day_and_dry_run(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure_mail(monkeypatch)
    with (
        patch.object(daily_digest, "fetch_open_issues_and_prs", return_value=[]),
        patch.object(daily_digest, "fetch_recent_discussions", return_value=[]),
        patch.object(daily_digest, "send_mail") as mock_send,
    ):
        rc = daily_digest.main([])
    assert rc == 0
    assert "Empty day: nothing to send." in capsys.readouterr().out
    mock_send.assert_not_called()

    now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    issue = {
        "number": 7,
        "title": "New feature",
        "html_url": "https://github.com/antoine-tena/ion-repo/issues/7",
        "user": {"login": "alice"},
        "created_at": now_iso,
        "updated_at": now_iso,
    }
    with (
        patch.object(daily_digest, "fetch_open_issues_and_prs", return_value=[issue]),
        patch.object(daily_digest, "fetch_recent_discussions", return_value=[]),
        patch.object(daily_digest, "send_mail") as mock_send,
    ):
        rc = daily_digest.main(["--dry-run"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Subject: [antoine-tena/ion-repo] Daily digest" in out
    assert "Issue #7: New feature" in out
    mock_send.assert_not_called()


def test_main_sends_mail_with_optional_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAIL_HOST", "smtp.example.org")
    monkeypatch.setenv("MAIL_USER", "bot@example.org")
    monkeypatch.setenv("MAIL_PASSWORD", "pw")
    monkeypatch.setenv("MAIL_TO", "antoine@example.org")
    monkeypatch.setenv("GITHUB_TOKEN", "gh-tok")

    now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    issue = {
        "number": 8,
        "title": "Grid gap: pydantic",
        "html_url": "https://github.com/antoine-tena/ion-repo/issues/8",
        "user": {"login": "alice"},
        "created_at": now_iso,
        "updated_at": now_iso,
    }
    sent: list[tuple[daily_digest.MailConfig, str, str]] = []

    def fake_send(cfg: daily_digest.MailConfig, subject: str, body: str) -> None:
        sent.append((cfg, subject, body))

    with (
        patch.object(daily_digest, "fetch_open_issues_and_prs", return_value=[issue]),
        patch.object(daily_digest, "fetch_recent_discussions", return_value=[]),
        patch.object(daily_digest, "summarize_with_github_models", return_value="1 gap report."),
        patch.object(daily_digest, "send_mail", side_effect=fake_send),
    ):
        rc = daily_digest.main(["--summarize"])

    assert rc == 0
    assert len(sent) == 1
    cfg, _subject, body = sent[0]
    assert cfg.recipient == "antoine@example.org"
    assert body.startswith("Summary: 1 gap report.\n\n")
    assert "Gap #8: Grid gap: pydantic" in body


def test_main_without_mail_secrets_asks_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("MAIL_HOST", "MAIL_USER", "MAIL_PASSWORD", "MAIL_TO"):
        monkeypatch.delenv(var, raising=False)
    with (
        patch.object(daily_digest, "fetch_open_issues_and_prs") as fetch,
        patch.object(daily_digest, "send_mail") as send,
    ):
        assert daily_digest.main([]) == 0
    fetch.assert_not_called()
    send.assert_not_called()


@pytest.mark.parametrize("failure", [None, smtplib.SMTPRecipientsRefused({})])
def test_the_public_log_names_no_mail_address(
    failure: Exception | None,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_mail(monkeypatch)
    now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    issue = {
        "number": 9,
        "title": "Bug",
        "html_url": "https://github.com/antoine-tena/ion-repo/issues/9",
        "user": {"login": "alice"},
        "created_at": now_iso,
        "updated_at": now_iso,
    }
    with (
        patch.object(daily_digest, "fetch_open_issues_and_prs", return_value=[issue]),
        patch.object(daily_digest, "fetch_recent_discussions", return_value=[]),
        patch.object(daily_digest, "send_mail", side_effect=failure),
    ):
        assert daily_digest.main([]) == (0 if failure is None else 1)
    out, err = capsys.readouterr()
    assert "@example.org" not in out + err


def test_a_new_comment_on_an_outside_issue_waits_for_the_maintainer() -> None:
    since = datetime(2026, 12, 20, 7, 0, tzinfo=UTC)
    issue = {
        "number": 12,
        "title": "Still broken",
        "html_url": "https://github.com/antoine-tena/ion-repo/issues/12",
        "user": {"login": "alice"},
        "created_at": "2026-12-10T10:00:00Z",
        "updated_at": "2026-12-21T10:00:00Z",
    }
    data = daily_digest.build_digest([issue], [], since=since)
    assert [item.number for item in data.waiting] == [12]


def test_the_workflow_runs_the_script_with_the_project_python() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version = project["project"]["requires-python"].removeprefix(">=")
    workflow = (ROOT / ".github/workflows/daily-digest.yml").read_text(encoding="utf-8")
    assert f"uv run --no-project --python {version} scripts/daily_digest.py" in workflow
    assert "python3 scripts/daily_digest.py" not in workflow


def test_the_workflow_does_nothing_while_the_mail_secrets_are_absent() -> None:
    workflow = (ROOT / ".github/workflows/daily-digest.yml").read_text(encoding="utf-8")
    steps = workflow.split("    steps:\n")[1].split("      - ")[1:]
    assert steps
    for step in steps:
        assert "if: env.HAS_MAIL == 'true' || inputs.dry_run" in step
