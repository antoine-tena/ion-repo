"""`ion repo worktree` without a branch: every worktree and what can be done with it
(ion-repo#T-439). Every "clean" comes from a real `git status`."""

from __future__ import annotations

import json
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from ion_score import ui

from ion_repo import cleanup
from ion_repo.dev import background
from ion_repo.fleet import _has_ref, integration_branch
from ion_repo.shell import KilnError, capture
from ion_repo.worktree import _main_tree, fetch_branch


@dataclass(frozen=True)
class Repo:
    """What every worktree of the repo is judged against."""

    main_tree: Path
    integration: str
    base: str
    has_origin: bool


@dataclass(frozen=True)
class Row:
    worktree: str
    branch: str | None
    ahead: int
    # None: `git status` could not say.
    uncommitted: int | None
    server: list[str]
    last_activity: float
    held: list[str]
    verdict: str


def load_repo(cwd: Path) -> Repo:
    """The repo of `cwd`, its integration branch fetched."""
    main_tree = _main_tree(cwd)
    integration = integration_branch(main_tree)
    has_origin = cleanup._has_origin(main_tree)
    if has_origin:
        try:
            fetch_branch(main_tree, integration)
        except KilnError:
            ui.error(f"fetch failed: compared to the last known origin/{integration}")
    remote = has_origin and _has_ref(main_tree, f"refs/remotes/origin/{integration}")
    base = f"origin/{integration}" if remote else integration
    return Repo(main_tree, integration, base, has_origin)


def uncommitted_files(tree: Path) -> list[str] | None:
    """The files a real `git status` names, None when it fails: unknown is never clean."""
    done = subprocess.run(
        ["git", "status", "--porcelain", "-z", "--untracked-files=all"],
        cwd=tree,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        return None
    files: list[str] = []
    entries = iter(done.stdout.split("\0"))
    for entry in entries:
        if entry:
            files.append(entry[3:])
            # A rename or a copy is followed by the name it had.
            if entry[0] in "RC":
                next(entries, None)
    return files


def conflicts(tree: Path, ours: str, theirs: str) -> list[str]:
    """The files that would conflict, found without touching any tree."""
    done = subprocess.run(
        ["git", "merge-tree", "--write-tree", "--name-only", "--no-messages", ours, theirs],
        cwd=tree,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode == 0:
        return []
    if done.returncode != 1:
        raise KilnError(f"git merge-tree failed: {done.stderr.strip()}")
    return done.stdout.splitlines()[1:]


def held_back(
    repo: Repo,
    entry: cleanup._WorktreeEntry,
    sessions: tuple[set[Path], set[str]],
    open_prs: set[str],
) -> list[str]:
    """Why a worktree is not to be removed, whatever its files say."""
    paths, branches = sessions
    resolved = entry.path.resolve()
    reasons = []
    if Path.cwd().resolve().is_relative_to(resolved):
        reasons.append("current")
    if entry.locked:
        reasons.append("locked")
    if any(path.is_relative_to(resolved) for path in paths) or entry.branch in branches:
        reasons.append("in use by a session")
    if entry.branch in open_prs:
        reasons.append("open pull request")
    return reasons


def linked_worktrees(repo: Repo) -> list[cleanup._WorktreeEntry]:
    return [
        entry
        for entry in cleanup._list_worktrees(repo.main_tree)
        if entry.path.resolve() != repo.main_tree.resolve()
        and not cleanup._is_ci_worktree(entry.path)
    ]


def list_worktrees(cwd: Path, *, as_json: bool = False) -> list[Row]:
    """One row per worktree: commits ahead, uncommitted files, server, last activity, verdict."""
    repo = load_repo(cwd)
    sessions = cleanup._active_sessions(repo.main_tree)
    open_prs = cleanup._open_pr_branches(repo.main_tree) if repo.has_origin else set()
    rows = [
        _row(repo, entry, held_back(repo, entry, sessions, open_prs))
        for entry in linked_worktrees(repo)
    ]
    if as_json:
        print(json.dumps([asdict(row) for row in rows], indent=2))
    else:
        _print_rows(repo, rows)
    return rows


def _row(repo: Repo, entry: cleanup._WorktreeEntry, held: list[str]) -> Row:
    present = entry.path.is_dir()
    files = uncommitted_files(entry.path) if present else None
    ahead = int(capture(["git", "rev-list", "--count", f"{repo.base}..{entry.head}"],
                        repo.main_tree))  # fmt: skip
    return Row(
        worktree=str(entry.path),
        branch=entry.branch,
        ahead=ahead,
        uncommitted=None if files is None else len(files),
        server=_servers(entry.path) if present else [],
        last_activity=_last_activity(entry.path, files or []) if present else 0.0,
        held=held,
        verdict=_verdict(repo, entry, ahead, files),
    )


def _verdict(repo: Repo, entry: cleanup._WorktreeEntry, ahead: int, files: list[str] | None) -> str:
    if not entry.path.is_dir():
        return "folder gone"
    if files is None:
        return "git status failed: not judged"
    if files:
        return "uncommitted work"
    if entry.branch is None:
        return "detached: no branch to merge"
    if ahead == 0:
        new = cleanup._is_just_created(entry.path)
        return "new, nothing committed" if new else "nothing to merge"
    if clashing := conflicts(repo.main_tree, repo.base, entry.head):
        return f"conflicts with {repo.integration}: {', '.join(clashing)}"
    return "ready to merge"


def _servers(tree: Path) -> list[str]:
    return [
        f"{label}:{record.get('port') or record['pid']}"
        for label, record in background.records(tree).items()
        if background.is_alive(record["pid"])
    ]


def _last_activity(tree: Path, files: list[str]) -> float:
    """The newest of the last commit or checkout and of the uncommitted files."""
    log = capture(["git", "rev-parse", "--path-format=absolute", "--git-path", "logs/HEAD"], tree)
    times = [0.0]
    for path in (Path(log), *(tree / name for name in files)):
        if path.exists():
            times.append(path.stat().st_mtime)
    return max(times)


def _age(moment: float) -> str:
    if not moment:
        return "-"
    minutes = int((time.time() - moment) // 60)
    if minutes < 60:
        return f"{minutes} min"
    if minutes < 48 * 60:
        return f"{minutes // 60} h"
    return f"{minutes // (24 * 60)} d"


def _print_rows(repo: Repo, rows: list[Row]) -> None:
    if not rows:
        ui.note("No worktree besides the main tree.")
        return
    header = ("branch", "ahead", "uncommitted", "server", "active", "verdict")
    table = [header] + [
        (
            row.branch or Path(row.worktree).name,
            str(row.ahead),
            "?" if row.uncommitted is None else str(row.uncommitted),
            ", ".join(row.server) or "-",
            _age(row.last_activity),
            "; ".join([row.verdict, *row.held]),
        )
        for row in rows
    ]
    widths = [max(len(line[column]) for line in table) for column in range(len(header) - 1)]
    for line in table:
        cells = [cell.ljust(width) for cell, width in zip(line, widths, strict=False)]
        print("  ".join([*cells, line[-1]]))
    print(f"Compared with {repo.base}. Merge: --merge BRANCH…, remove: --delete BRANCH…")
