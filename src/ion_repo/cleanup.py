"""`ion repo cleanup`: classify and safely remove merged worktrees and branches (ion-repo#T-370)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal, TypedDict, overload

from ion_score import ui

from ion_repo.fleet import PREFERRED_INTEGRATION_BRANCH, _has_ref, integration_branch
from ion_repo.shell import KilnError, capture, run

CLAUDE_DIR = Path.home() / ".claude"
# A worktree made since then and not committed to yet: someone is about to work there.
NEW_SECONDS = 24 * 3600
TAIL_BYTES = 256 * 1024
UNDO_FILENAME = "ion-repo-cleanup-undo.json"
CI_CACHE_DIRS = (
    Path.home() / ".cache" / "ion-repo" / "ci",
    Path.home() / ".cache" / "kiln" / "ci",
)
# Merged back into the integration branch before they are out: done only once in production.
RELEASE_PREFIXES = ("release/", "hotfix/")
BASE_BRANCHES = frozenset({"main", "master", PREFERRED_INTEGRATION_BRANCH})

Status = Literal["safe", "review", "protected"]
Kind = Literal["worktree", "branch"]


@dataclass(frozen=True)
class _WorktreeEntry:
    path: Path
    head: str
    branch: str | None
    locked: bool


class ItemReport(TypedDict):
    """A `CleanupItem` as the JSON report holds it."""

    kind: Kind
    path: str | None
    branch: str | None
    head: str
    status: Status
    reasons: list[str]
    bytes: int
    last_commit: str
    removed: bool


class Report(TypedDict):
    """What a cleanup did or would do."""

    integration: str
    dry_run: bool
    items: list[ItemReport]
    removed: list[ItemReport]
    freed_bytes: int
    undo_available: bool


class UndoReport(TypedDict):
    """What `--undo` put back: the records of the last cleanup."""

    restored: list[dict[str, str | None]]


@dataclass(frozen=True)
class CleanupItem:
    """One classified worktree or standalone local branch."""

    kind: Kind
    path: str | None
    branch: str | None
    head: str
    status: Status
    reasons: list[str]
    bytes: int
    last_commit: str
    removed: bool = False

    def to_dict(self) -> ItemReport:
        return ItemReport(
            kind=self.kind,
            path=self.path,
            branch=self.branch,
            head=self.head,
            status=self.status,
            reasons=list(self.reasons),
            bytes=self.bytes,
            last_commit=self.last_commit,
            removed=self.removed,
        )


@overload
def cleanup(
    root: Path, *, dry_run: bool = False, undo: Literal[False] = False, as_json: bool = False
) -> Report: ...
@overload
def cleanup(
    root: Path, *, dry_run: bool = False, undo: Literal[True], as_json: bool = False
) -> UndoReport: ...
@overload
def cleanup(
    root: Path, *, dry_run: bool = False, undo: bool, as_json: bool = False
) -> Report | UndoReport: ...
def cleanup(
    root: Path,
    *,
    dry_run: bool = False,
    undo: bool = False,
    as_json: bool = False,
) -> Report | UndoReport:
    """Classify worktrees and local branches, remove `safe` ones (unless `dry_run`), or restore
    the last cleanup with `undo`."""
    main_tree = _main_tree(root)
    if undo:
        return _undo_cleanup(main_tree, as_json=as_json)

    has_origin = _has_origin(main_tree)
    if has_origin and not dry_run:
        subprocess.run(
            ["git", "fetch", "-q", "--prune", "origin"],
            cwd=main_tree,
            capture_output=True,
            check=False,
        )
    if not dry_run:
        subprocess.run(
            ["git", "worktree", "prune"],
            cwd=main_tree,
            capture_output=True,
            check=False,
        )

    integration = integration_branch(main_tree)
    integration_ref = (
        f"origin/{integration}"
        if has_origin and _has_ref(main_tree, f"refs/remotes/origin/{integration}")
        else integration
    )

    items = _classify_all(
        root.resolve(),
        main_tree,
        integration=integration,
        integration_ref=integration_ref,
        has_origin=has_origin,
    )

    removed_records: list[dict[str, str | None]] = []
    updated_items: list[CleanupItem] = []
    if not dry_run:
        for item in items:
            if item.status == "safe" and _remove_item(main_tree, item, integration_ref):
                removed_records.append(
                    {
                        "kind": item.kind,
                        "path": item.path,
                        "branch": item.branch,
                        "head": item.head,
                    }
                )
                updated_items.append(replace(item, removed=True))
            else:
                updated_items.append(item)
        if removed_records:
            _save_undo(main_tree, removed_records)
    else:
        updated_items = items

    freed_bytes = sum(item.bytes for item in updated_items if item.removed)
    undo_available = _undo_file(main_tree).is_file()
    report: Report = {
        "integration": integration,
        "dry_run": dry_run,
        "items": [item.to_dict() for item in updated_items],
        "removed": [item.to_dict() for item in updated_items if item.removed],
        "freed_bytes": freed_bytes,
        "undo_available": undo_available,
    }
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        _print_report(updated_items, dry_run=dry_run, freed_bytes=freed_bytes)
    return report


def _classify_all(
    current_tree: Path,
    main_tree: Path,
    *,
    integration: str,
    integration_ref: str,
    has_origin: bool,
) -> list[CleanupItem]:
    worktrees = _list_worktrees(main_tree)
    open_prs = _open_pr_branches(main_tree) if has_origin else set()
    active_paths, active_branches = _active_sessions(main_tree)
    main_branch = _current_branch(main_tree)
    current_branch = _current_branch(current_tree)
    protected_branches = BASE_BRANCHES | {integration}

    attached_branches: set[str] = set()
    items: list[CleanupItem] = []

    for wt in worktrees:
        if wt.branch:
            attached_branches.add(wt.branch)
        if wt.path.resolve() == main_tree.resolve():
            continue
        items.append(
            _classify_worktree(
                wt,
                current_tree=current_tree,
                main_tree=main_tree,
                integration_ref=integration_ref,
                has_origin=has_origin,
                open_prs=open_prs,
                active_paths=active_paths,
                active_branches=active_branches,
            )
        )

    for branch, head in _local_branches(main_tree):
        if branch in attached_branches or branch in protected_branches:
            continue
        items.append(
            _classify_branch(
                branch,
                head,
                main_tree=main_tree,
                integration_ref=integration_ref,
                has_origin=has_origin,
                current_branches={b for b in (main_branch, current_branch) if b},
                open_prs=open_prs,
                active_branches=active_branches,
            )
        )
    return items


def _classify_worktree(
    wt: _WorktreeEntry,
    *,
    current_tree: Path,
    main_tree: Path,
    integration_ref: str,
    has_origin: bool,
    open_prs: set[str],
    active_paths: set[Path],
    active_branches: set[str],
) -> CleanupItem:
    size_bytes = _dir_size(wt.path)
    last_commit = _last_commit(main_tree, wt.head)

    if _is_ci_worktree(wt.path):
        ci_status, ci_reasons = _classify_ci_worktree(wt.path)
        return CleanupItem(
            kind="worktree",
            path=str(wt.path),
            branch=wt.branch,
            head=wt.head,
            status=ci_status,
            reasons=ci_reasons,
            bytes=size_bytes,
            last_commit=last_commit,
        )

    resolved = wt.path.resolve()
    reasons = []
    if current_tree.is_relative_to(resolved):
        reasons.append("current")
    if wt.locked:
        reasons.append("locked")
    if _is_just_created(wt.path):
        reasons.append("just created")
    if wt.path.is_dir() and _is_dirty(wt.path):
        reasons.append("dirty")
    if any(p.is_relative_to(resolved) for p in active_paths) or (
        wt.branch is not None and wt.branch in active_branches
    ):
        reasons.append("in use by session")
    if wt.branch is not None and wt.branch in open_prs:
        reasons.append("open pull request")

    if wt.branch is not None:
        if _has_unpushed_commits(main_tree, wt.branch, integration_ref, has_origin):
            reasons.append("unpushed")
        merged = _is_done(main_tree, wt.branch, integration_ref)
    else:
        merged = _is_ancestor(main_tree, wt.head, integration_ref)
        if not merged:
            reasons.append("unpushed")

    if reasons:
        status: Status = "protected"
    elif merged:
        status = "safe"
        reasons = ["merged", "clean", "pushed"]
    else:
        status = "review"
        reasons = ["not merged"]

    return CleanupItem(
        kind="worktree",
        path=str(wt.path),
        branch=wt.branch,
        head=wt.head,
        status=status,
        reasons=reasons,
        bytes=size_bytes,
        last_commit=last_commit,
    )


def _classify_branch(
    branch: str,
    head: str,
    *,
    main_tree: Path,
    integration_ref: str,
    has_origin: bool,
    current_branches: set[str],
    open_prs: set[str],
    active_branches: set[str],
) -> CleanupItem:
    reasons: list[str] = []
    if branch in current_branches:
        reasons.append("current")
    if branch in active_branches:
        reasons.append("in use by session")
    if branch in open_prs:
        reasons.append("open pull request")
    if _has_unpushed_commits(main_tree, branch, integration_ref, has_origin):
        reasons.append("unpushed")

    merged = _is_done(main_tree, branch, integration_ref)
    if reasons:
        status: Status = "protected"
    elif merged:
        status = "safe"
        reasons = ["merged", "pushed"]
    else:
        status = "review"
        reasons = ["not merged"]

    return CleanupItem(
        kind="branch",
        path=None,
        branch=branch,
        head=head,
        status=status,
        reasons=reasons,
        bytes=0,
        last_commit=_last_commit(main_tree, head),
    )


def _is_done(main_tree: Path, branch: str, integration_ref: str) -> bool:
    """Merged into the integration branch, and for a release into the production branch too."""
    if not _is_ancestor(main_tree, branch, integration_ref):
        return False
    if not branch.startswith(RELEASE_PREFIXES):
        return True
    production = ("origin/main", "origin/master", "main", "master")
    return any(_is_ancestor(main_tree, branch, ref) for ref in production)


def _is_just_created(wt_path: Path) -> bool:
    """Nothing but its creation in its HEAD's log, a day old at most: merged by nature, yet not
    finished."""
    log = capture(
        ["git", "rev-parse", "--path-format=absolute", "--git-path", "logs/HEAD"], wt_path
    )
    try:
        lines = Path(log).read_text(encoding="utf-8", errors="replace").splitlines()
        return len(lines) <= 2 and time.time() - Path(log).stat().st_mtime < NEW_SECONDS
    except OSError:
        return False


def _is_ci_worktree(path: Path) -> bool:
    resolved = path.resolve()
    return any(resolved.is_relative_to(cache.resolve()) for cache in CI_CACHE_DIRS)


def _classify_ci_worktree(path: Path) -> tuple[Status, list[str]]:
    pid_file = path.with_name(f"{path.name}.pid")
    if not pid_file.is_file():
        return "review", ["ci kept (--keep)"]
    try:
        pid = int(pid_file.read_text(encoding="utf-8").strip())
    except OSError, ValueError:
        return "safe", ["interrupted ci"]
    if _pid_alive(pid):
        return "protected", ["ci running"]
    return "safe", ["interrupted ci"]


def _remove_item(main_tree: Path, item: CleanupItem, integration_ref: str) -> bool:
    if item.kind == "worktree" and item.path:
        wt_path = Path(item.path)
        if _is_ci_worktree(wt_path):
            if wt_path.exists():
                shutil.rmtree(wt_path, ignore_errors=True)
            pid_file = wt_path.with_name(f"{wt_path.name}.pid")
            pid_file.unlink(missing_ok=True)
            subprocess.run(
                ["git", "worktree", "prune"],
                cwd=main_tree,
                capture_output=True,
                check=False,
            )
            return True
        removed = subprocess.run(
            ["git", "worktree", "remove", item.path],
            cwd=main_tree,
            capture_output=True,
            text=True,
            check=False,
        )
        if removed.returncode != 0:
            return False
        if item.branch and item.branch not in BASE_BRANCHES:
            _delete_merged_branch(main_tree, item.branch, item.head, integration_ref)
        return True

    if item.kind == "branch" and item.branch:
        return _delete_merged_branch(main_tree, item.branch, item.head, integration_ref)
    return False


def _delete_merged_branch(main_tree: Path, branch: str, head: str, integration_ref: str) -> bool:
    deleted = subprocess.run(
        ["git", "branch", "-d", branch],
        cwd=main_tree,
        capture_output=True,
        text=True,
        check=False,
    )
    if deleted.returncode == 0:
        return True
    # Local integration branch may be behind origin/<integration>: only force-delete if proven
    # merged into `integration_ref`.
    if _is_ancestor(main_tree, head, integration_ref):
        forced = subprocess.run(
            ["git", "branch", "-D", branch],
            cwd=main_tree,
            capture_output=True,
            text=True,
            check=False,
        )
        return forced.returncode == 0
    return False


def _undo_cleanup(main_tree: Path, *, as_json: bool) -> UndoReport:
    undo_path = _undo_file(main_tree)
    if not undo_path.is_file():
        raise KilnError("nothing to undo: no previous cleanup recorded")
    try:
        records = json.loads(undo_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise KilnError(f"cannot read undo record: {error}") from error
    if not isinstance(records, list) or not records:
        raise KilnError("nothing to undo: previous cleanup record is empty")

    restored: list[dict[str, str | None]] = []
    for record in records:
        kind = record.get("kind")
        path_str = record.get("path")
        branch = record.get("branch")
        head = record.get("head")
        if not head:
            continue
        if kind == "branch" and branch:
            if not _has_ref(main_tree, f"refs/heads/{branch}"):
                run(["git", "branch", branch, head], main_tree)
            restored.append(record)
        elif kind == "worktree" and path_str:
            wt_path = Path(path_str)
            if not wt_path.exists():
                if branch:
                    if _has_ref(main_tree, f"refs/heads/{branch}"):
                        run(
                            ["git", "worktree", "add", "-q", "--no-track", path_str, branch],
                            main_tree,
                        )
                    else:
                        run(
                            [
                                "git",
                                "worktree",
                                "add",
                                "-q",
                                "--no-track",
                                path_str,
                                "-b",
                                branch,
                                head,
                            ],
                            main_tree,
                        )
                else:
                    run(["git", "worktree", "add", "-q", "--detach", path_str, head], main_tree)
            restored.append(record)

    undo_path.unlink(missing_ok=True)
    result: UndoReport = {"restored": restored}
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        ui.success(f"Restored {len(restored)} item(s) from the last cleanup.")
        for entry in restored:
            label = entry.get("path") or entry.get("branch")
            ui.note(f"  {entry['kind']}: {label}")
    return result


def _save_undo(main_tree: Path, records: list[dict[str, str | None]]) -> None:
    _undo_file(main_tree).write_text(json.dumps(records, indent=2), encoding="utf-8")


def _undo_file(main_tree: Path) -> Path:
    common = capture(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], main_tree)
    return Path(common) / UNDO_FILENAME


def _main_tree(cwd: Path) -> Path:
    completed = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0 or not completed.stdout.strip():
        raise KilnError("not a git repository")
    return Path(completed.stdout.strip()).parent


def _has_origin(main_tree: Path) -> bool:
    return (
        subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=main_tree,
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )


def _list_worktrees(main_tree: Path) -> list[_WorktreeEntry]:
    completed = subprocess.run(
        ["git", "worktree", "list", "--porcelain"],
        cwd=main_tree,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        return []
    entries: list[_WorktreeEntry] = []
    for block in completed.stdout.strip().split("\n\n"):
        if not block.strip():
            continue
        path: Path | None = None
        head = ""
        branch: str | None = None
        locked = False
        for line in block.splitlines():
            if line.startswith("worktree "):
                path = Path(line.removeprefix("worktree "))
            elif line.startswith("HEAD "):
                head = line.removeprefix("HEAD ")
            elif line.startswith("branch "):
                branch = line.removeprefix("branch ").removeprefix("refs/heads/")
            elif line == "locked" or line.startswith("locked "):
                locked = True
        if path is not None:
            entries.append(_WorktreeEntry(path=path, head=head, branch=branch, locked=locked))
    return entries


def _local_branches(main_tree: Path) -> list[tuple[str, str]]:
    completed = subprocess.run(
        ["git", "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads"],
        cwd=main_tree,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        return []
    branches: list[tuple[str, str]] = []
    for line in completed.stdout.splitlines():
        parts = line.split(" ", 1)
        if len(parts) == 2:
            branches.append((parts[0], parts[1]))
    return branches


def _current_branch(tree: Path) -> str | None:
    completed = subprocess.run(
        ["git", "symbolic-ref", "--short", "HEAD"],
        cwd=tree,
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.stdout.strip() if completed.returncode == 0 else None


def _is_dirty(wt_path: Path) -> bool:
    """Also when git cannot say: nothing is called clean without a real `git status`."""
    completed = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=wt_path,
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.returncode != 0 or bool(completed.stdout.strip())


def _is_ancestor(main_tree: Path, commit: str, target: str) -> bool:
    if not commit or not target:
        return False
    return (
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", commit, target],
            cwd=main_tree,
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )


def _has_unpushed_commits(
    main_tree: Path, branch: str, integration_ref: str, has_origin: bool
) -> bool:
    if (
        has_origin
        and _has_ref(main_tree, f"refs/remotes/{integration_ref}")
        and _is_ancestor(main_tree, branch, integration_ref)
    ):
        return False

    remote_ref = _upstream_ref(main_tree, branch)
    if remote_ref is None and has_origin and _has_ref(main_tree, f"refs/remotes/origin/{branch}"):
        remote_ref = f"origin/{branch}"

    if remote_ref is not None:
        count = subprocess.run(
            ["git", "rev-list", "--count", f"{remote_ref}..{branch}"],
            cwd=main_tree,
            capture_output=True,
            text=True,
            check=False,
        )
        return count.returncode == 0 and int(count.stdout.strip() or "0") > 0

    if has_origin:
        return True
    return not _is_ancestor(main_tree, branch, integration_ref)


def _upstream_ref(main_tree: Path, branch: str) -> str | None:
    completed = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", f"{branch}@{{upstream}}"],
        cwd=main_tree,
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.stdout.strip() if completed.returncode == 0 else None


def _last_commit(main_tree: Path, ref: str) -> str:
    if not ref:
        return ""
    completed = subprocess.run(
        ["git", "log", "-1", "--format=%cs %s", ref],
        cwd=main_tree,
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.stdout.strip() if completed.returncode == 0 else ""


def _open_pr_branches(main_tree: Path) -> set[str]:
    if shutil.which("gh") is None:
        return set()
    try:
        completed = subprocess.run(
            ["gh", "pr", "list", "--state", "open", "--json", "headRefName", "--limit", "100"],
            cwd=main_tree,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except subprocess.TimeoutExpired, OSError:
        return set()
    if completed.returncode != 0:
        return set()
    try:
        data = json.loads(completed.stdout)
    except ValueError:
        return set()
    if not isinstance(data, list):
        return set()
    return {
        item["headRefName"]
        for item in data
        if isinstance(item, dict) and isinstance(item.get("headRefName"), str)
    }


def _claude_dirs() -> list[Path]:
    """`~/.claude`, then those of the machine's other accounts (`CLAUDE_CONFIG_DIR=~/.claude-…`)."""
    others = sorted(CLAUDE_DIR.parent.glob(f"{CLAUDE_DIR.name}-*"))
    return [CLAUDE_DIR, *(folder for folder in others if (folder / "sessions").is_dir())]


