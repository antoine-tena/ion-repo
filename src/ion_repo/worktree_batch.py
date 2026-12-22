"""`ion repo worktree --merge` / `--delete`: the chosen batch of worktrees (ion-repo#T-439).
A branch that cannot be taken is named with its reason and keeps everything it holds."""

from __future__ import annotations

import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from ion_score import ui

from ion_repo import cleanup, worktree_list
from ion_repo.dev import background
from ion_repo.fleet import WORKTREES_DIR, _has_ref
from ion_repo.shell import KilnError, capture, run
from ion_repo.worktree_list import Repo, conflicts, uncommitted_files


class _LeftError(Exception):
    """Why a branch of the batch is left as it is."""


def merge_batch(cwd: Path, branches: list[str]) -> bool:
    """Merge each branch into the integration branch, push, then remove what is merged and free.
    A refused push is undone: the integration branch stays as it was. False when a branch was
    left."""
    repo = worktree_list.load_repo(cwd)
    removed: list[dict[str, str | None]] = []
    left = 0
    with _undo_kept(repo, removed), _integration_tree(repo) as tree:
        for position, branch in enumerate(branches):
            before = capture(["git", "rev-parse", "HEAD"], tree)
            try:
                _merge_one(repo, tree, branch)
            except _LeftError as reason:
                left += 1
                ui.error(f"{branch}: left, {reason}")
                continue
            if repo.has_origin and not _push(tree, repo.integration):
                left += len(branches) - position
                ui.error(f"{branch}: left, {_undo_merge(repo, tree, before)}")
                for untried in branches[position + 1 :]:
                    ui.error(f"{untried}: left, not tried after the refused push")
                break
            ui.success(f"{branch}: merged into {repo.integration}")
            _remove_one(repo, branch, removed)
    return not left


def delete_batch(cwd: Path, branches: list[str]) -> bool:
    """Remove the worktree of each branch, and the branch once merged. False when one was kept."""
    repo = worktree_list.load_repo(cwd)
    removed: list[dict[str, str | None]] = []
    with _undo_kept(repo, removed):
        kept = [branch for branch in branches if not _remove_one(repo, branch, removed)]
    return not kept


@contextmanager
def _undo_kept(repo: Repo, removed: list[dict[str, str | None]]) -> Iterator[None]:
    """What was removed is kept for `ion repo cleanup --undo`, also when the batch breaks off."""
    try:
        yield
    finally:
        if removed:
            cleanup._save_undo(repo.main_tree, removed)


def _entry(repo: Repo, branch: str) -> cleanup._WorktreeEntry | None:
    entries = worktree_list.linked_worktrees(repo)
    return next((entry for entry in entries if entry.branch == branch), None)


def _check_branch(repo: Repo, branch: str) -> None:
    if branch in cleanup.BASE_BRANCHES | {repo.integration}:
        raise _LeftError("a base branch")
    if not _has_ref(repo.main_tree, f"refs/heads/{branch}"):
        raise _LeftError("no such local branch")


def _check_clean(entry: cleanup._WorktreeEntry) -> None:
    files = uncommitted_files(entry.path)
    if files is None:
        raise _LeftError(f"git status failed in {entry.path}")
    if files:
        raise _LeftError(
            f"{len(files)} uncommitted file(s) in {entry.path}: {', '.join(files[:5])}"
        )


