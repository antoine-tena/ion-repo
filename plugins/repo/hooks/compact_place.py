#!/usr/bin/env python3
"""PreCompact and SessionStart (`compact`): the session's place survives a compaction
(ion-repo#T-366).

Before the conversation is compacted, what `ion repo pause` keeps (branch, ticket, where the work
stopped, what is left) is read from git and the transcript into
`~/.local/state/ion-repo/compact/<session id>.json`; right after, it is handed back to Claude and
the file removed. It is not a paused session: nothing is listed at another session's start.

Never in the way of a compaction: every failure is silent, and nothing is printed before it (what
a `PreCompact` hook prints becomes instructions of the summary). Claude Code only.
"""

import json
import os
import re
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_io
import reminders

STATE_DIR = reminders.ION_REPO_STATE / "compact"
KEPT_DAYS = 7
PROMPT_CHARS = 700
ANSWER_CHARS = 1500
MAX_LINES = 15
MAX_TASKS = 20
OPEN_STATUSES = ("pending", "in_progress")
LEADING_CD = re.compile(r"^\s*cd\s+(?:'([^']+)'|\"([^\"]+)\"|([^\s;&|]+))")
BRANCH_TICKET = re.compile(r"(?:^|[/_-])[tT]-?(\d+)(?=$|[/_-])")


def main() -> None:
    try:
        payload = json.load(sys.stdin)
        session = str(payload.get("session_id") or "")
        if agent_io.agent_of(payload) != agent_io.CLAUDE or not session or "/" in session:
            return
        # A subagent compacts its own context: the session's place is not its own.
        if payload.get("agent_id"):
            return
        kept = STATE_DIR / f"{session}.json"
        if payload.get("hook_event_name") == "PreCompact":
            keep(payload, kept)
        elif payload.get("source") == "compact" and kept.exists():
            text = json.loads(kept.read_text(encoding="utf-8"))["place"]
            kept.unlink()
            print(agent_io.session_context(payload, text))
    except Exception:
        return


def keep(payload: dict[str, Any], kept: Path) -> None:
    transcript = read_transcript(Path(payload.get("transcript_path") or ""))
    text = place(Path(transcript["work"] or payload.get("cwd") or "."), transcript)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    limit = time.time() - KEPT_DAYS * 86_400
    for old in STATE_DIR.glob("*.json"):
        if old.stat().st_mtime < limit:
            old.unlink(missing_ok=True)
    kept.write_text(json.dumps({"place": text}, ensure_ascii=False), encoding="utf-8")


def place(work: Path, transcript: dict[str, Any]) -> str:
    """What Claude is told after the compaction."""
    parts = [
        "ion-repo [AFTER-COMPACTION]: where this session stood right before the conversation was "
        "compacted, read from git and the transcript. Where the summary says otherwise, check."
    ]
    if root := git(work, "rev-parse", "--show-toplevel"):
        branch = git(work, "branch", "--show-current")
        parts.append(f"Worktree: {root}\nBranch: {branch or '(detached)'}")
        if tickets := tickets_of(Path(root), branch):
            parts.append("Tickets:\n" + bullets(tickets))
        if changed := git(work, "status", "--porcelain"):
            parts.append("Not committed:\n" + capped(changed))
        if commits := git(work, "log", "-3", "--format=%h %s"):
            parts.append("Last commits:\n" + capped(commits))
    if transcript["tasks"]:
        parts.append("Tasks not finished (next steps):\n" + bullets(transcript["tasks"]))
    if transcript["prompt"]:
        parts.append(f"Last request of the user:\n{cut(transcript['prompt'], PROMPT_CHARS)}")
    if transcript["answer"]:
        said = cut(transcript["answer"], ANSWER_CHARS, end=True)
        parts.append(f"Last words before the compaction:\n{said}")
    return "\n\n".join(parts)


