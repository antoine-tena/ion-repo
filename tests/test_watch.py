"""Tests for scripts/watch.py (ion-repo#T-363)."""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest


def load_watch() -> ModuleType:
    if "watch" in sys.modules:
        return sys.modules["watch"]
    path = Path(__file__).resolve().parent.parent / "scripts" / "watch.py"
    spec = importlib.util.spec_from_file_location("watch", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["watch"] = module
    spec.loader.exec_module(module)
    return module


def test_parse_awesome_diff_extracts_added_tools_only() -> None:
    watch = load_watch()
    diff = "\n".join(
        [
            "+++ b/README.md",
            "- [OldTool](https://github.com/org/old) - removed",
            "  [Context](https://github.com/org/ctx) - unchanged",
            "+ * [Ty](https://github.com/astral-sh/ty) - Fast Python type checker.",
            "+ * ![badge](https://img.shields.io/badge/foo-bar)",
        ]
    )
    cands = watch.parse_awesome_diff(diff, "vinta/awesome-python", ("python",))
    assert len(cands) == 1
    assert cands[0].key == "github:astral-sh/ty"
    assert cands[0].name == "Ty"
    assert cands[0].sources == ("awesome:vinta/awesome-python",)
    assert cands[0].stacks == ("python",)


def test_collect_feeds_filters_old_entries_and_extracts_repo_links() -> None:
    watch = load_watch()
    now = datetime(2026, 10, 26, 12, 0, tzinfo=UTC)
    recent_struct = (now - timedelta(days=2)).timetuple()
    old_struct = (now - timedelta(days=20)).timetuple()

    def fake_get(url: str) -> tuple[int, str]:
        if "pycoders" in url:
            return 200, "pycoders-xml"
        return 404, ""

    def fake_parse(body: str) -> SimpleNamespace:
        assert body == "pycoders-xml"
        return SimpleNamespace(
            entries=[
                SimpleNamespace(
                    title="Fresh tool",
                    link="https://github.com/example/fresh",
                    summary="Great tool",
                    published_parsed=recent_struct,
                ),
                SimpleNamespace(
                    title="Old tool",
                    link="https://github.com/example/old",
                    summary="Stale",
                    published_parsed=old_struct,
                ),
            ]
        )

    cands = watch.collect_feeds(http_get=fake_get, parse_feed=fake_parse, since_days=7, now=now)
    assert [c.key for c in cands] == ["github:example/fresh"]
    assert cands[0].sources == ("feed:PyCoder's Weekly",)


def test_collect_show_hn_and_ecosystems_and_gap_reports() -> None:
    watch = load_watch()
    now = datetime(2026, 10, 26, 12, 0, tzinfo=UTC)
    recent_iso = (now - timedelta(days=1)).isoformat()

    def fake_get(url: str) -> tuple[int, str]:
        if "hn.algolia.com" in url:
            return 200, json.dumps(
                {
                    "hits": [
                        {
                            "title": "Show HN: Fast Python linter in Rust",
                            "url": "https://github.com/org/fastlint",
                            "points": 120,
                            "objectID": "999",
                            "created_at": recent_iso,
                        }
                    ]
                }
            )
        if "packages.ecosyste.ms/api/v1/registries/pypi.org" in url:
            return 200, json.dumps(
                [
                    {
                        "name": "fast-pkg",
                        "dependent_packages_count": 250,
                        "repository_url": "https://github.com/org/fast-pkg",
                        "licenses": "MIT",
                        "latest_release_published_at": recent_iso,
                    }
                ]
            )
        if "api.github.com/repos/antoine-tena/ion-repo/issues" in url:
            return 200, json.dumps(
                [
                    {
                        "title": "Standard gap: Ruff format check",
                        "html_url": "https://github.com/antoine-tena/ion-repo/issues/42",
                        "reactions": {"+1": 2},
                        "updated_at": recent_iso,
                        "body": "python ruff",
                    },
                    {
                        "title": "Grid gap: Single report",
                        "html_url": "https://github.com/antoine-tena/ion-repo/issues/43",
                        "reactions": {"+1": 0},
                        "updated_at": recent_iso,
                        "body": "python",
                    },
                ]
            )
        return 404, ""

    hn = watch.collect_show_hn(http_get=fake_get, now=now)
    assert len(hn) == 1
    assert hn[0].stacks == ("python",)

    eco, new_counts = watch.collect_ecosystems(
        http_get=fake_get, prev_dependents={"pypi.org:fast-pkg": 100}
    )
    assert len(eco) == 1
    assert eco[0].sources == ("ecosyste.ms (+150 dependents)",)
    assert new_counts["pypi.org:fast-pkg"] == 250

    gaps = watch.collect_gap_reports(http_get=fake_get)
    assert len(gaps) == 1
    assert gaps[0].name == "Ruff format check"
    assert gaps[0].sources == ("gap_report (3 reports)",)


def test_filter_candidates_enforces_seen_stack_license_age_and_cap() -> None:
    watch = load_watch()
    now = datetime(2026, 10, 26, 12, 0, tzinfo=UTC)
    fresh = now - timedelta(days=10)
    stale = now - timedelta(days=400)

    cands = [
        watch.Candidate("seen:1", "Seen", "https://a", "", ("s",), ("python",), "MIT", fresh),
        watch.Candidate("nostack:1", "NoStack", "https://b", "", ("s",), (), "MIT", fresh),
        watch.Candidate("nolic:1", "NoLic", "https://c", "", ("s",), ("python",), None, fresh),
        watch.Candidate(
            "badlic:1", "BadLic", "https://d", "", ("s",), ("python",), "NOASSERTION", fresh
        ),
        watch.Candidate("stale:1", "Stale", "https://e", "", ("s",), ("python",), "MIT", stale),
        watch.Candidate(
            "good:1", "Good", "https://f", "", ("s1", "s2"), ("python",), "MIT", fresh, 5
        ),
    ]
    kept = watch.filter_candidates(cands, seen={"seen:1"}, now=now, max_candidates=15)
    assert [c.key for c in kept] == ["good:1"]


def test_run_watch_updates_state_and_returns_empty_on_empty_week(tmp_path: Path) -> None:
    watch = load_watch()
    now = datetime(2026, 10, 26, 12, 0, tzinfo=UTC)
    state_path = tmp_path / "state.json"

    selected, body = watch.run_watch(
        state_path=state_path,
        http_get=lambda _url: (404, ""),
        parse_feed=lambda _text: SimpleNamespace(entries=[]),
        diff_fn=lambda _repo, _days: "",
        now=now,
    )
    assert selected == []
    assert body == ""
    assert state_path.is_file()


def test_run_watch_deduplicates_across_weeks(tmp_path: Path) -> None:
    watch = load_watch()
    now = datetime(2026, 10, 26, 12, 0, tzinfo=UTC)
    recent_iso = (now - timedelta(days=2)).isoformat()
    state_path = tmp_path / "state.json"

    def fake_get(url: str) -> tuple[int, str]:
        if "api.github.com/repos/org/newtool" in url:
            return 200, json.dumps(
                {
                    "license": {"spdx_id": "MIT"},
                    "pushed_at": recent_iso,
                    "language": "Python",
                    "description": "A new tool",
                }
            )
        return 404, ""

    def fake_diff(repo: str, _days: int) -> str:
        if repo == "vinta/awesome-python":
            return "+ * [NewTool](https://github.com/org/newtool) - Great new tool"
        return ""

    first, body1 = watch.run_watch(
        state_path=state_path,
        http_get=fake_get,
        parse_feed=lambda _t: SimpleNamespace(entries=[]),
        diff_fn=fake_diff,
        now=now,
    )
    assert [c.name for c in first] == ["NewTool"]
    assert "NewTool" in body1
    assert time.time() > 0

    second, body2 = watch.run_watch(
        state_path=state_path,
        http_get=fake_get,
        parse_feed=lambda _t: SimpleNamespace(entries=[]),
        diff_fn=fake_diff,
        now=now + timedelta(days=7),
    )
    assert second == []
    assert body2 == ""


def test_an_outside_text_notifies_nobody_and_adds_no_link() -> None:
    watch = load_watch()

    text = watch.as_plain_text("by @someone\n[free](https://bad.example) <img src=x> `code`")

    assert "@someone" not in text and "\n" not in text
    assert not set("[]<>`") & set(text)


def test_only_github_receives_the_token(monkeypatch: pytest.MonkeyPatch) -> None:
    watch = load_watch()
    monkeypatch.setenv("GH_TOKEN", "secret")

    assert "Authorization" in watch.request_headers("https://api.github.com/repos/a/b")
    for url in ("https://pypi.org/pypi/a/json", "https://api.github.com.bad.example/"):
        assert "Authorization" not in watch.request_headers(url)
