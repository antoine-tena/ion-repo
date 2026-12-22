"""`ion repo worktree`: create a work branch in a ready-to-use git worktree (ion-repo#T-467)."""

import subprocess
import time
from importlib import resources
from pathlib import Path

from ion_repo import pause
from ion_repo.fleet import WORKTREES_DIR, _has_ref, integration_branch
from ion_repo.shell import KilnError, run

PREPARE_SCRIPT_REL = Path("plugins") / "repo" / "scripts" / "prepare-worktree.sh"
# Sessions starting worktrees at once fetch at once, and git refuses the loser of the ref update.
FETCH_TRIES = 5
FETCH_PAUSE_SECONDS = 0.3


def create_worktree(cwd: Path, branch: str) -> Path:
    """Create `.claude/worktrees/<name>` on `branch` (no tracking), prepare it, run any
    repo-specific `.claude/worktree-setup.sh`, and print its path."""
    if not branch or branch.startswith("-"):
        raise KilnError(f"invalid branch name: {branch!r}")
    main_tree = _main_tree(cwd)
    worktree = main_tree / WORKTREES_DIR / branch.replace("/", "-")
    if worktree.exists():
        raise KilnError(f"worktree already exists: {worktree}")

    base_ref = _prepare_base_ref(main_tree)
    _ensure_worktrees_ignored(main_tree)

    if _has_ref(main_tree, f"refs/heads/{branch}"):
        run(["git", "worktree", "add", "-q", str(worktree), branch], main_tree)
    else:
        run(
            ["git", "worktree", "add", "-q", "--no-track", str(worktree), "-b", branch, base_ref],
            main_tree,
        )

    run(["bash", str(_prepare_script()), str(worktree)], worktree)
    setup_script = worktree / ".claude" / "worktree-setup.sh"
    if not setup_script.is_file():
        setup_script = main_tree / ".claude" / "worktree-setup.sh"
    if setup_script.is_file():
        run(["bash", str(setup_script), str(worktree)], worktree)

    if name := pause.branch_session_name(branch):
        pause.auto_name(worktree, name, branch=branch)

    print(worktree)
    return worktree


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


def _prepare_base_ref(main_tree: Path) -> str:
    integration = integration_branch(main_tree)
    has_origin = (
        subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=main_tree,
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )
    if has_origin:
        fetch_branch(main_tree, integration)
        if _has_ref(main_tree, f"refs/remotes/origin/{integration}"):
            return f"origin/{integration}"
    if _has_ref(main_tree, f"refs/heads/{integration}"):
        return integration
    return "HEAD"


def fetch_branch(main_tree: Path, branch: str) -> None:
    """`git fetch origin <branch>`, again when another one updated the ref at the same time."""
    command = ["git", "fetch", "-q", "origin", branch]
    for attempt in range(1, FETCH_TRIES):
        done = subprocess.run(command, cwd=main_tree, capture_output=True, check=False)
        if done.returncode == 0:
            return
        time.sleep(FETCH_PAUSE_SECONDS * attempt)
    run(command, main_tree)


def _ensure_worktrees_ignored(main_tree: Path) -> None:
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", str(WORKTREES_DIR / "x")],
        cwd=main_tree,
        check=False,
    )
    if ignored.returncode != 0:
        exclude_file = main_tree / ".git" / "info" / "exclude"
        exclude_file.parent.mkdir(parents=True, exist_ok=True)
        with exclude_file.open("a", encoding="utf-8") as exclude:
            exclude.write(f"\n{WORKTREES_DIR.as_posix()}/\n")


def _prepare_script() -> Path:
    in_repo = Path(__file__).resolve().parents[2] / PREPARE_SCRIPT_REL
    if in_repo.is_file():
        return in_repo
    return Path(str(resources.files("ion_repo") / "scripts" / "prepare-worktree.sh"))
