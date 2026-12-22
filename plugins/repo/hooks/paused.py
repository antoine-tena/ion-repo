"""The sessions `ion repo pause` kept (ion-repo#T-344): listed at the next start, in any repo,
above the
first prompt; a session leaves the list once resumed, or when its repo or branch is gone (merged and
deleted).

One file per session in `~/.local/state/ion-repo/sessions/<id>.json`, written by `ion repo pause`.
"""

import datetime
import json
import re
import subprocess
from pathlib import Path

import agent_io
import reminders

SESSIONS_DIR = reminders.ION_REPO_STATE / "sessions"
CLAUDE_DIR = Path.home() / ".claude"
SHARED_BRANCHES = {"main", "master", "develop", "trunk"}
WORKTREE_COMMAND = re.compile(
    r"\bion(?:-repo| repo)\s+worktree\s+(?:-\S+\s+)*[\"']?([^\s\"';&|<>]+)"
)


def _read_record(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def transcript_custom_title(
    session_id: str, transcript_path: str = "", claude_dir: Path | None = None
) -> str:
    """The last `/rename` title (`custom-title`) in the session's transcript, or `""`."""
    candidates: list[Path] = []
    if transcript_path:
        candidates.append(Path(transcript_path))
    elif session_id and "/" not in session_id:
        projects = (claude_dir or CLAUDE_DIR) / "projects"
        if projects.is_dir():
            candidates.extend(projects.glob(f"*/{session_id}.jsonl"))
    title = ""
    for transcript in candidates:
        try:
            with transcript.open("rb") as lines:  # many megabytes: never held whole
                titles = [line for line in lines if b'"custom-title"' in line]
            for line in titles:
                entry = json.loads(line)
                if isinstance(entry, dict) and entry.get("type") == "custom-title":
                    custom = entry.get("customTitle")
                    if isinstance(custom, str) and custom.strip():
                        title = custom.strip()
        except (OSError, ValueError):
            continue
    return title


def session_name(session_id: str, transcript_path: str = "", claude_dir: Path | None = None) -> str:
    """The session's display name from `sessions/<id>.json` or `/rename`, or `""`."""
    if not session_id or "/" in session_id:
        return ""
    record = _read_record(SESSIONS_DIR / f"{session_id}.json")
    if record.get("manual") and isinstance(record.get("name"), str) and record["name"]:
        return record["name"]
    custom = transcript_custom_title(session_id, transcript_path, claude_dir)
    if custom and custom not in _titles(record):  # one ion-repo set may be out of date
        return custom
    name = record.get("name")
    return name if isinstance(name, str) else ""


def _titles(record: dict[str, object]) -> list[str]:
    """The titles ion-repo gave the session in Claude Code: any other one is the person's."""
    titles = record.get("titles")
    return [str(one) for one in titles] if isinstance(titles, list) else []


def note_worktree(payload: dict) -> None:
    """A subagent has its parent's session id, and `ion repo worktree` cannot tell them apart:
    the PreToolUse hook can (`agent_id`), and notes the branches a subagent asks for, which
    then name nobody (`ion_repo.pause.auto_name`). A file per branch: subagents run together."""
    session_id = str(payload.get("session_id") or "")
    command = str((payload.get("tool_input") or {}).get("command") or "")
    if not session_id or "/" in session_id:
        return
    for branch in WORKTREE_COMMAND.findall(command):
        note = SESSIONS_DIR / f"{session_id}.subagent-branches" / branch.replace("/", "-")
        try:
            if payload.get("agent_id"):
                note.parent.mkdir(parents=True, exist_ok=True)
                note.touch()
            else:
                note.unlink(missing_ok=True)
        except OSError:
            pass  # a name is never worth a refused command


def title_to_set(payload: dict) -> str:
    """The kept name, for a hook to give Claude Code as `sessionTitle` (the effect of `/rename`);
    `""` when it has it already, or the person gave the session a title of their own."""
    session_id = str(payload.get("session_id") or "")
    if agent_io.agent_of(payload) != agent_io.CLAUDE or not session_id or "/" in session_id:
        return ""
    path = SESSIONS_DIR / f"{session_id}.json"
    record = _read_record(path)
    name = record.get("name")
    if not isinstance(name, str) or not name:
        return ""
    current = str(payload.get("session_title") or "") or transcript_custom_title(
        session_id, str(payload.get("transcript_path") or "")
    )
    titles = _titles(record)
    if current and current != name and current not in titles:
        return ""
    if name not in titles:
        record["titles"] = [*titles, name]
        try:
            path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", "utf-8")
        except OSError:
            return ""  # a title not noted would pass for the person's ever after
    return "" if current == name else name


def auto_name(
    session_id: str,
    name: str,
    repo_path: Path,
    branch: str,
    transcript_path: str = "",
    claude_dir: Path | None = None,
) -> Path | None:
    """Save an automatic session name unless on a shared branch or named by the user."""
    if not session_id or "/" in session_id or not name or not branch or branch in SHARED_BRANCHES:
        return None
    path = SESSIONS_DIR / f"{session_id}.json"
    existing = _read_record(path)
    # A record `ion repo pause` wrote before `manual` existed carries the person's name too.
    if existing.get("manual", "paused" in existing):
        return None
    custom = transcript_custom_title(session_id, transcript_path, claude_dir)
    if custom and custom not in _titles(existing):
        return None
    root = _git(repo_path, "rev-parse", "--show-toplevel") or str(repo_path)
    common = _git(repo_path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    record: dict[str, object] = {
        "id": session_id,
        "name": name,
        "manual": False,
        "project": Path(common).parent.name if common else Path(root).name,
        "repo": root,
        "branch": branch,
    }
    for key in ("next", "paused", "titles"):
        if key in existing:
            record[key] = existing[key]
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _git(cwd: Path, *arguments: str) -> str:
    done = subprocess.run(["git", *arguments], cwd=cwd, capture_output=True, text=True, check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def forget(session_id: str) -> None:
    """A resumed session leaves the list, and keeps its name."""
    if not session_id or "/" in session_id:
        return
    path = SESSIONS_DIR / f"{session_id}.json"
    record = _read_record(path)
    if "paused" not in record:
        return
    record.setdefault("manual", True)
    del record["paused"]
    record.pop("next", None)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def listing(current: str = "", now: datetime.datetime | None = None) -> str:
    """The paused sessions, one block each; empty when there is none."""
    now = now or datetime.datetime.now().astimezone()
    blocks = []
    for path in sorted(SESSIONS_DIR.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            path.unlink(missing_ok=True)
            continue
        if not isinstance(record, dict):
            path.unlink(missing_ok=True)
            continue
        if record.get("id") == current:
            continue
        if not _still_there(record):
            if not _titles(record):  # kept: without it, our title passes for the person's
                path.unlink(missing_ok=True)
            continue
        raw_paused = record.get("paused")
        if not raw_paused:
            continue
        try:
            paused = datetime.datetime.fromisoformat(str(raw_paused))
        except (ValueError, TypeError):
            path.unlink(missing_ok=True)
            continue
        repo = record.get("project") or Path(record.get("repo", "")).name
        branch = record.get("branch") or ""
        where = f"{repo} · {branch}" if branch else repo
        lines = [f"  ⏸ {record.get('name', '?')}  ({where}, {_age(now - paused)} ago)"]
        if record.get("next"):
            lines.append(f"    next: {record['next']}")
        lines.append(f"    claude --resume {record.get('id', '')}")
        blocks.append((paused, "\n".join(lines)))
    if not blocks:
        return ""
    blocks.sort(key=lambda block: block[0], reverse=True)
    return "Paused sessions (/repo:pause):\n" + "\n".join(text for _, text in blocks)


def _still_there(record: dict[str, str]) -> bool:
    repo = Path(record.get("repo", ""))
    if not repo.is_dir():
        return False
    branch = record.get("branch")
    if not branch:
        return True
    found = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"],
        cwd=repo,
        capture_output=True,
        check=False,
    )
    return found.returncode == 0


def _age(elapsed: datetime.timedelta) -> str:
    minutes = int(elapsed.total_seconds() // 60)
    if minutes < 60:
        return f"{max(minutes, 1)} min"
    if minutes < 48 * 60:
        return f"{minutes // 60} h"
    return f"{minutes // (24 * 60)} d"