def _active_sessions(main_tree: Path) -> tuple[set[Path], set[str]]:
    """The folders and branches of the Claude Code sessions still open, however long since their
    last turn, but for the one running this."""
    current_session = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    running: set[str] = set()
    for record in (path for folder in _claude_dirs() for path in folder.glob("sessions/*.json")):
        try:
            session_id = json.loads(record.read_text(encoding="utf-8"))["sessionId"]
            pid = int(record.stem)
        except OSError, ValueError, KeyError, TypeError:
            continue
        if _pid_alive(pid):
            running.add(session_id)

    latest: dict[str, tuple[float, Path, str]] = {}
    root_resolved = main_tree.resolve()
    for transcript in (
        path for folder in _claude_dirs() for path in folder.glob("projects/*/*.jsonl")
    ):
        name = transcript.stem
        if name == current_session or name not in running:
            continue
        try:
            mtime = transcript.stat().st_mtime
            if mtime <= latest.get(name, (0.0, Path(), ""))[0]:
                continue
            place = _last_place(transcript)
        except OSError:
            continue
        if place:
            cwd_path = Path(place[0]).resolve()
            if cwd_path.is_relative_to(root_resolved):
                latest[name] = (mtime, cwd_path, place[1])

    paths = {cwd_path for _, cwd_path, _ in latest.values()}
    branches = {branch for _, _, branch in latest.values() if branch}
    return paths, branches


