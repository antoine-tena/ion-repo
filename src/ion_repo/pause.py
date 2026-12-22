"""`ion repo pause`: a Claude Code session named and its place kept, listed at the next start
(ion-repo#T-344).

Claude Code already names a session (`/rename`) and resumes it (`claude --resume`); what it lacks
is the list, at the next start in any repo, of the sessions left halfway with where each stopped
and its next step. One file per session in `~/.local/state/ion-repo/sessions/<id>.json`, which the
plugin's `session_start.py` reads; it drops a session once resumed or its branch deleted.
"""

import datetime
import json
import os
import re
import subprocess
from pathlib import Path

from ion_score import ui

from ion_repo import config, tracker
from ion_repo.shell import KilnError

SESSIONS_DIR = Path("sessions")  # in `config.state_dir()`
CLAUDE_DIR = Path.home() / ".claude"
# What Claude Code gives the commands a session runs: the id `claude --resume` takes.
SESSION_VARIABLE = "CLAUDE_CODE_SESSION_ID"


# Branches whose name says nothing of the work.
SHARED_BRANCHES = {"main", "master", "develop", "trunk"}


def _session_record(
    cwd: Path, session: str, name: str, *, manual: bool, branch: str = ""
) -> dict[str, object]:
    root = Path(_git(cwd, "rev-parse", "--show-toplevel") or cwd)
    # The project's name, not a worktree's folder: the parent of the shared git folder.
    common = _git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return {
        "id": session,
        "name": name,
        "manual": manual,
        "project": Path(common).parent.name if common else root.name,
        "repo": str(root),
        "branch": branch or _git(cwd, "branch", "--show-current"),
    }


def _read_session(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except OSError, ValueError:
        return {}


def transcript_custom_title(session_id: str, claude_dir: Path | None = None) -> str:
    """The last `/rename` title (`custom-title`) in the session's transcript, or `""`."""
    if not session_id or "/" in session_id:
        return ""
    projects = (claude_dir or CLAUDE_DIR) / "projects"
    if not projects.is_dir():
        return ""
    title = ""
    for transcript in projects.glob(f"*/{session_id}.jsonl"):
        try:
            with transcript.open("rb") as lines:  # many megabytes: never held whole
                titles = [line for line in lines if b'"custom-title"' in line]
            for line in titles:
                entry = json.loads(line)
                if isinstance(entry, dict) and entry.get("type") == "custom-title":
                    custom = entry.get("customTitle")
                    if isinstance(custom, str) and custom.strip():
                        title = custom.strip()
        except OSError, ValueError:
            continue
    return title


def branch_session_name(branch: str) -> str:
    """A branch name made readable for a session title; empty on shared branches."""
    if not branch or branch in SHARED_BRANCHES:
        return ""
    return re.sub(r"[-_/]+", " ", branch.split("/", 1)[-1]).strip()


def auto_name(
    cwd: Path, name: str, *, branch: str = "", claude_dir: Path | None = None
) -> Path | None:
    """Name the current Claude Code session automatically unless on a shared branch or
    already named by the user (`/rename` or `ion repo pause "<name>"`)."""
    session = os.environ.get(SESSION_VARIABLE, "")
    if not session or "/" in session or not name:
        return None
    current_branch = branch or _git(cwd, "branch", "--show-current")
    if not current_branch or current_branch in SHARED_BRANCHES:
        return None
    sessions = config.state_dir() / SESSIONS_DIR
    # Asked for by a subagent, which has this session id (noted by the PreToolUse hook).
    if (sessions / f"{session}.subagent-branches" / current_branch.replace("/", "-")).exists():
        return None
    path = sessions / f"{session}.json"
    existing = _read_session(path)
    # A record written before `manual` existed carries the person's name too.
    if existing.get("manual", "paused" in existing):
        return None
    custom = transcript_custom_title(session, claude_dir)
    ours = existing.get("titles")  # given to Claude Code by a hook
    if custom and not (isinstance(ours, list) and custom in ours):
        return None
    record = _session_record(cwd, session, name, manual=False, branch=current_branch)
    for key in ("next", "paused", "titles"):
        if key in existing:
            record[key] = existing[key]
    sessions.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def pause(cwd: Path, name: str, next_step: str) -> Path | None:
    session = os.environ.get(SESSION_VARIABLE, "")
    if not name:
        propose_names(cwd, inside=bool(session))
        return None
    if not session or "/" in session:
        raise KilnError(
            'no Claude Code session here: /repo:pause, or `! ion repo pause "<name>"`, from inside '
            "one"
        )
    record = _session_record(cwd, session, name, manual=True)
    record["next"] = next_step
    record["paused"] = datetime.datetime.now().astimezone().isoformat(timespec="minutes")
    sessions = config.state_dir() / SESSIONS_DIR
    sessions.mkdir(parents=True, exist_ok=True)
    path = sessions / f"{session}.json"
    if titles := _read_session(path).get("titles"):
        record["titles"] = titles
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ui.success(f"Paused: {name}")
    ui.note(f"Listed at the next session start; resume with: claude --resume {session}")
    return path


def propose_names(cwd: Path, *, inside: bool) -> None:
    """Names drawn from the work at hand, each with the command that pauses under it."""
    names = suggested_names(cwd)
    ui.step("A name for this session")
    prefix = "ion repo pause" if inside else "! ion repo pause"
    for suggestion in names or ["<what this session works on>"]:
        ui.note(f'{prefix} "{suggestion}" --next "<the next step>"')
    if not inside:
        ui.note("From inside a Claude Code session: /repo:pause, or one of these after `!`.")


def suggested_names(cwd: Path) -> list[str]:
    """The current branch made readable, the backlog's tickets in progress, the last commit."""
    names: list[str] = []
    branch = _git(cwd, "branch", "--show-current")
    if readable := branch_session_name(branch):
        names.append(readable)
    root = Path(_git(cwd, "rev-parse", "--show-toplevel") or cwd)
    names += _tickets_in_progress(root)
    subject = _git(cwd, "log", "-1", "--no-merges", "--format=%s")
    if subject:
        names.append(subject)
    return list(dict.fromkeys(name for name in names if name))[:5]


def _tickets_in_progress(root: Path) -> list[str]:
    if not (root / tracker.BACKLOG_DIR).is_dir():
        return []
    return [
        f"{one.ticket_id}: {one.title.removesuffix('...')}"
        for one in tracker.open_tickets(root)
        if one.field("Status").startswith("in progress")
    ]


def _git(cwd: Path, *arguments: str) -> str:
    done = subprocess.run(["git", *arguments], cwd=cwd, capture_output=True, text=True, check=False)
    return done.stdout.strip() if done.returncode == 0 else ""
