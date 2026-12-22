"""The roadmap worked unattended (ion-repo#T-74), against a fake `claude` and a fake `gh`."""

import json
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import TypedDict, Unpack

import pytest
from ion_score.score import Finding
from modernize_repo import NAMED, RULE, Fakes, commit, git, make_repo

from ion_repo import check
from ion_repo.modernize import headless, log, run
from ion_repo.modernize.report import Night
from ion_repo.shell import KilnError

BRANCH = "chore/modernize-bare-except"


@pytest.fixture(autouse=True)
def fakes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Fakes:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(check, "has_checks", lambda _root: True)
    monkeypatch.setattr(check, "run_checks", lambda *_, **__: [])
    return Fakes(tmp_path, monkeypatch)


@pytest.fixture
def three_oks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: "ok")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return make_repo(tmp_path)


class Options(TypedDict, total=False):
    item_minutes: int
    night_minutes: int
    dry_run: bool
    clock: Callable[[], float]


def _night(root: Path, tmp_path: Path, **options: Unpack[Options]) -> Night:
    return run.run(root, rule=RULE, report_path=tmp_path / "report.md", **options)


def _on_origin(root: Path) -> list[str]:
    return git(root, "ls-remote", "--heads", "origin").split()[1::2]


def test_the_plan_and_budget_are_said_without_starting(
    root: Path, tmp_path: Path, fakes: Fakes, capsys: pytest.CaptureFixture[str]
) -> None:
    night = _night(root, tmp_path, item_minutes=15, night_minutes=60, dry_run=True)

    out = capsys.readouterr().out
    assert night.planned == [RULE]
    assert "15 min of session per item, 60 min for the night" in out
    assert "one at a time" in out
    assert fakes.calls("claude") == []
    assert not (tmp_path / "report.md").exists()


def test_the_budget_stays_within_the_quota(root: Path) -> None:
    for options, said in (
        ({"item_minutes": 0}, "must be positive"),
        ({"night_minutes": run.MAX_NIGHT_MINUTES + 1}, "quota"),
        ({"item_minutes": 30, "night_minutes": 20}, "cannot exceed"),
        ({"model": "haiku"}, "unknown model"),
    ):
        with pytest.raises(KilnError, match=said):
            run.run(root, **options)


