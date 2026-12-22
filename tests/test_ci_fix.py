"""`ion repo ci --fix`: a real replay, a fake `claude` on PATH; the real one is never run."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TypedDict, Unpack

import pytest

from ion_repo import cli
from ion_repo.ci import fix, runner
from ion_repo.ci.verdict import SUCCESS_LINE, JobOutcome
from ion_repo.shell import KilnError

CI_WORKFLOW = """
on: push
jobs:
  value:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - run: cat value.txt && grep -qx good value.txt
"""
# Records its arguments and prompt, then does what the test's `plan.json` says for this call.
FAKE_CLAUDE = """\
#!{python}
import json, pathlib, sys
here = pathlib.Path(__file__).parent
calls = here / "calls.json"
done = json.loads(calls.read_text()) if calls.exists() else []
done.append({{"argv": sys.argv[1:], "prompt": sys.stdin.read(), "cwd": str(pathlib.Path.cwd())}})
calls.write_text(json.dumps(done))
plan = json.loads((here / "plan.json").read_text())
turn = plan[min(len(done), len(plan)) - 1]
for name, text in turn.get("write", {{}}).items():
    path = pathlib.Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
report = {{"type": "result", "result": turn.get("say", "")}}
if "cost" in turn:
    report["total_cost_usd"] = turn["cost"]