def read_transcript(path: Path) -> dict[str, Any]:
    """The last request, the last words, the unfinished tasks and the folder last worked in.

    The transcript's format is Claude Code's own: whatever is not found is left out.
    """
    found: dict[str, Any] = {"prompt": "", "answer": "", "tasks": [], "work": ""}
    todos: list[str] = []
    folders: list[Path] = []
    tasks: dict[str, list[str]] = {}
    for entry in entries(path):
        content = (entry.get("message") or {}).get("content")
        if entry.get("type") == "user":
            if is_prompt(entry, content):
                found["prompt"] = content.strip()
            continue
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "text" and block.get("text", "").strip():
                found["answer"] = block["text"].strip()
            elif block.get("type") == "tool_use":
                name, given = block.get("name"), block.get("input") or {}
                if folder := worked_in(name, given):
                    folders.append(folder)
                if name == "TodoWrite":
                    todos = [
                        str(todo.get("content", ""))
                        for todo in given.get("todos") or []
                        if todo.get("status") != "completed"
                    ]
                elif name == "TaskCreate":
                    # Claude Code numbers a session's tasks from 1, in the order of creation.
                    tasks[str(len(tasks) + 1)] = [str(given.get("subject", "")), "pending"]
                elif name == "TaskUpdate" and (task := tasks.get(str(given.get("taskId")))):
                    task[1] = str(given.get("status") or task[1])
    open_tasks = [subject for subject, status in tasks.values() if status in OPEN_STATUSES]
    found["tasks"] = (todos + open_tasks)[:MAX_TASKS]
    found["work"] = next((str(one) for one in reversed(folders) if in_repo(one)), "")
    return found


def entries(path: Path) -> Iterator[dict[str, Any]]:
    """The main conversation's messages, a subagent's left out."""
    if not path.is_file():
        return
    with path.open(encoding="utf-8", errors="replace") as transcript:
        for line in transcript:
            # Most lines are request records, several times heavier than the messages.
            if '"type":"user"' not in line and '"type":"assistant"' not in line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if entry.get("type") in ("user", "assistant") and not entry.get("isSidechain"):
                yield entry


def is_prompt(entry: dict[str, Any], content: object) -> bool:
    """Something the user typed: not a tool's result, a hook's note or a command's output."""
    if entry.get("isMeta") or entry.get("isCompactSummary") or not isinstance(content, str):
        return False
    return bool(content.strip()) and not content.lstrip().startswith("<")


def worked_in(name: object, given: dict[str, Any]) -> Path | None:
    """The folder a tool call worked in: an edited file's, or where a command `cd`s first."""
    if name in ("Edit", "Write"):
        folder = Path(str(given.get("file_path") or "")).parent
    elif name == "Bash" and (moved := LEADING_CD.match(str(given.get("command") or ""))):
        folder = Path(os.path.expanduser(next(part for part in moved.groups() if part)))
    else:
        return None
    return folder if folder.is_absolute() else None


def in_repo(folder: Path) -> bool:
    """Still there and in a repo, without running git: a transcript holds thousands of calls."""
    return folder.is_dir() and any((up / ".git").exists() for up in (folder, *folder.parents))


def tickets_of(root: Path, branch: str) -> list[str]:
    """The backlog's ticket the branch names, then those marked in progress."""
    numbers = BRANCH_TICKET.findall(branch)
    found = []
    for path in sorted((root / "docs" / "backlog" / "tickets").glob("*.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        title = text.split("\n", 1)[0].lstrip("# ")
        number = re.search(r"(?:^|-)T-(\d+)", path.stem)
        named = number and number[1] in numbers
        if named or "**Status**: in progress" in text:
            found.append(title)
    return found[:5]


def git(folder: Path, *arguments: str) -> str:
    import subprocess

    try:
        done = subprocess.run(
            ["git", "--no-optional-locks", "-C", str(folder), *arguments],
            capture_output=True,
            text=True,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.rstrip() if done.returncode == 0 else ""


def bullets(lines: list[str]) -> str:
    return "\n".join(f"- {cut(line, 200)}" for line in lines)


def capped(text: str) -> str:
    lines = text.splitlines()
    rest = [f"… and {len(lines) - MAX_LINES} more"] if len(lines) > MAX_LINES else []
    return "\n".join(lines[:MAX_LINES] + rest)


def cut(text: str, length: int, *, end: bool = False) -> str:
    """`text` shortened to `length` characters, its `end` kept rather than its start."""
    if len(text) <= length:
        return text
    return f"…{text[-length:]}" if end else f"{text[:length]}…"


if __name__ == "__main__":
    main()
