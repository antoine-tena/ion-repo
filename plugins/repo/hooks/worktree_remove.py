#!/usr/bin/env python3
"""Claude Code `WorktreeRemove` hook: stops the worktree's dev servers and removes it, never by
force. Its branch goes too when git finds it merged (`git branch -d`).

git alone deletes: what it refuses (uncommitted work, the main tree, a locked worktree) stays, and
exit 1 says so.
"""

import contextlib
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

DEV_STATE_DIR = "ion-repo-dev"
KEPT_BRANCHES = {"main", "master", "develop", "trunk"}


def read(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def runs_in(pid: int, worktree: Path) -> bool:
    """A recorded pid may since be another process: its folder tells. Without /proc, trusted."""
    if not Path("/proc/self").exists():
        return True
    try:
        return Path(f"/proc/{pid}/cwd").resolve().is_relative_to(worktree)
    except OSError:
        return False


def stop_dev_servers(worktree: Path) -> None:
    git_dir = read(worktree, "rev-parse", "--path-format=absolute", "--git-dir")
    for record in Path(git_dir, DEV_STATE_DIR).glob("*.json") if git_dir else ():
        with contextlib.suppress(OSError, ValueError, TypeError, KeyError):
            pid = int(json.loads(record.read_text(encoding="utf-8"))["pid"])
            if pid > 1 and runs_in(pid, worktree):
                os.killpg(pid, signal.SIGTERM)


def remove(worktree: Path) -> bool:
    if not worktree.is_dir():
        return True
    worktree = worktree.resolve()
    common = read(worktree, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if read(worktree, "rev-parse", "--show-toplevel") != str(worktree) or not common:
        return False
    if read(worktree, "status", "--porcelain"):
        return False
    branch = read(worktree, "branch", "--show-current")
    stop_dev_servers(worktree)
    subprocess.run(
        ["git", f"--git-dir={common}", "worktree", "remove", str(worktree)],
        stdout=sys.stderr,
        check=False,
    )
    if worktree.exists():
        return False
    if branch and branch not in KEPT_BRANCHES:
        subprocess.run(
            ["git", f"--git-dir={common}", "branch", "-q", "-d", branch],
            capture_output=True,
            check=False,
        )
    return True


def main() -> None:
    path = str(json.load(sys.stdin).get("worktree_path") or "")
    if path and not remove(Path(path)):
        sys.exit(f"worktree kept (uncommitted work, locked, or not a worktree): {path}")


if __name__ == "__main__":
    main()
