#!/usr/bin/env python3
"""Claude Code `WorktreeCreate` hook: creates `.claude/worktrees/<name>` the way `/repo:worktree`
does, for `claude --worktree`, `EnterWorktree` and isolated subagents (ion-repo#T-369).

It replaces Claude Code's own `git worktree add` in every repo, and its failure is the worktree's:
only git's refusal fails it. A worktree that exists is entered as it is, as Claude Code does; a
preparation that fails is said on stderr and leaves the worktree usable. The files a
`.worktreeinclude` names are copied, since Claude Code no longer does it; dependencies are
installed only in a repo ion-repo looks after, whose install scripts the person already runs.

The last line of stdout is the path, everything else goes to stderr.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

WORKTREES_DIR = Path(".claude") / "worktrees"
# A repo ion-repo looks after: generated, adopted, ion-repo itself.
FOLLOWED_BY = (".copier-answers.yml", "charter.toml", "src/ion_repo/versions.py")
FETCH_SECONDS = 20


def read(cwd: Path, *args: str) -> str | None:
    """What git answers, None when it refuses."""
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    return done.stdout.strip() if done.returncode == 0 else None


def main_tree_of(cwd: Path) -> Path:
    common = read(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common:
        raise RuntimeError(f"not a git repository: {cwd}")
    if Path(common).name == ".git":
        return Path(common).parent
    return Path(read(cwd, "rev-parse", "--show-toplevel") or cwd)  # a submodule


def base_ref(main_tree: Path) -> str:
    """The integration branch, as GitHub has it when it answers in time."""
    integration = "develop"
    if read(main_tree, "rev-parse", "-q", "--verify", "refs/remotes/origin/develop") is None:
        head = read(main_tree, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        if head:
            integration = head.removeprefix("origin/")
    if read(main_tree, "remote", "get-url", "origin") is not None:
        try:
            subprocess.run(
                ["git", "fetch", "-q", "origin", integration],
                cwd=main_tree,
                stdin=subprocess.DEVNULL,
                stdout=sys.stderr,
                timeout=FETCH_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            print("fetch too slow: starting from the last known commit", file=sys.stderr)
    for ref in (f"origin/{integration}", integration):
        if read(main_tree, "rev-parse", "-q", "--verify", f"{ref}^{{commit}}") is not None:
            return ref
    return "HEAD"


def ignore_worktrees(main_tree: Path) -> None:
    if read(main_tree, "check-ignore", str(WORKTREES_DIR / "x")) is None:
        common = read(main_tree, "rev-parse", "--path-format=absolute", "--git-common-dir")
        exclude = Path(common or main_tree / ".git") / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("a", encoding="utf-8") as file:
            file.write(f"\n{WORKTREES_DIR.as_posix()}/\n")


def copy_included(main_tree: Path, worktree: Path) -> None:
    """The ignored files `.worktreeinclude` names, in gitignore's syntax."""
    if not (main_tree / ".worktreeinclude").is_file():
        return
    listing = ("ls-files", "-z", "--others", "--ignored")
    named = read(main_tree, *listing, "--exclude-from=.worktreeinclude") or ""
    ignored = set((read(main_tree, *listing, "--exclude-standard") or "").split("\0"))
    for name in named.split("\0"):
        if name in ignored and name and not name.startswith(f"{WORKTREES_DIR.as_posix()}/"):
            (worktree / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(main_tree / name, worktree / name, follow_symlinks=False)


def prepare(main_tree: Path, worktree: Path) -> None:
    copy_included(main_tree, worktree)
    if not any((main_tree / name).is_file() for name in FOLLOWED_BY):
        return
    scripts = [Path(__file__).resolve().parent.parent / "scripts" / "prepare-worktree.sh"]
    setup = Path(".claude") / "worktree-setup.sh"
    scripts += [tree / setup for tree in (worktree, main_tree) if (tree / setup).is_file()][:1]
    for script in scripts:
        done = subprocess.run(
            ["bash", str(script), str(worktree)],
            cwd=worktree,
            stdin=subprocess.DEVNULL,
            stdout=sys.stderr,
            check=False,
        )
        if done.returncode != 0:
            print(f"{script.name} failed: the worktree is there, not ready", file=sys.stderr)


def create(cwd: Path, name: str) -> Path:
    if not name or name.startswith("-"):
        raise RuntimeError(f"invalid worktree name: {name!r}")
    main_tree = main_tree_of(cwd)
    worktree = main_tree / WORKTREES_DIR / name.replace("/", "-")
    if worktree.exists():
        if read(worktree, "rev-parse", "--show-toplevel") == str(worktree.resolve()):
            return worktree
        raise RuntimeError(f"not a worktree: {worktree}")
    ignore_worktrees(main_tree)
    add = ["git", "worktree", "add", "-q"]
    if read(main_tree, "rev-parse", "-q", "--verify", f"refs/heads/{name}") is not None:
        add += [str(worktree), name]
    else:
        add += ["--no-track", str(worktree), "-b", name, base_ref(main_tree)]
    if subprocess.run(add, cwd=main_tree, stdout=sys.stderr, check=False).returncode != 0:
        raise RuntimeError(f"git worktree add refused {name}")
    try:
        prepare(main_tree, worktree)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"the worktree is there, not ready: {error}", file=sys.stderr)
    return worktree


def main() -> None:
    payload = json.load(sys.stdin)
    try:
        worktree = create(Path(payload.get("cwd") or ".").resolve(), str(payload.get("name") or ""))
    except (RuntimeError, OSError) as error:
        sys.exit(str(error))
    print(worktree)


if __name__ == "__main__":
    main()
