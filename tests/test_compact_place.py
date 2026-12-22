"""The session's place kept before a compaction and handed back after it (`compact_place.py`)."""

import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

HOOK = Path(__file__).resolve().parent.parent / "plugins/repo/hooks/compact_place.py"
SESSION = "1a2b3c-session"


def hook(payload: Mapping[str, object]) -> str:
    done = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def message(role: str, content: object, **more: object) -> dict[str, Any]:
    return {"type": role, "message": {"role": role, "content": content}, **more}


def call(name: str, **given: object) -> dict[str, object]:
    return {"type": "tool_use", "name": name, "input": given}


def said(text: str) -> dict[str, object]:
    return {"type": "text", "text": text}


@pytest.fixture
def worktree(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    tickets = root / "docs/backlog/tickets"
    tickets.mkdir(parents=True)
    (tickets / "project-T-12-export.md").write_text("# project#T-12 · The export\n")
    (tickets / "project-T-13-other.md").write_text("# project#T-13 · Untouched\n")
    git = ["git", "-C", str(root)]
    subprocess.run(["git", "init", "-q", "-b", "feat/t12-export", str(root)], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "feat: a first step"], check=True)
    (root / "export.py").write_text("x = 1\n")
    return root


def transcript(tmp_path: Path, entries: list[dict[str, Any]]) -> str:
    path = tmp_path / "transcript.jsonl"
    path.write_text("".join(json.dumps(e, separators=(",", ":")) + "\n" for e in entries))
    return str(path)


def compact(tmp_path: Path, path: str, cwd: Path) -> str:
    """Both sides of a compaction; what Claude is told after it."""
    payload = {"session_id": SESSION, "transcript_path": path, "cwd": str(cwd)}
    assert hook({**payload, "hook_event_name": "PreCompact", "trigger": "auto"}) == ""
    after = hook({**payload, "hook_event_name": "SessionStart", "source": "compact"})
    if not after:
        return ""
    answer = json.loads(after)["hookSpecificOutput"]
    assert answer["hookEventName"] == "SessionStart"
    context = answer["additionalContext"]
    assert isinstance(context, str)
    return context


def test_the_place_comes_back_after_the_compaction(tmp_path: Path, worktree: Path) -> None:
    entries = [
        message("user", "Build the export of T-12"),
        message("assistant", [call("Bash", command=f"cd {worktree} && git status")]),
        message("user", [{"type": "tool_result", "content": "clean"}]),
        message("user", "<command-name>/model</command-name>"),
        message(
            "assistant",
            [
                call("TaskCreate", subject="write the reader"),
                call("TaskCreate", subject="write the file"),
                call("TaskUpdate", taskId="1", status="completed"),
                said("The reader is done; the file comes next."),
            ],
        ),
        message("assistant", [said("a subagent's words")], isSidechain=True),
    ]
    # The session's folder is elsewhere: the worktree is found where its commands `cd`.
    told = compact(tmp_path, transcript(tmp_path, entries), tmp_path)

    assert f"Worktree: {worktree}" in told
    assert "Branch: feat/t12-export" in told
    assert "project#T-12 · The export" in told
    assert "T-13" not in told
    assert "?? export.py" in told
    assert "feat: a first step" in told
    assert "- write the file" in told
    assert "write the reader" not in told
    assert "Build the export of T-12" in told
    assert "the file comes next" in told
    assert "subagent" not in told


def test_it_is_told_once_and_is_no_paused_session(tmp_path: Path, worktree: Path) -> None:
    path = transcript(tmp_path, [message("assistant", [call("TodoWrite", todos=[])])])
    assert compact(tmp_path, path, worktree)

    after = {"session_id": SESSION, "hook_event_name": "SessionStart", "source": "compact"}
    assert hook(after) == ""
    assert not Path(os.environ["XDG_STATE_HOME"], "ion-repo/sessions").exists()


def test_todos_left_are_the_next_steps(tmp_path: Path, worktree: Path) -> None:
    todos = [
        {"content": "done already", "status": "completed"},
        {"content": "still to do", "status": "in_progress"},
    ]
    path = transcript(tmp_path, [message("assistant", [call("TodoWrite", todos=todos)])])

    told = compact(tmp_path, path, worktree)

    assert "- still to do" in told
    assert "done already" not in told


def test_a_long_exchange_stays_short(tmp_path: Path, worktree: Path) -> None:
    entries = [message("user", "a" * 50_000), message("assistant", [said("b" * 50_000 + "END")])]

    told = compact(tmp_path, transcript(tmp_path, entries), worktree)

    assert len(told) < 4000
    assert "bEND" in told


def test_without_a_transcript_git_is_still_told(tmp_path: Path, worktree: Path) -> None:
    assert "Branch: feat/t12-export" in compact(tmp_path, str(tmp_path / "gone"), worktree)


@pytest.mark.parametrize("more", [{"agent_id": "agent-1"}, {"turn_id": "01"}])
def test_a_subagent_and_codex_keep_nothing(
    tmp_path: Path, worktree: Path, more: dict[str, str]
) -> None:
    hook({"session_id": SESSION, "hook_event_name": "PreCompact", "cwd": str(worktree), **more})

    assert not Path(os.environ["XDG_STATE_HOME"], "ion-repo/compact").exists()


def test_a_startup_is_not_given_the_place(tmp_path: Path, worktree: Path) -> None:
    payload = {"session_id": SESSION, "cwd": str(worktree)}
    hook({**payload, "hook_event_name": "PreCompact"})

    assert hook({**payload, "hook_event_name": "SessionStart", "source": "startup"}) == ""


def test_an_unreadable_payload_never_stops_the_compaction() -> None:
    done = subprocess.run(
        [sys.executable, str(HOOK)], input="not json", capture_output=True, text=True
    )

    assert (done.returncode, done.stdout) == (0, "")
