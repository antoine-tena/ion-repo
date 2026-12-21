#!/usr/bin/env python3
"""Claude Code `WorktreeRemove` hook: stop any dev servers and remove the prepared worktree."""

import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

WORKTREES_DIR = Path(".claude") / "worktrees"
DEV_STATE_DIR = "ion-repo-dev"


def _git_capture(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _stop_dev_servers(git_dir: Path) -> None:
    state_dir = git_dir / DEV_STATE_DIR
    if not state_dir.is_dir():
        return
    for record_file in state_dir.glob("*.json"):
        with contextlib.suppress(OSError, ValueError):
            record = json.loads(record_file.read_text(encoding="utf-8"))
            pid = record.get("pid")
            if isinstance(pid, int) and pid > 0:
                with contextlib.suppress(OSError):
                    os.killpg(pid, signal.SIGTERM)


def _resolve_worktree(payload: dict[str, object]) -> tuple[Path | None, Path]:
    cwd = Path(str(payload.get("cwd") or ".")).resolve()
    raw_path = str(payload.get("worktree_path") or "").strip()
    if raw_path:
        return Path(raw_path), cwd
    name = str(payload.get("name") or "").strip()
    if not name:
        return None, cwd
    common = _git_capture(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if common.returncode != 0 or not common.stdout.strip():
        return None, cwd
    main_tree = Path(common.stdout.strip()).parent
    return main_tree / WORKTREES_DIR / name.replace("/", "-"), main_tree


def remove(worktree: Path, fallback_cwd: Path) -> None:
    if not worktree.exists():
        _git_capture(fallback_cwd, "worktree", "prune")
        return

    git_dir_res = _git_capture(worktree, "rev-parse", "--path-format=absolute", "--git-dir")
    common_res = _git_capture(worktree, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if git_dir_res.returncode == 0 and git_dir_res.stdout.strip():
        _stop_dev_servers(Path(git_dir_res.stdout.strip()))

    main_tree = (
        Path(common_res.stdout.strip()).parent
        if common_res.returncode == 0 and common_res.stdout.strip()
        else fallback_cwd
    )
    subprocess.run(
        ["git", "-C", str(main_tree), "worktree", "remove", "--force", str(worktree)],
        stdout=sys.stderr,
        stderr=sys.stderr,
        check=False,
    )
    if worktree.exists():
        shutil.rmtree(worktree, ignore_errors=True)
        _git_capture(main_tree, "worktree", "prune")


def main() -> None:
    payload = json.load(sys.stdin)
    worktree, cwd = _resolve_worktree(payload)
    if worktree is not None:
        remove(worktree, cwd)


if __name__ == "__main__":
    main()
