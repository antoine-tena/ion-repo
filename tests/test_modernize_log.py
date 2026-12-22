"""What each judgment gap costs, and the fixes made twice (ion-repo#T-137, O17)."""

import json
from pathlib import Path
from typing import TypedDict, Unpack

import pytest
from modernize_repo import NAMED, RULE, commit, git, make_repo

from ion_repo import cli
from ion_repo.modernize import log
from ion_repo.shell import KilnError


@pytest.fixture(autouse=True)
def state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)


class Extra(TypedDict, total=False):
    session: str
    recorded_at: str
    points_won: int
    tokens_spent: int
    items_left: int


def _entry(rule: str, pattern: str, repo: str, **more: Unpack[Extra]) -> log.Entry:
    return log.Entry(rule=rule, pattern=pattern, repo=repo, **more)


def _transcript(tmp_path: Path, messages: list[tuple[str, str, int]]) -> None:
    folder = tmp_path / "claude" / "projects" / "-demo"
    folder.mkdir(parents=True, exist_ok=True)
    lines = [
        json.dumps(
            {
                "timestamp": when,
                "message": {"id": ident, "usage": {"input_tokens": 1, "output_tokens": out}},
            }
        )
        for ident, when, out in messages
    ]
    (folder / "session-1.jsonl").write_text("\n".join([*lines, "cut short {"]) + "\n")


def test_a_pattern_is_spelled_one_way_and_carries_no_path() -> None:
    assert log.clean_pattern("  Name the `Exception`.  ") == "name the exception"
    for private in ("edit src/billing/client.py", "x" * 81, "a\\b"):
        with pytest.raises(KilnError, match="without a path"):
            log.clean_pattern(private)


def test_record_measures_points_items_and_tokens(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = make_repo(tmp_path)
    worktree = tmp_path / "wt" / "chore-modernize-bare-except"
    git(root, "worktree", "add", "-q", str(worktree), "-b", "chore/modernize-bare-except")
    sha = commit(worktree, "fix: name the exception", {"src/demo/app.py": NAMED})
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "session-1")
    # Two lines of one message count once.
    _transcript(tmp_path, [("m1", "2026-01-01T10:00:00Z", 9), ("m1", "2026-01-01T10:00:01Z", 9)])

    entry, new = log.record(worktree, RULE.lower(), "Name the exception")

    assert new
    assert (entry.rule, entry.pattern, entry.commit) == (RULE, "name the exception", sha)
    # The project's name, not the worktree's folder: one repo stays one repo.
    assert entry.repo == "demo"
    assert entry.points_won > 0
    assert entry.items_left >= 0
    assert entry.tokens_spent == 10
    # The same commit logged again invents no repetition.
    assert log.record(worktree, RULE, "name the exception")[1] is False
    assert len(log.load()) == 1


def test_tokens_count_since_the_session_last_logged(tmp_path: Path) -> None:
    log.append(_entry(RULE, "a", "demo", session="session-1", recorded_at="2026-01-01T11:00:00Z"))
    _transcript(tmp_path, [("m1", "2026-01-01T10:00:00Z", 9), ("m2", "2026-01-01T12:00:00Z", 4)])

    assert log.session_tokens("session-1") == 5
    assert log.session_tokens("") == 0
    assert log.session_tokens("unknown") == 0


def test_record_refuses_what_it_cannot_count(tmp_path: Path) -> None:
    root = make_repo(tmp_path)
    with pytest.raises(KilnError, match="not a rule of the Ion standard"):
        log.record(root, "BARE-EXCEPTS", "x")
    with pytest.raises(KilnError, match="cannot be negative"):
        log.record(root, RULE, "x", tokens_spent=-1)


def test_a_fix_made_twice_is_a_candidate_in_one_repo_or_across() -> None:
    for entry in (
        _entry("SQL-PARAMETERS", "bind the value", "alpha", tokens_spent=800, points_won=2),
        _entry("SQL-PARAMETERS", "bind the value", "beta", tokens_spent=100, items_left=3),
        _entry("BARE-EXCEPT", "name it", "alpha"),
        _entry("BARE-EXCEPT", "name it", "alpha"),
        _entry("README", "one way", "alpha"),
        _entry("README", "another way", "alpha"),
        # An attempt that closed nothing costs, and repeats nothing.
        _entry("NOQA-CODES", "", "alpha", tokens_spent=50),
        _entry("NOQA-CODES", "", "beta"),
    ):
        log.append(entry)
    log.log_path().write_text(log.log_path().read_text() + '{"rule": "cut')

    found = log.candidates(log.load())

    assert [(c.rule, c.occurrences, c.repo_count) for c in found] == [
        ("SQL-PARAMETERS", 2, 2),
        ("BARE-EXCEPT", 2, 1),
    ]
    costs = {item.rule: item for item in log.stats(log.load())}
    assert costs["SQL-PARAMETERS"].tokens_spent == 900
    assert costs["SQL-PARAMETERS"].points_won == 2
    assert costs["SQL-PARAMETERS"].items_left == 3
    assert costs["NOQA-CODES"].patterns == ()


def test_cli_logs_then_shows_costs_and_candidates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = make_repo(tmp_path)
    log.append(_entry(RULE, "name the exception", "elsewhere"))
    commit(root, "fix: name the exception", {"src/demo/app.py": NAMED})
    monkeypatch.chdir(root)

    monkeypatch.setattr(
        "sys.argv",
        ["ion-repo", "modernize", "log", "--rule", RULE, "--pattern", "name the exception"],
    )
    cli.main()
    assert "Fixed this way before" in capsys.readouterr().out

    monkeypatch.setattr("sys.argv", ["ion-repo", "modernize"])
    cli.main()
    out = capsys.readouterr().out
    assert "2 run(s)" in out
    assert "Converter candidates" in out