def _merge_one(repo: Repo, tree: Path, branch: str) -> None:
    _check_branch(repo, branch)
    if branch.startswith(cleanup.RELEASE_PREFIXES):
        raise _LeftError("a release is merged by /repo:release")
    if entry := _entry(repo, branch):
        _check_clean(entry)
    if cleanup._is_ancestor(repo.main_tree, branch, repo.base):
        raise _LeftError(f"nothing to merge, already in {repo.integration}")
    if clashing := conflicts(tree, "HEAD", branch):
        raise _LeftError(f"conflicts with {repo.integration}: {', '.join(clashing)}")
    message = f"Merge branch '{branch}' into {repo.integration}"
    done = subprocess.run(
        ["git", "merge", "--no-ff", "-q", branch, "-m", message],
        cwd=tree,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        _abort_own_merge(tree, branch)
        raise _LeftError(f"git refused the merge: {(done.stderr or done.stdout).strip()}")


def _abort_own_merge(tree: Path, branch: str) -> None:
    """Never another session's merge: only the one stopped on this branch's commit."""
    merging = subprocess.run(
        ["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"],
        cwd=tree,
        capture_output=True,
        text=True,
        check=False,
    )
    if merging.stdout.strip() == capture(["git", "rev-parse", branch], tree):
        run(["git", "merge", "--abort"], tree)


def _push(tree: Path, integration: str) -> bool:
    done = subprocess.run(["git", "push", "-q", "origin", integration], cwd=tree, check=False)
    return done.returncode == 0


def _undo_merge(repo: Repo, tree: Path, before: str) -> str:
    """Back to the commit of before the merge, which its branch still holds: `--keep` refuses
    rather than touch a file changed since. Returns what is to be said."""
    if capture(["git", "rev-parse", "HEAD^1"], tree) == before:
        done = subprocess.run(
            ["git", "reset", "-q", "--keep", before], cwd=tree, capture_output=True, check=False
        )
        if done.returncode == 0:
            return f"push refused: {repo.integration} is back as it was"
    return f"push refused, and its merge is still in local {repo.integration}"


@contextmanager
def _integration_tree(repo: Repo) -> Iterator[Path]:
    """A tree on the integration branch, up to date: the one that has it checked out, else a
    temporary worktree. The main tree never changes branch."""
    holder = next(
        (
            entry.path
            for entry in cleanup._list_worktrees(repo.main_tree)
            if entry.branch == repo.integration
        ),
        None,
    )
    tree = holder or _temporary_tree(repo)
    try:
        _check_target(repo, tree)
        yield tree
    finally:
        if holder is None:
            run(["git", "worktree", "remove", str(tree)], repo.main_tree)


def _temporary_tree(repo: Repo) -> Path:
    tree = repo.main_tree / WORKTREES_DIR / f".merge-{repo.integration.replace('/', '-')}"
    run(["git", "worktree", "add", "-q", str(tree), repo.integration], repo.main_tree)
    return tree


def _check_target(repo: Repo, tree: Path) -> None:
    changed = capture(["git", "status", "--porcelain", "--untracked-files=no"], tree)
    if changed or _has_ref(tree, "MERGE_HEAD"):
        raise KilnError(f"{tree} has uncommitted changes or a merge under way: nothing merged")
    if repo.has_origin and _has_ref(tree, f"refs/remotes/origin/{repo.integration}"):
        run(["git", "merge", "-q", "--ff-only", f"origin/{repo.integration}"], tree)


def _remove_one(repo: Repo, branch: str, removed: list[dict[str, str | None]]) -> bool:
    """Worktree then branch, never by force; a branch not merged keeps its commits."""
    try:
        _check_branch(repo, branch)
        head = capture(["git", "rev-parse", branch], repo.main_tree)
        if entry := _entry(repo, branch):
            _remove_worktree(repo, entry)
            removed.append(_record("worktree", str(entry.path), branch, head))
    except _LeftError as reason:
        ui.error(f"{branch}: kept, {reason}")
        return False
    merged_into = repo.integration if not repo.has_origin else f"origin/{repo.integration}"
    if not cleanup._is_ancestor(repo.main_tree, branch, merged_into):
        ui.error(f"{branch}: branch kept, its commits are not in {repo.integration} "
                 f"(git branch -D {branch} drops them)")  # fmt: skip
        return False
    if cleanup._delete_merged_branch(repo.main_tree, branch, head, merged_into):
        removed.append(_record("branch", None, branch, head))
        _delete_remote_branch(repo, branch, merged_into)
        ui.success(f"{branch}: removed")
    return True


def _remove_worktree(repo: Repo, entry: cleanup._WorktreeEntry) -> None:
    open_prs = cleanup._open_pr_branches(repo.main_tree) if repo.has_origin else set()
    sessions = cleanup._active_sessions(repo.main_tree)
    if held := worktree_list.held_back(repo, entry, sessions, open_prs):
        raise _LeftError(f"worktree {', '.join(held)}")
    _check_clean(entry)
    background.stop(entry.path)
    done = subprocess.run(
        ["git", "worktree", "remove", str(entry.path)],
        cwd=repo.main_tree,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise _LeftError(done.stderr.strip())


def _record(kind: str, path: str | None, branch: str, head: str) -> dict[str, str | None]:
    return {"kind": kind, "path": path, "branch": branch, "head": head}


def _delete_remote_branch(repo: Repo, branch: str, merged_into: str) -> None:
    """Only while origin's copy holds nothing the integration branch lacks."""
    if not repo.has_origin:
        return
    listed = capture(["git", "ls-remote", "origin", f"refs/heads/{branch}"], repo.main_tree)
    if listed and cleanup._is_ancestor(repo.main_tree, listed.split()[0], merged_into):
        subprocess.run(
            ["git", "push", "-q", "origin", "--delete", branch], cwd=repo.main_tree, check=False
        )
