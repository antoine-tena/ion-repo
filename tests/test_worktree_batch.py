"""`ion repo worktree`: the list and the batch of several worktrees (ion-repo#T-439)."""

import json
import subprocess
from pathlib import Path

import pytest

from ion_repo import cleanup, worktree_batch, worktree_list
from ion_repo.shell import KilnError


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _commit(tree: Path, name: str, content: str) -> None:
    (tree / name).write_text(content, encoding="utf-8")
    _git(tree, "add", name)
    _git(tree, "commit", "-q", "-m", f"add {name}")


def _add(repo: Path, branch: str) -> Path:
    tree = repo / ".claude" / "worktrees" / branch.replace("/", "-")
    _git(repo, "worktree", "add", "-q", "--no-track", "-b", branch, str(tree), "develop")
    return tree


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repo and its bare remote: a clean branch, a conflicting one, one with uncommitted work."""
    monkeypatch.setattr(cleanup, "CLAUDE_DIR", tmp_path / "claude")
    monkeypatch.setattr(cleanup, "_open_pr_branches", lambda _: set())
    _git(tmp_path, "init", "-q", "--bare", "-b", "develop", "remote.git")
    _git(tmp_path, "init", "-q", "-b", "develop", "repo")
    root = tmp_path / "repo"
    (root / ".git" / "info" / "exclude").write_text(".claude/\n", encoding="utf-8")
    _commit(root, "shared.txt", "base\n")
    _git(root, "remote", "add", "origin", str(tmp_path / "remote.git"))
    _git(root, "push", "-q", "-u", "origin", "develop")
    _commit(_add(root, "feat/clean"), "clean.txt", "clean\n")
    _commit(_add(root, "feat/conflict"), "shared.txt", "theirs\n")
    wip = _add(root, "feat/wip")
    _commit(wip, "wip.txt", "committed\n")
    (wip / "draft.txt").write_text("unsaved\n", encoding="utf-8")
    _commit(root, "shared.txt", "ours\n")
    _git(root, "push", "-q")
    monkeypatch.chdir(root)
    return root


def test_the_list_judges_each_worktree_from_a_real_status(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    worktree_list.list_worktrees(repo, as_json=True)

    rows = {row["branch"]: row for row in json.loads(capsys.readouterr().out)}
    assert rows["feat/clean"]["verdict"] == "ready to merge"
    assert rows["feat/clean"]["ahead"] == 1
    assert rows["feat/conflict"]["verdict"] == "conflicts with develop: shared.txt"
    assert rows["feat/wip"]["verdict"] == "uncommitted work"
    assert rows["feat/wip"]["uncommitted"] == 1


def test_a_failing_git_status_is_never_clean(repo: Path) -> None:
    (repo / ".git" / "worktrees" / "feat-clean" / "index").write_bytes(b"broken")

    rows = {row.branch: row for row in worktree_list.list_worktrees(repo)}

    assert rows["feat/clean"].uncommitted is None
    assert rows["feat/clean"].verdict == "git status failed: not judged"


def test_a_batch_merges_the_clean_branch_and_names_the_others(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    conflict_head = _git(repo, "rev-parse", "feat/conflict")

    done = worktree_batch.merge_batch(repo, ["feat/conflict", "feat/wip", "feat/clean"])

    said = capsys.readouterr()
    assert not done
    assert "feat/conflict: left, conflicts with develop: shared.txt" in said.err
    assert "feat/wip: left, 1 uncommitted file(s)" in said.err
    assert _git(repo, "show", "origin/develop:clean.txt") == "clean"
    assert not (repo / ".claude" / "worktrees" / "feat-clean").exists()
    assert "feat/clean" not in _git(repo, "branch", "--format=%(refname:short)")
    assert _git(repo, "rev-parse", "feat/conflict") == conflict_head
    wip = repo / ".claude" / "worktrees" / "feat-wip"
    assert (wip / "draft.txt").read_text(encoding="utf-8") == "unsaved\n"
    assert _git(repo, "status", "--porcelain") == ""


def test_a_batch_leaves_the_main_tree_on_its_branch(repo: Path) -> None:
    _git(repo, "switch", "-q", "-c", "chore/elsewhere")

    assert worktree_batch.merge_batch(repo, ["feat/clean"])

    assert _git(repo, "branch", "--show-current") == "chore/elsewhere"
    assert _git(repo, "show", "origin/develop:clean.txt") == "clean"
    assert not (repo / ".claude" / "worktrees" / ".merge-develop").exists()


def test_a_locked_worktree_is_merged_and_kept(repo: Path) -> None:
    tree = repo / ".claude" / "worktrees" / "feat-clean"
    _git(repo, "worktree", "lock", str(tree))

    assert worktree_batch.merge_batch(repo, ["feat/clean"])

    assert tree.is_dir()


def test_a_refused_push_stops_the_batch_and_removes_nothing(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    hook = repo.parent / "remote.git" / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    (repo / "note.txt").write_text("untracked\n", encoding="utf-8")
    develop, clean = (_git(repo, "rev-parse", name) for name in ("develop", "feat/clean"))

    assert not worktree_batch.merge_batch(repo, ["feat/clean", "feat/wip"])

    said = capsys.readouterr().err
    assert "feat/clean: left, push refused: develop is back as it was" in said
    assert "feat/wip: left, not tried" in said
    assert _git(repo, "rev-parse", "develop") == develop
    assert _git(repo, "rev-parse", "feat/clean") == clean
    assert _git(repo, "status", "--porcelain") == "?? note.txt"
    assert (repo / ".claude" / "worktrees" / "feat-clean").is_dir()


def test_delete_keeps_uncommitted_work_and_unmerged_commits(repo: Path) -> None:
    assert not worktree_batch.delete_batch(repo, ["feat/conflict", "feat/wip", "develop"])

    branches = _git(repo, "branch", "--format=%(refname:short)").split()
    assert {"develop", "feat/conflict", "feat/wip"} <= set(branches)
    assert not (repo / ".claude" / "worktrees" / "feat-conflict").exists()
    assert (repo / ".claude" / "worktrees" / "feat-wip" / "draft.txt").is_file()


def test_a_merge_git_refuses_leaves_develop_as_it_was(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A file of the main tree git does not track, where the branch brings one of the same name.
    (repo / "clean.txt").write_text("mine\n", encoding="utf-8")
    develop = _git(repo, "rev-parse", "develop")

    assert not worktree_batch.merge_batch(repo, ["feat/clean"])

    assert "feat/clean: left, git refused the merge" in capsys.readouterr().err
    assert _git(repo, "rev-parse", "develop") == develop
    assert (repo / "clean.txt").read_text(encoding="utf-8") == "mine\n"
    assert (repo / ".claude" / "worktrees" / "feat-clean").is_dir()


def test_work_uncommitted_in_the_main_tree_stops_the_batch(repo: Path) -> None:
    (repo / "shared.txt").write_text("being edited\n", encoding="utf-8")
    develop = _git(repo, "rev-parse", "develop")

    with pytest.raises(KilnError, match="nothing merged"):
        worktree_batch.merge_batch(repo, ["feat/clean"])

    assert _git(repo, "rev-parse", "develop") == develop
    assert (repo / "shared.txt").read_text(encoding="utf-8") == "being edited\n"