def _last_place(transcript: Path) -> tuple[str, str] | None:
    with transcript.open("rb") as file:
        file.seek(max(file.seek(0, os.SEEK_END) - TAIL_BYTES, 0))
        tail = file.read().decode("utf-8", errors="replace")
    for line in reversed(tail.splitlines()):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("cwd"):
            return entry["cwd"], entry.get("gitBranch") or ""
    return None


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _dir_size(path: Path) -> int:
    if not path.is_dir():
        return 0
    total = 0
    for dirpath, _, filenames in os.walk(path, followlinks=False):
        for name in filenames:
            try:
                total += os.lstat(Path(dirpath) / name).st_size
            except OSError:
                continue
    return total


def format_bytes(size: int) -> str:
    """Human-readable disk size."""
    if size < 1024:
        return f"{size} B"
    value = float(size)
    for unit in ("KB", "MB", "GB", "TB"):
        value /= 1024.0
        if value < 1024.0 or unit == "TB":
            return f"{value:.1f} {unit}"
    return f"{size} B"


def _print_report(items: list[CleanupItem], *, dry_run: bool, freed_bytes: int) -> None:
    if not items:
        ui.note("No worktrees or leftover branches to clean up.")
        return
    for item in items:
        label = item.path or item.branch or item.head[:8]
        branch_note = f" ({item.branch})" if item.path and item.branch else ""
        size_note = f" [{format_bytes(item.bytes)}]" if item.bytes else ""
        reasons = ", ".join(item.reasons)
        action = "removed" if item.removed else item.status
        ui.note(f"  {action:9} {label}{branch_note}{size_note} — {reasons}")
    if dry_run:
        safe_bytes = sum(item.bytes for item in items if item.status == "safe")
        safe_count = sum(1 for item in items if item.status == "safe")
        ui.step(f"Dry run: {safe_count} safe to remove ({format_bytes(safe_bytes)}).")
    else:
        removed_count = sum(1 for item in items if item.removed)
        if removed_count:
            ui.success(
                f"Removed {removed_count} safe item(s), freed {format_bytes(freed_bytes)}. "
                "Undo: ion repo cleanup --undo"
            )
        else:
            ui.note("Nothing safe to remove.")
