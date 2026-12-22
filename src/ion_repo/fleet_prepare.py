"""`ion repo update --all --prepare`: every repo prepared on its update branch and reported,
then the clean ones merged on a yes.

What a run leaves unmerged is taken up by the next one: the branch notes where it stopped
(`branch.<name>.ionRepoUpdate` in the repo's git config, gone with the branch). Stopped at the
template's conflicts: once they are settled in the worktree, what they had held back runs
(conversions, dependencies), then the checks. Prepared: what reached the integration branch
since is merged in and the checks run again, with what was fixed by hand. A worktree without
that note (a run that broke halfway) is left as it is.
"""

import functools
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

from ion_score import ui

from ion_repo import fleet
from ion_repo.shell import KilnError, capture, run, step
from ion_repo.update import conflicted_files

STAGE_KEY = "ionRepoUpdate"
# Any conflict left in a file, the template's or a merge's, half settled included: git writes seven
# signs, then a space and a name.
ANY_MARKER = r"^(<<<<<<<|>>>>>>>) "
YES = ("y", "yes", "o", "oui")


def prepare_and_merge_all(
    code_dir: Path,
    roots: list[Path],
    frozen: set[Path],
    *,
    allow_major: bool,
    assume_yes: bool,
    verbose: bool,
    ask: Callable[[str], str] | None,
) -> None:
    clean: list[fleet.PreparedRepo] = []

    def work(root: Path) -> str:
        if root in frozen:
            return fleet.FROZEN_OUTCOME
        prepared = prepare(root, allow_major=allow_major)
        if prepared.is_clean:
            clean.append(prepared)
        return prepared.outcome

    started = time.monotonic()
    logs, width, left = fleet.run_fleet(code_dir, roots, work, verbose=verbose)
    total = ui.format_duration(time.monotonic() - started)
    if not clean:
        if left:
            ui.note(
                f"\n{left} of {len(roots)} repos to finish by hand ({total}): each log says why"
            )
        else:
            ui.success(f"{len(roots)} repos checked in {total}: nothing to merge")
        return
    ready_names = ", ".join(str(p.root.relative_to(code_dir)) for p in clean)
    ui.note(f"\n{len(clean)} clean repos ready to merge: {ready_names}")
    if left:
        ui.note(f"{left} of {len(roots)} repos left on their branch (conflicts or failed checks)")
    if not _confirm_merge(len(clean), assume_yes=assume_yes, ask=ask):
        return
    merge_left = _merge_clean_repos(code_dir, clean, logs=logs, width=width, verbose=verbose)
    merged = len(clean) - merge_left
    if left or merge_left:
        ui.note(f"\n{merged} merged, {left + merge_left} of {len(roots)} repos to finish by hand")
    else:
        ui.success(f"{merged} repos merged ({len(roots)} checked)")


def prepare(root: Path, *, allow_major: bool) -> fleet.PreparedRepo:
    """The repo on its update branch, checked: the one an earlier run left, or a new one."""
    pending = _pending(root)
    if pending is None:
        prepared = fleet.prepare_one(root, allow_major=allow_major)
    else:
        prepared = _take_up(root, *pending, allow_major=allow_major)
    if prepared.stage:
        run(["git", "config", _stage_key(prepared.branch), prepared.stage], root)
    return prepared


def _stage_key(branch: str) -> str:
    return f"branch.{branch}.{STAGE_KEY}"


