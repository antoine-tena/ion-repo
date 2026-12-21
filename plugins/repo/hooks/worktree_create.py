#!/usr/bin/env python3
"""Claude Code `WorktreeCreate` hook: create `.claude/worktrees/<name>` and prepare it."""

import json
import subprocess
import sys
from pathlib import Path

WORKTREES_DIR = Path(".claude") / "worktrees"


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=sys.stderr,
        stderr=sys.stderr,
        text=True,
        check=check,
    )


def _git_capture(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _has_ref(cwd: Path, ref: str) -> bool:
    return _git_capture(cwd, "rev-parse", "--verify", "-q", ref).returncode == 0


def _main_tree(cwd: Path) -> Path:
    found = _git_capture(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if found.returncode != 0 or not found.stdout.strip():
        raise RuntimeError(f"not a git repository: {cwd}")
    return Path(found.stdout.strip()).parent


def _integration_branch(main_tree: Path) -> str:
    if _has_ref(main_tree, "refs/remotes/origin/develop"):
        return "develop"
    head = _git_capture(main_tree, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if head.returncode == 0 and head.stdout.strip():
        return head.stdout.strip().removeprefix("origin/")
    if _has_ref(main_tree, "refs/heads/develop"):
        return "develop"
    return "main"


def _prepare_base_ref(main_tree: Path) -> str:
    integration = _integration_branch(main_tree)
    if _git_capture(main_tree, "remote", "get-url", "origin").returncode == 0:
        _git(main_tree, "fetch", "-q", "origin", integration, check=False)
        if _has_ref(main_tree, f"refs/remotes/origin/{integration}"):
            return f"origin/{integration}"
    if _has_ref(main_tree, f"refs/heads/{integration}"):
        return integration
    return "HEAD"


def _ensure_worktrees_ignored(main_tree: Path) -> None:
    if _git_capture(main_tree, "check-ignore", "-q", str(WORKTREES_DIR / "x")).returncode != 0:
        exclude = main_tree / ".git" / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("a", encoding="utf-8") as handle:
            handle.write(f"\n{WORKTREES_DIR.as_posix()}/\n")


def _run_step(cmd: list[str], cwd: Path) -> None:
    subprocess.run(cmd, cwd=cwd, stdout=sys.stderr, stderr=sys.stderr, check=True)


def create(cwd: Path, name: str) -> Path:
    if not name or name.startswith("-"):
        raise RuntimeError(f"invalid worktree name: {name!r}")
    main_tree = _main_tree(cwd)
    worktree = main_tree / WORKTREES_DIR / name.replace("/", "-")
    if worktree.exists():
        raise RuntimeError(f"worktree already exists: {worktree}")

    base_ref = _prepare_base_ref(main_tree)
    _ensure_worktrees_ignored(main_tree)

    if _has_ref(main_tree, f"refs/heads/{name}"):
        _git(main_tree, "worktree", "add", "-q", "--no-track", str(worktree), name)
    else:
        _git(main_tree, "worktree", "add", "-q", "--no-track", str(worktree), "-b", name, base_ref)

    prepare_script = Path(__file__).resolve().parent.parent / "scripts" / "prepare-worktree.sh"
    _run_step(["bash", str(prepare_script), str(worktree)], worktree)

    setup_script = worktree / ".claude" / "worktree-setup.sh"
    if not setup_script.is_file():
        setup_script = main_tree / ".claude" / "worktree-setup.sh"
    if setup_script.is_file():
        _run_step(["bash", str(setup_script), str(worktree)], worktree)

    return worktree


def main() -> None:
    payload = json.load(sys.stdin)
    cwd = Path(payload.get("cwd") or ".").resolve()
    name = str(payload.get("name") or "").strip()
    try:
        worktree = create(cwd, name)
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
    print(worktree)


if __name__ == "__main__":
    main()
