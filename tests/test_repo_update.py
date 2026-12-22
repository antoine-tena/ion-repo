import subprocess
import sys
from pathlib import Path

import pytest

from ion_repo import config, fleet, repo_update, tool_update, update
from ion_repo.fleet import PreparedRepo

DAY = tool_update.CHECK_INTERVAL


def _init_repo(root: Path, *, commit: str = "v0.4.1") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / ".git").mkdir()
    (root / ".copier-answers.yml").write_text(
        f"_commit: {commit}\n_src_path: https://github.com/antoine-tena/ion-repo.git\n"
    )
    return root


@pytest.fixture
def repo_terminal(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """A command typed by hand in a repo at v0.4.1 when GitHub is at v0.4.2."""
    repo = _init_repo(tmp_path / "app")
    monkeypatch.setattr(repo_update, "STATE_PATH", tmp_path / "repo-update.json")
    monkeypatch.setattr(repo_update, "should_check", lambda command: True)
    monkeypatch.setattr(repo_update, "latest_release", lambda: "v0.4.2")
    monkeypatch.setattr(repo_update, "_is_opted_out", lambda root: False)
    return repo


def answer(monkeypatch: pytest.MonkeyPatch, reply: str) -> list[str]:
    prompts: list[str] = []

    def fake_input(prompt: str) -> str:
        prompts.append(prompt)
        return reply

    monkeypatch.setattr("builtins.input", fake_input)
    return prompts


def test_a_yes_runs_update_on_a_branch_and_merges_when_checks_pass(
    monkeypatch: pytest.MonkeyPatch, repo_terminal: Path
) -> None:
    answer(monkeypatch, "")
    worktree = repo_terminal / ".claude/worktrees/chore-ion-repo-update"
    prepared = PreparedRepo(
        repo_terminal,
        worktree,
        "chore/ion-repo-update",
        "develop",
        "ready to merge into develop",
        True,
    )
    merged: list[PreparedRepo] = []

    def merge(item: PreparedRepo) -> str:
        merged.append(item)
        return "merged into develop"

    monkeypatch.setattr(fleet, "prepare_one", lambda root, allow_major=False: prepared)
    monkeypatch.setattr(fleet, "merge_prepared", merge)

    repo_update.offer("status", cwd=repo_terminal, now=DAY)

    assert merged == [prepared]


def test_a_conflict_sends_the_user_to_repo_update_skill(
    monkeypatch: pytest.MonkeyPatch, repo_terminal: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answer(monkeypatch, "y")
    worktree = repo_terminal / ".claude/worktrees/chore-ion-repo-update"
    worktree.mkdir(parents=True)
    prepared = PreparedRepo(
        repo_terminal,
        worktree,
        "chore/ion-repo-update",
        "develop",
        "conflicts to resolve (pyproject.toml)",
        False,
    )
    monkeypatch.setattr(fleet, "prepare_one", lambda root, allow_major=False: prepared)
    monkeypatch.setattr(update, "conflicted_files", lambda path: ["pyproject.toml"])
    monkeypatch.setattr(
        fleet, "merge_prepared", lambda item: pytest.fail("should not merge on conflict")
    )

    repo_update.offer("status", cwd=repo_terminal, now=DAY)

    out = capsys.readouterr().out
    assert "/repo:update" in out
    assert "pyproject.toml" in out


def test_a_yes_that_updated_nothing_is_not_asked_at_the_next_command(
    monkeypatch: pytest.MonkeyPatch, repo_terminal: Path
) -> None:
    prompts = answer(monkeypatch, "y")
    monkeypatch.setattr(repo_update, "_apply_update", lambda root, tag: None)

    repo_update.offer("status", cwd=repo_terminal, now=DAY)
    repo_update.offer("status", cwd=repo_terminal, now=DAY + 60)

    assert len(prompts) == 1


def test_failed_checks_do_not_merge(
    monkeypatch: pytest.MonkeyPatch, repo_terminal: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answer(monkeypatch, "y")
    worktree = repo_terminal / ".claude/worktrees/chore-ion-repo-update"
    prepared = PreparedRepo(
        repo_terminal,
        worktree,
        "chore/ion-repo-update",
        "develop",
        "failed checks (pytest): branch chore/ion-repo-update",
        False,
    )
    monkeypatch.setattr(fleet, "prepare_one", lambda root, allow_major=False: prepared)
    monkeypatch.setattr(
        fleet, "merge_prepared", lambda item: pytest.fail("should not merge on failed checks")
    )

    repo_update.offer("status", cwd=repo_terminal, now=DAY)

    assert "failed checks" in capsys.readouterr().err


def test_a_no_waits_at_the_pace_of_update_reminders(
    monkeypatch: pytest.MonkeyPatch, repo_terminal: Path
) -> None:
    prompts = answer(monkeypatch, "n")
    monkeypatch.setattr(config, "load_config", lambda: config.UserConfig(update_reminders="weekly"))

    repo_update.offer("status", cwd=repo_terminal, now=DAY)
    repo_update.offer("status", cwd=repo_terminal, now=2 * DAY)
    repo_update.offer("status", cwd=repo_terminal, now=DAY + tool_update.REFUSAL_DELAY)

    assert len(prompts) == 2

    prompts.clear()
    base = DAY + tool_update.REFUSAL_DELAY + DAY
    monkeypatch.setattr(config, "load_config", lambda: config.UserConfig(update_reminders="daily"))
    monkeypatch.setattr(repo_update, "latest_release", lambda: "v0.4.3")
    repo_update.offer("status", cwd=repo_terminal, now=base)
    repo_update.offer("status", cwd=repo_terminal, now=base + 3600)
    repo_update.offer("status", cwd=repo_terminal, now=base + DAY)

    assert len(prompts) == 2


def test_github_is_asked_once_a_day(monkeypatch: pytest.MonkeyPatch, repo_terminal: Path) -> None:
    asked: list[int] = []

    def fake_release() -> str:
        asked.append(1)
        return "v0.4.1"

    monkeypatch.setattr(repo_update, "latest_release", fake_release)

    for hour in range(5):
        repo_update.offer("status", cwd=repo_terminal, now=DAY + hour * 3600)
    repo_update.offer("status", cwd=repo_terminal, now=2 * DAY)

    assert len(asked) == 2


def test_an_up_to_date_repo_asks_nothing(
    monkeypatch: pytest.MonkeyPatch, repo_terminal: Path
) -> None:
    monkeypatch.setattr(repo_update, "latest_release", lambda: "v0.4.1")
    prompts = answer(monkeypatch, "")

    repo_update.offer("status", cwd=repo_terminal, now=DAY)

    assert prompts == []


def test_works_even_when_ion_repo_is_installed_from_a_checkout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr(tool_update, "install_source", lambda: "folder")
    for name in ("CLAUDECODE", "ION_REPO_NO_UPDATE_CHECK"):
        monkeypatch.delenv(name, raising=False)

    assert not tool_update.should_check("status")
    assert repo_update.should_check("status")


@pytest.mark.parametrize(
    ("command", "variable"),
    [
        ("status", "CLAUDECODE"),
        ("status", "ION_REPO_NO_UPDATE_CHECK"),
        ("doctor", None),
        ("update", None),
    ],
)
def test_no_offer_in_claude_code_opted_out_doctor_or_update(
    monkeypatch: pytest.MonkeyPatch, command: str, variable: str | None
) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    for name in ("CLAUDECODE", "ION_REPO_NO_UPDATE_CHECK"):
        monkeypatch.delenv(name, raising=False)
    if variable:
        monkeypatch.setenv(variable, "1")

    assert not repo_update.should_check(command)


def test_find_repo_skips_opted_out_and_frozen_and_non_ion_repos(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    non_ion = tmp_path / "other"
    (non_ion / ".git").mkdir(parents=True)
    assert repo_update.find_repo(non_ion) is None

    frozen = _init_repo(tmp_path / "frozen")
    (frozen / fleet.FROZEN_MARKER).write_text("")
    assert repo_update.find_repo(frozen) is None

    kept = _init_repo(tmp_path / "kept")
    settings = config.UserConfig(code_dir=tmp_path, frozen_repos=("kept",))
    monkeypatch.setattr(config, "load_config", lambda: settings)
    assert repo_update.find_repo(kept) is None

    worktree = _init_repo(tmp_path / "worktree")
    (worktree / ".git").rmdir()
    (worktree / ".git").write_text("gitdir: elsewhere\n")
    assert repo_update.find_repo(worktree) is None

    opted_out = _init_repo(tmp_path / "opted")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0, stdout="false\n"),
    )
    assert repo_update.find_repo(opted_out) is None