def _pending(root: Path) -> tuple[Path, str, str] | None:
    """Worktree, branch and stage of the latest update an earlier run left."""
    pattern = f"{fleet.UPDATE_BRANCH_PREFIX.replace('/', '-')}-*"
    for worktree in sorted((root / fleet.WORKTREES_DIR).glob(pattern), reverse=True):
        branch = capture(["git", "branch", "--show-current"], worktree)
        if branch.replace("/", "-") != worktree.name:
            continue
        noted = subprocess.run(
            ["git", "config", _stage_key(branch)],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        if stage := noted.stdout.strip():
            return worktree, branch, stage
    return None


def _take_up(
    root: Path, worktree: Path, branch: str, stage: str, *, allow_major: bool
) -> fleet.PreparedRepo:
    step(f"Repo {root.name}: {branch}, left by an earlier run")
    integration = fleet.integration_branch(root)
    left = functools.partial(fleet.PreparedRepo, root, worktree, branch, integration)
    try:
        run(["git", "fetch", "-q", "origin", integration], root)
        # Merged by hand since, or emptied: a new one.
        if fleet.clear_stale_worktree(root, worktree, branch, integration):
            return fleet.prepare_one(root, allow_major=allow_major)
        if _is_merging(worktree):
            return left(f"a merge is in progress: commit it in {worktree}", False, stage)
        if marked := _conflict_markers(worktree, integration):
            outcome = f"conflicts to resolve ({', '.join(marked)}) in {worktree}"
            return left(outcome, False, stage)
        # What was settled or fixed by hand.
        fleet.commit_in_batches(worktree)
        if stage == fleet.STOPPED_AT_CONFLICTS:
            fleet.update_worktree(worktree, allow_major=allow_major, template=False)
            fleet.commit_in_batches(worktree)
            stage = fleet.PREPARED
        if not _merge_in(worktree, integration):
            outcome = f"conflicts with {integration}: merge origin/{integration} in {worktree}"
            return left(outcome, False, stage)
        if failed_checks := fleet.check_and_commit(worktree):
            outcome = (
                f"failed checks ({', '.join(failed_checks)}): branch {branch}, worktree {worktree}"
            )
            return left(outcome, False, stage)
    except KilnError as error:
        return left(f"failed: {error} (worktree left in {worktree})", False, stage)
    return left(f"ready to merge into {integration} (branch {branch})", True, stage)


def _is_merging(worktree: Path) -> bool:
    """A merge started by hand: committing around it would lose what it merges."""
    found = subprocess.run(
        ["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"],
        cwd=worktree,
        capture_output=True,
        check=False,
    )
    return found.returncode == 0


def _conflict_markers(worktree: Path, integration: str) -> list[str]:
    """Files of the update still holding a conflict: uncommitted, or committed by hand with it."""
    committed = capture(
        ["git", "diff", "--name-only", f"origin/{integration}...HEAD"], worktree
    ).splitlines()
    uncommitted = capture(
        ["git", "ls-files", "--modified", "--others", "--exclude-standard"], worktree
    ).splitlines()
    staged = capture(["git", "diff", "--name-only", "--cached"], worktree).splitlines()
    marked = set(conflicted_files(worktree))
    if touched := sorted({*committed, *uncommitted, *staged}):
        found = subprocess.run(
            ["git", "grep", "-lE", "--untracked", ANY_MARKER, "--", *touched],
            cwd=worktree,
            capture_output=True,
            text=True,
            check=False,
        )
        marked.update(found.stdout.splitlines())
    return sorted(marked)


def _merge_in(worktree: Path, integration: str) -> bool:
    """What reached the integration branch since, so that the checks see what will be merged."""
    try:
        run(["git", "merge", "-q", "--no-edit", f"origin/{integration}"], worktree)
    except KilnError:
        fleet.abort_merge(worktree)
        return False
    return True


def _confirm_merge(count: int, *, assume_yes: bool, ask: Callable[[str], str] | None) -> bool:
    if assume_yes:
        return True
    if ask is None:
        ui.note(
            "Not merged, nobody to ask: clean repos stay on their branch "
            "(re-run with --yes, or answer yes at a terminal)."
        )
        return False
    try:
        answer = ask(f"Merge {count} clean repos? [y/N] ").strip().lower()
    except EOFError, KeyboardInterrupt:
        answer = ""
        print()
    if answer not in YES:
        ui.note("Nothing merged: branches and worktrees are kept, the next run takes them up.")
        return False
    return True


def _merge_clean_repos(
    code_dir: Path,
    clean: list[fleet.PreparedRepo],
    *,
    logs: Path | None,
    width: int,
    verbose: bool,
) -> int:
    by_root = {prepared.root: prepared for prepared in clean}
    if not verbose:
        print()
    _, _, merge_left = fleet.run_fleet(
        code_dir,
        [prepared.root for prepared in clean],
        lambda root: fleet.merge_prepared(by_root[root]),
        verbose=verbose,
        logs=logs,
        suffix="-merge",
    )
    return merge_left
