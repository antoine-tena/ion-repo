"""ion-repo#T-464: on a protected branch, the update works in a worktree, main tree untouched."""

import subprocess
from pathlib import Path

from ion_repo import update
from ion_repo.stack import ANSWERS_FILE


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _repo(tmp_path: Path, branch: str) -> Path:
    _git(tmp_path, "init", "-q", "-b", branch)
    (tmp_path / ANSWERS_FILE).write_text("_src_path: x\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "init")
    return tmp_path


def test_on_develop_the_update_runs_in_a_worktree(tmp_path: Path) -> None:
    root = _repo(tmp_path, "develop")
    worktree = update.enter_update_worktree(root)
    assert worktree == root / ".claude" / "worktrees" / "ion-repo-update"
    assert _git(worktree, "branch", "--show-current") == "chore/ion-repo-update"
    assert _git(root, "branch", "--show-current") == "develop"
    assert _git(root, "status", "--porcelain") == ""


def test_a_second_run_takes_a_dated_branch(tmp_path: Path) -> None:
    root = _repo(tmp_path, "develop")
    first = update.enter_update_worktree(root)
    second = update.enter_update_worktree(root)
    assert second != first
    assert _git(second, "branch", "--show-current").startswith("chore/ion-repo-update-")


def test_on_a_work_branch_nothing_changes(tmp_path: Path) -> None:
    root = _repo(tmp_path, "feat/x")
    assert update.enter_update_worktree(root) == root
    assert not (root / ".claude" / "worktrees").exists()