print(json.dumps(report))
"""


def _git(directory: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", *arguments], cwd=directory, check=True, capture_output=True, text=True
    )
    return completed.stdout.strip()


class Call(TypedDict):
    """What the fake `claude` recorded of one call."""

    argv: list[str]
    prompt: str
    cwd: str


class Bounds(TypedDict, total=False):
    max_attempts: int
    budget_usd: float


class Bench:
    def __init__(self, repo: Path, tools: Path) -> None:
        self.repo, self.tools = repo, tools

    def plan(self, *turns: dict[str, object]) -> None:
        (self.tools / "plan.json").write_text(json.dumps(list(turns)))

    @property
    def calls(self) -> list[Call]:
        path = self.tools / "calls.json"
        return json.loads(path.read_text()) if path.exists() else []

    def branches(self) -> list[str]:
        return _git(self.repo, "branch", "--format=%(refname:short)").splitlines()

    def run(self, **bounds: Unpack[Bounds]) -> bool:
        return fix.fix_ci(self.repo, "HEAD", fix.Attempts(**bounds), should_push=False)


@pytest.fixture
def bench(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bench:
    tools, repo = tmp_path / "tools", tmp_path / "project"
    tools.mkdir()
    for name, script in (
        ("claude", FAKE_CLAUDE.format(python=sys.executable)),
        ("podman", "#!/bin/sh\nexit 0\n"),
    ):
        (tools / name).write_text(script)
        (tools / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}:{os.environ['PATH']}")
    assert shutil.which("claude") == str(tools / "claude")
    monkeypatch.setattr(runner, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(runner, "LEGACY_CACHE_DIR", tmp_path / "legacy-cache")
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "develop")
    (repo / ".github/workflows").mkdir(parents=True)
    (repo / ".github/workflows/ci.yml").write_text(CI_WORKFLOW)
    (repo / "value.txt").write_text("bad\n")
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "chore: start")
    _answer(monkeypatch, "ok")
    return Bench(repo, tools)


def _answer(monkeypatch: pytest.MonkeyPatch, answer: str, *, is_terminal: bool = True) -> None:
    monkeypatch.setattr("sys.stdin.isatty", lambda: is_terminal, raising=False)
    monkeypatch.setattr("builtins.input", lambda prompt="": answer)


def _fix_branch(bench: Bench) -> str:
    return f"fix/ci-{_git(bench.repo, 'rev-parse', 'HEAD')[: runner.SHORT_SHA]}"


def test_a_red_ci_is_fixed_on_a_branch_of_its_own(bench: Bench) -> None:
    bench.plan({"write": {"value.txt": "good\n"}, "cost": 0.2})
    start = _git(bench.repo, "rev-parse", "develop")

    assert bench.run() is True

    branch = _fix_branch(bench)
    assert _git(bench.repo, "show", f"{branch}:value.txt") == "good"
    assert _git(bench.repo, "rev-parse", "develop") == start
    assert _git(bench.repo, "branch", "--show-current") == "develop"
    assert (bench.repo / "value.txt").read_text() == "bad\n"
    assert not (bench.repo / ".claude/worktrees" / branch.replace("/", "-")).exists()
    note = _git(bench.repo, "notes", "--ref=refs/notes/ci", "show", branch)
    assert note.startswith(SUCCESS_LINE)
    subject = _git(bench.repo, "log", "-1", "--format=%s", branch)
    assert subject == "fix(ci): value, attempt 1"
    assert "Tests changed" not in _git(bench.repo, "log", "-1", "--format=%b", branch)


def test_claude_is_bounded_and_given_the_failure(bench: Bench) -> None:
    bench.plan({"write": {"value.txt": "good\n"}, "cost": 0.2})

    bench.run(budget_usd=1.5)

    call = bench.calls[0]
    argv = call["argv"]
    assert argv[argv.index("--max-budget-usd") + 1] == "1.50"
    assert argv[argv.index("--tools") + 1] == "Read,Edit,Write,Glob,Grep"
    assert argv[argv.index("--permission-mode") + 1] == "acceptEdits"
    assert "--print" in argv and "--dangerously-skip-permissions" not in argv
    assert 'Failed job "value"' in call["prompt"]
    assert "grep -qx good value.txt" in call["prompt"]
    assert call["cwd"] != str(bench.repo)


def test_a_green_ci_starts_no_session(bench: Bench) -> None:
    (bench.repo / "value.txt").write_text("good\n")
    _git(bench.repo, "commit", "-q", "-a", "-m", "fix: value")

    assert bench.run() is True
    assert bench.calls == []
    assert bench.branches() == ["develop"]


def test_nothing_starts_without_the_user_s_ok(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answer(monkeypatch, "no")

    with pytest.raises(KilnError, match="nothing was started"):
        bench.run()
    assert bench.calls == []
    assert bench.branches() == ["develop"]


def test_without_a_terminal_nothing_is_replayed(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answer(monkeypatch, "ok", is_terminal=False)

    with pytest.raises(KilnError, match="in a terminal"):
        bench.run()
    assert bench.calls == []
    assert not runner.CACHE_DIR.exists()


def test_the_attempts_are_counted(bench: Bench) -> None:
    bench.plan(
        {"write": {"value.txt": "worse\n"}, "cost": 0.1},
        {"write": {"value.txt": "worst\n"}, "cost": 0.1},
        {"write": {"value.txt": "good\n"}, "cost": 0.1},
    )

    assert bench.run(max_attempts=2) is False

    assert len(bench.calls) == 2
    assert _git(bench.repo, "show", f"{_fix_branch(bench)}:value.txt") == "worst"
    assert _git(bench.repo, "rev-list", "--count", f"develop..{_fix_branch(bench)}") == "2"


def test_the_budget_is_shared_between_attempts(bench: Bench) -> None:
    bench.plan(
        {"write": {"value.txt": "worse\n"}, "cost": 1.6},
        {"write": {"value.txt": "worst\n"}, "cost": 0.4},
    )

    assert bench.run(budget_usd=2.0, max_attempts=5) is False

    budgets = [call["argv"] for call in bench.calls]
    assert [argv[argv.index("--max-budget-usd") + 1] for argv in budgets] == ["2.00", "0.40"]


def test_an_unknown_cost_counts_as_the_whole_budget(bench: Bench) -> None:
    bench.plan({"write": {"value.txt": "worse\n"}})

    assert bench.run(max_attempts=5) is False
    assert len(bench.calls) == 1


def test_a_session_that_changes_nothing_stops_the_run(bench: Bench) -> None:
    bench.plan({"cost": 0.1, "say": "the database is down"})

    assert bench.run() is False

    assert len(bench.calls) == 1
    assert bench.branches() == ["develop"]
    assert _git(bench.repo, "worktree", "list").count("\n") == 0


def test_a_changed_test_is_said_in_the_commit(bench: Bench) -> None:
    bench.plan(
        {
            "write": {"value.txt": "good\n", "tests/test_value.py": "def test_value(): ...\n"},
            "say": "Done.\nTEST-CHANGE: the old test expected the typo",
            "cost": 0.1,
        }
    )

    assert bench.run() is True

    body = _git(bench.repo, "log", "-1", "--format=%b", _fix_branch(bench))
    assert "Tests changed:\n- tests/test_value.py (added)" in body
    assert "Reason given: the old test expected the typo" in body


def test_a_rust_file_that_held_tests_is_said(bench: Bench) -> None:
    source = bench.repo / "src/lib.rs"
    source.parent.mkdir()
    source.write_text("fn one() -> u8 { 1 }\n#[cfg(test)]\nmod tests {}\n")
    _git(bench.repo, "add", "--all")
    _git(bench.repo, "commit", "-q", "-m", "feat: rust")
    bench.plan(
        {"write": {"value.txt": "good\n", "src/lib.rs": "fn one() -> u8 { 1 }\n"}, "cost": 0.1}
    )

    assert bench.run() is True

    body = _git(bench.repo, "log", "-1", "--format=%b", _fix_branch(bench))
    assert "Tests changed:\n- src/lib.rs (modified)" in body


def test_a_deleted_test_and_a_lowered_setting_are_said() -> None:
    message = fix.commit_message(
        [JobOutcome("back", False, "pytest")],
        [("D", "backend/tests/test_money.py"), ("M", "backend/pyproject.toml"), ("M", "a.py")],
        "",
        "2/3",
    )

    assert "- backend/tests/test_money.py (deleted)\nReason given: none" in message
    assert "Check settings changed:\n- backend/pyproject.toml (modified)" in message
    assert "a.py (" not in message


@pytest.mark.parametrize(
    "path",
    [
        ".github/workflows/ci.yml",
        ".claude/settings.json",
        "charter.toml",
        "waivers.toml",
        ".pre-commit-config.yaml",
        ".gitleaksignore",
        "oasdiff-ignore.txt",
        "backend/.gitattributes",
    ],
)
def test_a_change_to_the_ci_itself_is_left_uncommitted(bench: Bench, path: str) -> None:
    bench.plan({"write": {path: "jobs: {}\n"}, "cost": 0.1})

    with pytest.raises(KilnError, match="changed the CI itself"):
        bench.run()

    assert _git(bench.repo, "rev-parse", _fix_branch(bench)) == _git(
        bench.repo, "rev-parse", "develop"
    )


def test_an_earlier_run_s_branch_is_never_overwritten(bench: Bench) -> None:
    _git(bench.repo, "branch", _fix_branch(bench))

    with pytest.raises(KilnError, match="from an earlier run"):
        bench.run()
    assert bench.calls == []


@pytest.mark.parametrize("bounds", [{"max_attempts": 0}, {"max_attempts": 11}, {"budget_usd": 0}])
def test_bounds_are_checked(bench: Bench, bounds: Bounds) -> None:
    with pytest.raises(KilnError, match=r"--(attempts|budget)"):
        bench.run(**bounds)


def test_bounds_go_with_fix_only(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(bench.repo)

    monkeypatch.setattr("sys.argv", ["ion-repo", "ci", "--attempts", "2"])

    with pytest.raises(SystemExit) as stopped:
        cli.main()

    assert stopped.value.code != 0
    assert bench.calls == []


def test_a_kept_verdict_never_makes_a_red_or_an_attempt_green(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ion-repo#T-448 keeps the green verdict of an unchanged job: here each replay is a real one,
    even with a store that would call every job green."""
    monkeypatch.setattr(
        runner,
        "kept_verdicts",
        lambda _store, plans, _hashes: {p.job.name: "0" * 40 for p in plans},
    )
    bench.plan({"write": {"value.txt": "still bad\n"}, "cost": 0.2})

    assert bench.run(max_attempts=1) is False

    note = _git(bench.repo, "notes", "--ref=refs/notes/ci", "show", _fix_branch(bench))
    assert not note.startswith(SUCCESS_LINE)
