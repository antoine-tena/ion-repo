"""Claude Code's own title, set by the hooks from the name ion-repo keeps (ion-repo#T-386)."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from ion_repo import pause

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "repo"
SID = "title-session"


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    return tmp_path


def _record(home: Path, **fields: object) -> Path:
    path = home / "state" / "ion-repo" / "sessions" / f"{SID}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"id": SID, "manual": False, **fields}), encoding="utf-8")
    return path


def _hook(script: str, payload: dict[str, Any]) -> dict[str, Any]:
    done = subprocess.run(
        [sys.executable, str(PLUGIN / "hooks" / script)],
        input=json.dumps({"session_id": SID, **payload}),
        capture_output=True,
        text=True,
        check=True,
        env=dict(os.environ),
    )
    return json.loads(done.stdout) if done.stdout.strip() else {}


def _title(answer: dict[str, Any]) -> str:
    return str(answer.get("hookSpecificOutput", {}).get("sessionTitle", ""))


def test_the_next_prompt_sets_the_kept_name_and_follows_it(home: Path) -> None:
    record = _record(home, name="cart totals")
    assert _title(_hook("first_prompt.py", {})) == "cart totals"
    assert _hook("first_prompt.py", {"session_title": "cart totals"}) == {}

    data = json.loads(record.read_text(encoding="utf-8"))
    record.write_text(json.dumps({**data, "name": "shop#T-13: Cart"}), encoding="utf-8")
    assert _title(_hook("first_prompt.py", {"session_title": "cart totals"})) == "shop#T-13: Cart"


@pytest.mark.parametrize("told_by", ["payload", "transcript"])
def test_a_title_the_person_gave_is_never_overwritten(home: Path, told_by: str) -> None:
    _record(home, name="cart totals", titles=["older name"])
    transcript = home / "t.jsonl"
    line = {"type": "custom-title", "customTitle": "Mine"}
    transcript.write_text(json.dumps(line) + "\n", encoding="utf-8")
    payload = {"session_title": "Mine"} if told_by == "payload" else {}
    payload["transcript_path"] = str(transcript)

    assert _hook("first_prompt.py", payload) == {}


def test_no_title_without_a_kept_name_nor_for_another_agent(home: Path) -> None:
    assert _hook("first_prompt.py", {}) == {}
    _record(home, name="cart totals")
    assert _hook("first_prompt.py", {"turn_id": "codex"}) == {}


@pytest.mark.parametrize(("source", "title"), [("resume", "cart totals"), ("compact", "")])
def test_session_start_names_a_resumed_session(home: Path, source: str, title: str) -> None:
    _record(home, name="cart totals")
    answer = _hook("session_start.py", {"source": source, "cwd": str(home)})

    assert _title(answer) == title


def test_our_own_title_does_not_stop_the_next_name(home: Path) -> None:
    """Claude Code writes the title a hook gave as a `custom-title`: still ion-repo's."""
    claude = home / ".claude"
    transcript = claude / "projects" / "here" / f"{SID}.jsonl"
    transcript.parent.mkdir(parents=True)
    line = {"type": "custom-title", "customTitle": "cart totals"}
    transcript.write_text(json.dumps(line) + "\n", encoding="utf-8")
    record = _record(home, name="shop#T-13: Cart", titles=["cart totals"])

    spec = importlib.util.spec_from_file_location("statusline", PLUGIN / "scripts/statusline.py")
    assert spec is not None and spec.loader is not None
    statusline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(statusline)
    assert statusline.session_name(SID, str(transcript)) == "shop#T-13: Cart"

    repo = home / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLAUDE_CODE_SESSION_ID", SID)
        assert pause.auto_name(repo, "tax rates", branch="feat/tax", claude_dir=claude) == record
    assert json.loads(record.read_text(encoding="utf-8"))["titles"] == ["cart totals"]


@pytest.mark.parametrize(
    "command", ["ion repo worktree feat/tax", "cd /x && ion-repo worktree 'feat/tax'"]
)
def test_a_subagent_s_worktree_leaves_the_parent_s_name_and_title(
    home: Path, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    record = _record(home, name="cart totals", titles=["cart totals"])
    before = record.read_text(encoding="utf-8")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    repo = home / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    call = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}

    _hook("pre_bash.py", {**call, "agent_id": "agent-1"})

    assert pause.auto_name(repo, "tax", branch="feat/tax", claude_dir=home) is None
    assert record.read_text(encoding="utf-8") == before
    assert _hook("first_prompt.py", {"session_title": "cart totals"}) == {}

    _hook("pre_bash.py", call)  # the session itself then takes that branch

    assert pause.auto_name(repo, "tax", branch="feat/tax", claude_dir=home) == record


def test_a_ticket_started_by_a_subagent_names_nobody(home: Path) -> None:
    repo = home / "repo"
    subprocess.run(["git", "init", "-q", "-b", "feat/tax", str(repo)], check=True)
    ticket = repo / "docs" / "backlog" / "tickets" / "shop-T-13.md"
    ticket.parent.mkdir(parents=True)
    ticket.write_text(
        "# shop#T-13 · Tax\n- **Status**: in progress — branch feat/tax\n", encoding="utf-8"
    )
    edit = {"tool_name": "Edit", "tool_input": {"file_path": str(ticket)}, "cwd": str(repo)}
    record = home / "state" / "ion-repo" / "sessions" / f"{SID}.json"

    _hook("check_file.py", {**edit, "agent_id": "agent-1"})
    assert not record.exists()
    _hook("check_file.py", edit)
    assert json.loads(record.read_text(encoding="utf-8"))["name"] == "shop#T-13: Tax"