def test_nothing_starts_without_a_terminal_and_three_ok(
    root: Path, tmp_path: Path, fakes: Fakes, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(KilnError, match="in a terminal"):
        _night(root, tmp_path)

    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    answers = iter(["ok", "ok", "no"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    with pytest.raises(KilnError, match="nothing was started"):
        _night(root, tmp_path)
    assert fakes.calls("claude") == []


def test_a_closed_gap_becomes_a_pull_request_never_merged(
    root: Path, tmp_path: Path, fakes: Fakes, three_oks: None
) -> None:
    develop = git(root, "rev-parse", "origin/develop")

    night = _night(root, tmp_path)

    [outcome] = night.outcomes
    assert (outcome.status, outcome.pr_url) == ("pr_opened", "https://github.test/demo/1")
    assert outcome.flagged == ()
    [pull_request] = fakes.calls("gh")
    assert pull_request[:6] == ["pr", "create", "--base", "develop", "--head", BRANCH]
    assert f"refs/heads/{BRANCH}" in _on_origin(root)
    assert git(root, "ls-remote", "origin", "develop").split()[0] == develop
    assert not (root / ".claude" / "worktrees" / "chore-modernize-bare-except").exists()
    [session] = fakes.calls("claude")
    assert session[0] == "-p" and "waivers.toml" in session[1]
    assert session[session.index("--permission-mode") + 1] == "acceptEdits"
    assert "Bash(git push:*)" in session[session.index("--disallowedTools") + 1]
    assert "--dangerously-skip-permissions" not in session
    [entry] = log.load()
    assert (entry.rule, entry.pattern, entry.repo) == (RULE, "name the exception", "demo")
    assert entry.tokens_spent == 215 and entry.points_won > 0
    assert "Pull requests opened: 1 of 1" in (tmp_path / "report.md").read_text()


def test_the_session_s_permissions_are_closed() -> None:
    """Nobody watches: the person's own allow rules (`git *`, `Edit(~/code/**)`…) never reach the
    session, no MCP server nor other tool, and a file is edited in the worktree only."""
    command = headless.claude_command("prompt", "sonnet")

    assert command[command.index("--setting-sources") + 1] == "project"
    assert "--strict-mcp-config" in command
    assert command[command.index("--tools") + 1] == "Bash,Read,Edit,Write,Glob,Grep"
    allowed = command[command.index("--allowedTools") + 1].split(",")
    assert all(rule.startswith("Bash(") for rule in allowed), "a bare file tool reads anywhere"
    refused = command[command.index("--disallowedTools") + 1]
    for never in ("git push", "git merge", "git commit --no-verify", "git add -f", "gh"):
        assert f"Bash({never}:*)" in refused


def test_files_out_of_scope_are_named_in_the_pull_request(
    root: Path, tmp_path: Path, fakes: Fakes, three_oks: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_CLAUDE", "outside")

    [outcome] = _night(root, tmp_path).outcomes

    assert outcome.status == "pr_opened"
    [line] = outcome.flagged
    assert line.endswith("src/demo/other.py")
    assert "src/demo/other.py" in fakes.calls("gh")[0][-1]


@pytest.mark.parametrize(
    ("action", "status"),
    [
        ("nothing", "no_changes"),
        ("half", "gap_open"),
        ("waive", "waived"),
        ("uncommitted", "uncommitted"),
    ],
)
def test_nothing_leaves_on_the_sessions_word(
    root: Path,
    tmp_path: Path,
    fakes: Fakes,
    three_oks: None,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
    status: str,
) -> None:
    monkeypatch.setenv("FAKE_CLAUDE", action)

    [outcome] = _night(root, tmp_path).outcomes

    assert outcome.status == status
    assert fakes.calls("gh") == []
    assert _on_origin(root) == ["refs/heads/develop"]
    # Its cost is counted, and it repeats nothing.
    [entry] = log.load()
    assert (entry.pattern, entry.points_won, entry.tokens_spent) == ("", 0, 215)


def test_red_checks_open_no_pull_request(
    root: Path, tmp_path: Path, fakes: Fakes, three_oks: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    results = iter([[], ["pytest"]])  # green on the base, red after the session
    monkeypatch.setattr(check, "run_checks", lambda *_, **__: next(results))

    [outcome] = _night(root, tmp_path).outcomes

    assert (outcome.status, fakes.calls("gh")) == ("checks_failed", [])


def test_a_red_base_stops_before_any_session(
    root: Path, tmp_path: Path, fakes: Fakes, three_oks: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(check, "run_checks", lambda *_, **__: ["ruff"])

    [outcome] = _night(root, tmp_path).outcomes

    assert outcome.status == "base_red"
    assert fakes.calls("claude") == []
    assert not git(root, "branch", "--list", BRANCH)


def test_a_skipped_first_item_does_not_skip_the_base_check(
    root: Path, tmp_path: Path, fakes: Fakes, three_oks: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, *_ = run.run(root, dry_run=True).planned
    git(root, "switch", "-q", "-c", run.branch_name(first))
    commit(root, "fix: by hand", {"docs/by-hand.md": "x\n"})
    git(root, "switch", "-q", "develop")
    monkeypatch.setattr(check, "run_checks", lambda *_, **__: ["ruff"])

    night = run.run(root, report_path=tmp_path / "report.md")

    assert [outcome.status for outcome in night.outcomes] == ["skipped", "base_red"]
    assert fakes.calls("claude") == []


def test_a_pull_request_that_fails_keeps_the_work_and_its_cost(
    root: Path, tmp_path: Path, fakes: Fakes, three_oks: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_GH_FAILS", "pr")

    [outcome] = _night(root, tmp_path).outcomes

    assert outcome.status == "pr_failed"
    assert (root / ".claude" / "worktrees" / "chore-modernize-bare-except").exists()
    assert log.load()[0].tokens_spent == 215


def test_a_worktree_left_by_an_earlier_run_is_said(
    root: Path, tmp_path: Path, fakes: Fakes, three_oks: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_CLAUDE", "uncommitted")
    _night(root, tmp_path)

    [outcome] = _night(root, tmp_path).outcomes

    assert outcome.status == "skipped"
    assert "earlier run" in outcome.detail
    assert len(fakes.calls("claude")) == 1


def test_a_failing_claude_stops_the_night(
    root: Path, tmp_path: Path, fakes: Fakes, three_oks: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_CLAUDE", "fail")

    night = run.run(root, report_path=tmp_path / "report.md")

    assert [outcome.status for outcome in night.outcomes] == ["claude_failed"]
    assert "usage limit reached" in night.outcomes[0].detail
    assert night.deferred == night.planned[1:]
    assert len(fakes.calls("claude")) == 1


def test_the_night_budget_defers_what_is_left(
    root: Path, tmp_path: Path, fakes: Fakes, three_oks: None
) -> None:
    ticks = iter([0.0, 599.0])

    night = _night(root, tmp_path, item_minutes=10, night_minutes=10, clock=lambda: next(ticks))

    assert (night.outcomes, night.deferred) == ([], [RULE])
    assert fakes.calls("claude") == []
    assert f"Not worked: {RULE}." in (tmp_path / "report.md").read_text()


def test_an_earlier_runs_branch_is_left_alone(
    root: Path, tmp_path: Path, fakes: Fakes, three_oks: None
) -> None:
    git(root, "switch", "-q", "-c", BRANCH)
    kept = commit(root, "fix: by hand", {"src/demo/app.py": NAMED})
    git(root, "switch", "-q", "develop")

    [outcome] = _night(root, tmp_path).outcomes

    assert outcome.status == "skipped"
    assert git(root, "rev-parse", BRANCH) == kept
    assert fakes.calls("claude") == []


def test_an_empty_leftover_branch_does_not_block(
    root: Path, tmp_path: Path, three_oks: None
) -> None:
    git(root, "branch", BRANCH)

    assert _night(root, tmp_path).outcomes[0].status == "pr_opened"


def test_a_session_over_its_time_is_stopped_with_its_children(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    child = "import time; time.sleep(60)"
    parent = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}])"
    monkeypatch.setattr(headless, "claude_command", lambda *_: [sys.executable, "-c", parent])

    with pytest.raises(subprocess.TimeoutExpired):
        headless.launch_claude(tmp_path, "p", model="sonnet", timeout_s=1)


def test_a_settings_gap_is_left_to_the_person() -> None:
    settings = "main: force pushes allowed: https://github.com/o/r/settings/rules"
    gap = Finding("PROTECTED-BRANCH", "t", "CS", "fail", "w", "s", "f", "strict", detail=settings)
    assert run.is_on_github_settings(gap)
    assert not run.is_on_github_settings(replace(gap, locations=("a.py:1",)))


def test_an_answer_gives_its_pattern_only_when_fit_to_be_logged() -> None:
    report = json.dumps({"is_error": False, "result": "x\nPATTERN: edit a/b"})
    assert headless.pattern_of(headless.read_session(0, report, "").text) == ""
    with pytest.raises(KilnError, match="boom"):
        headless.read_session(1, "", "boom")
