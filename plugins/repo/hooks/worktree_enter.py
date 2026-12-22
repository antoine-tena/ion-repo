#!/usr/bin/env python3
"""PreToolUse (EnterWorktree): a worktree another live session works in is refused, and a worktree
of its own from that branch proposed instead (ion-repo#T-441).

Never blocking by accident: whatever cannot be read lets the call through.
"""

import json
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_io
import others

WORKTREES_DIR = Path(".claude") / "worktrees"


def target_of(payload: dict[str, object], root: Path) -> Path | None:
    """The worktree the call enters, when it exists already."""
    given = payload.get("tool_input")
    given = given if isinstance(given, dict) else {}
    if path := given.get("path"):
        target = Path(str(payload.get("cwd") or ".")) / str(path)
    elif name := given.get("name"):
        target = root / WORKTREES_DIR / str(name).replace("/", "-")
    else:
        return None
    return target.resolve() if target.is_dir() else None


def _branch(tree: Path) -> str:
    found = subprocess.run(
        ["git", "-C", str(tree), "branch", "--show-current"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return found.stdout.strip()


def _free_name(root: Path, branch: str) -> tuple[str, Path]:
    """A branch and a worktree folder after `branch` that do not exist yet."""
    number = 2
    while True:
        name = f"{branch}-{number}"
        folder = root / WORKTREES_DIR / name.replace("/", "-")
        ref = ["git", "-C", str(root), "show-ref", "--verify", "-q", f"refs/heads/{name}"]
        if not folder.exists() and subprocess.run(ref, timeout=5, check=False).returncode:
            return name, folder
        number += 1


def refusal(payload: dict[str, object]) -> str:
    """Why this worktree is not entered; empty when nobody else works in it."""
    root = others.main_tree(str(payload.get("cwd") or "."))
    if root is None:
        return ""
    target = target_of(payload, root)
    if target is None:
        return ""
    lines = others.working_in(root, target, str(payload.get("session_id") or ""))
    if not lines:
        return ""
    reason = (
        f"ion-repo [WORKTREE-BUSY]: another session is working in {target} right now:\n"
        f"{lines}\nDo not enter nor edit it. Tell the user in one line, naming that session."
    )
    branch = _branch(target)
    if not branch:
        return reason
    name, folder = _free_name(root, branch)
    command = shlex.join(["git", "worktree", "add", str(folder), "-b", name, branch])
    return (
        f"{reason} Then work in your own worktree from that branch: `{command}`, and enter "
        f"{folder} (its uncommitted files stay with the other session)."
    )


def main() -> None:
    try:
        payload = json.load(sys.stdin)
        reason = refusal(payload)
    except Exception:
        return
    if reason:
        agent_io.refuse(agent_io.parse(payload), reason)


if __name__ == "__main__":
    main()
