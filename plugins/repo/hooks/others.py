"""The other sessions working on this repo (ion-repo#T-384): told at a session's start, so two
sessions do
not build on each other's half-done work unknowingly.

The same facts guard a worktree entered mid-session (`worktree_enter.py`, ion-repo#T-441) and are
listed before a prompt is written (`/repo:prompt`, `python3 others.py`).

A session counts when it is still running (Claude Code's `~/.claude/sessions/<pid>.json`) and its
transcript (`~/.claude/projects/<launch folder>/<id>.jsonl`) was written in the last minutes with a
`cwd` in the repo or its worktrees, wherever it was launched from and whatever the account
(`~/.claude-*` beside `~/.claude`).
"""

import json
import os
import subprocess
import time
from pathlib import Path

import paused

CLAUDE_DIR = Path.home() / ".claude"
RECENT_SECONDS = 10 * 60
TAIL_BYTES = 256 * 1024


def claude_dirs() -> list[Path]:
    """`~/.claude`, then those of the machine's other accounts (`CLAUDE_CONFIG_DIR=~/.claude-…`)."""
    others = sorted(CLAUDE_DIR.parent.glob(f"{CLAUDE_DIR.name}-*"))
    return [CLAUDE_DIR, *(folder for folder in others if (folder / "sessions").is_dir())]


def context(cwd: str, current: str, now: float | None = None) -> str:
    """The instruction for Claude, empty when the session is alone on its repo."""
    root = main_tree(cwd)
    if root is None:
        return ""
    current_tree = _worktree_root(cwd)
    found = _working_on(root, current_tree, current, time.time() if now is None else now)
    if not found:
        return ""
    lines = "\n".join(_format_session(*one) for one in found)
    if any(same for _, _, same in found):
        return (
            f"ion-repo [OTHER-SESSION]: another session is in the same worktree of {root.name} "
            f"right now (risk of overwritten edits and mixed commits):\n{lines}\n"
            "Tell the user in one line, naming the session in the same worktree, and do not edit "
            "here: open your own worktree (/repo:worktree) first, and fetch before merging "
            "([FETCH-FIRST]). Stop and ask if your task needs this worktree or one of the "
            "branches listed above."
        )
    return (
        f"ion-repo [OTHER-SESSION]: another session is working on {root.name} right now:\n{lines}\n"
        "Tell the user in one line, then go on without asking: work in your own worktree "
        "(/repo:worktree), never in the main tree, and fetch before merging ([FETCH-FIRST]). "
        "Stop and ask only when your task needs one of the branches listed above."
    )


def working_in(root: Path, tree: Path, current: str, now: float | None = None) -> str:
    """The other sessions at work in the worktree `tree` of `root`, one line each; empty for
    none."""
    found = _working_on(root, tree, current, time.time() if now is None else now)
    return "\n".join(_format_session(branch, name, False) for branch, name, same in found if same)


def listing(cwd: str, current: str) -> str:
    """Every other session still open on the repo, however long since its last turn."""
    root = main_tree(cwd)
    if root is None:
        return "not a git repository"
    found = _working_on(root, None, current, time.time(), recent=float("inf"))
    lines = "\n".join(_format_session(*one) for one in found)
    return lines or f"no other session open on {root.name}"


def _format_session(branch: str, session_id: str, same_worktree: bool) -> str:
    names = (paused.session_name(session_id, claude_dir=folder) for folder in claude_dirs())
    label = next(filter(None, names), "")
    who = f"{label} ({session_id})" if label else session_id
    return f"- {branch or 'no branch'}, session {who}{' (same worktree)' if same_worktree else ''}"


def _git_path(cwd: str, flag: str) -> Path | None:
    found = subprocess.run(
        ["git", "-C", cwd, "rev-parse", "--path-format=absolute", flag],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return Path(found.stdout.strip()) if found.returncode == 0 else None


def main_tree(cwd: str) -> Path | None:
    """The main tree of the repo, also from one of its worktrees."""
    common = _git_path(cwd, "--git-common-dir")
    return common.parent if common is not None else None


def _worktree_root(cwd: str) -> Path | None:
    """The root of the worktree containing `cwd`."""
    return _git_path(cwd, "--show-toplevel")


def _session_worktree(place: Path, root: Path) -> Path | None:
    """The worktree root of another session's `cwd`."""
    if place.is_dir():
        wt = _worktree_root(str(place))
        if wt is not None:
            return wt
    worktrees_dir = root / ".claude" / "worktrees"
    if place.is_relative_to(worktrees_dir):
        rel = place.relative_to(worktrees_dir)
        if rel.parts:
            return worktrees_dir / rel.parts[0]
    if place.is_relative_to(root):
        return root
    return None


def _working_on(
    root: Path,
    current_tree: Path | None,
    current: str,
    now: float,
    recent: float = RECENT_SECONDS,
) -> list[tuple[str, str, bool]]:
    running = _running_sessions()
    found: dict[str, tuple[float, str, bool]] = {}
    transcripts = (
        path for folder in claude_dirs() for path in (folder / "projects").glob("*/*.jsonl")
    )
    for transcript in transcripts:
        name = transcript.stem
        if name == current or name not in running:
            continue
        try:
            written = transcript.stat().st_mtime
            if now - written > recent or written <= found.get(name, (0.0, "", False))[0]:
                continue
            place = _last_place(transcript)
        except OSError:
            continue
        if not place:
            continue
        place_path = Path(place[0])
        in_repo = place_path.is_relative_to(root) or (
            current_tree is not None and place_path.is_relative_to(current_tree)
        )
        if in_repo:
            # A session that entered a worktree writes under two launch folders: the latest counts.
            same = current_tree is not None and _session_worktree(place_path, root) == current_tree
            found[name] = (written, place[1], same)
    return sorted((branch, name, same) for name, (_, branch, same) in found.items())


def _running_sessions() -> set[str]:
    running = set()
    records = (path for folder in claude_dirs() for path in (folder / "sessions").glob("*.json"))
    for record in records:
        try:
            session = json.loads(record.read_text(encoding="utf-8"))["sessionId"]
            os.kill(int(record.stem), 0)
        except PermissionError:
            running.add(session)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        else:
            running.add(session)
    return running


def _last_place(transcript: Path) -> tuple[str, str] | None:
    """The `cwd` and `gitBranch` last written; the end of the file is enough, a transcript grows
    to many megabytes."""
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


if __name__ == "__main__":
    print(listing(os.getcwd(), os.environ.get("CLAUDE_CODE_SESSION_ID", "")))
