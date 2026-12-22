"""The Stop hook (`stop_check.py`) and `charter introduced`: only what the session added comes
back to Claude, once, and nothing where the check has no business or cannot run."""

import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "plugins/repo/hooks/stop_check.py"
SESSION = "0f0e0d0c-session"
CHARTER = """
[ratchets.file-size]
id = "FILE-SIZE"
files = ["backend/*.py"]
max_lines = 20
budget = 0

[ratchets.occurrences]
id = "FROZEN-CLOCK"
files = ["backend/*.py"]
pattern = "timezone.now()"
budget = 0

[bans.logging]
id = "LOGGING"
files = ["backend/*.py"]
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    (root / "backend").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / "charter.toml").write_text(CHARTER)
    return root


def hook(payload: Mapping[str, object], **env: str) -> str:
    done = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={**os.environ, **env},
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def edit(path: Path, content: str, session: str = SESSION, **more: str) -> None:
    """What Claude Code does around a Write: the hook before, then the file written."""
    call = {"tool_name": "Write", "tool_input": {"file_path": str(path)}, **more}
    hook({"hook_event_name": "PreToolUse", "session_id": session, **call})
    path.write_text(content)


def stop(repo: Path, **more: object) -> str:
    """The reason Claude is given not to stop, "" when it stops."""
    payload = {"hook_event_name": "Stop", "session_id": SESSION, "cwd": str(repo)}
    output = hook({**payload, "stop_hook_active": False, **more})
    if not output:
        return ""
    answer = json.loads(output)
    assert answer["decision"] == "block"
    reason = answer["reason"]
    assert isinstance(reason, str)
    return reason


def test_only_what_the_session_added_is_told(repo: Path) -> None:
    old = repo / "backend/old.py"
    old.write_text("print('there before')\n")
    new = repo / "backend/new.py"
    edit(old, "print('there before')\nvalue = 1\n")
    edit(new, "print('added')\n")

    reason = stop(repo)

    assert "LOGGING" in reason
    assert "backend/new.py" in reason
    assert "backend/old.py" not in reason


def test_a_finding_the_file_already_had_lets_claude_stop(repo: Path) -> None:
    old = repo / "backend/old.py"
    old.write_text("print('there before')\n" + "value = 1\n" * 30)
    edit(old, "print('there before')\nprint('again')\n" + "value = 1\n" * 40)

    assert stop(repo) == ""


def test_a_ratchet_crossed_by_the_session_is_told(repo: Path) -> None:
    long = repo / "backend/long.py"
    long.write_text("value = 1\n" * 10)
    clock = repo / "backend/clock.py"
    clock.write_text("first = timezone.now()\n")
    edit(long, "value = 1\n" * 30)
    edit(clock, "first = timezone.now()\nsecond = timezone.now()\n")

    reason = stop(repo)

    assert "FILE-SIZE" in reason
    assert "FROZEN-CLOCK" in reason


def test_a_stop_already_continued_by_a_hook_is_let_through(repo: Path) -> None:
    edit(repo / "backend/new.py", "print(1)\n")

    assert stop(repo, stop_hook_active=True) == ""


def test_a_finding_is_said_once_and_a_later_one_still_is(repo: Path) -> None:
    new = repo / "backend/new.py"
    edit(new, "print(1)\n")
    assert "LOGGING" in stop(repo)
    assert stop(repo) == ""

    edit(new, "print(1)\nvalue = 2\n")
    assert stop(repo) == ""

    edit(repo / "backend/other.py", "print(3)\n")
    assert "backend/other.py" in stop(repo)


def test_a_running_subagent_keeps_its_files_to_itself(repo: Path) -> None:
    edit(repo / "backend/new.py", "print(1)\n", agent_id="agent-1")

    running = [{"type": "subagent", "status": "running"}]
    assert stop(repo, background_tasks=running) == ""
    assert "LOGGING" in stop(repo, background_tasks=[])


@pytest.mark.parametrize(("setting", "told"), [("all", True), ("bans", False), ("off", False)])
def test_the_threshold_of_the_repo(repo: Path, setting: str, told: bool) -> None:
    (repo / ".copier-answers.yml").write_text(f"stop_check: {setting}\n")
    edit(repo / "backend/long.py", "value = 1\n" * 30)

    assert ("FILE-SIZE" in stop(repo)) is told


def test_bans_alone_still_tell_a_ban(repo: Path) -> None:
    (repo / ".copier-answers.yml").write_text("stop_check: bans\n")
    edit(repo / "backend/new.py", "print(1)\n")

    assert "LOGGING" in stop(repo)


def test_a_repo_without_charter_keeps_nothing(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path / "plain")], check=True)
    edit(tmp_path / "plain/new.py", "print(1)\n")

    assert stop(tmp_path / "plain") == ""
    assert not Path(os.environ["XDG_STATE_HOME"], "ion-repo/stop").exists()


def fake_charter(tmp_path: Path, body: str) -> str:
    """A `charter` of its own first on PATH."""
    folder = tmp_path / "bin"
    folder.mkdir()
    (folder / "charter").write_text(f"#!/bin/sh\n{body}\n")
    (folder / "charter").chmod(0o755)
    return f"{folder}{os.pathsep}{os.environ['PATH']}"


def test_nothing_changed_runs_no_check(repo: Path, tmp_path: Path) -> None:
    path = repo / "backend/same.py"
    path.write_text("print(1)\n")
    edit(path, "print(1)\n")
    ran = tmp_path / "ran"
    env = {"PATH": fake_charter(tmp_path, f"echo x >> {ran}")}
    payload = {"hook_event_name": "Stop", "session_id": SESSION, "cwd": str(repo)}

    hook(payload, **env)
    assert not ran.exists()

    path.write_text("print(2)\n")
    hook(payload, **env)
    hook(payload, **env)
    assert ran.read_text() == "x\n"


@pytest.mark.parametrize(
    "body",
    [
        "echo 'charter: checks a repo' >&2; exit 1",  # older than `introduced`
        "echo '  [LOGGING] half a report'; exit 1",
    ],
)
def test_a_check_that_cannot_run_lets_claude_stop(repo: Path, tmp_path: Path, body: str) -> None:
    edit(repo / "backend/new.py", "print(1)\n")
    payload = {"hook_event_name": "Stop", "session_id": SESSION, "cwd": str(repo)}

    assert hook(payload, PATH=fake_charter(tmp_path, body)) == ""


def test_a_broken_charter_lets_claude_stop(repo: Path) -> None:
    edit(repo / "backend/new.py", "print(1)\n")
    (repo / "charter.toml").write_text("[bans\n")

    assert stop(repo) == ""


def test_an_unreadable_payload_is_silent() -> None:
    done = subprocess.run(
        [sys.executable, str(HOOK)], input="not json", capture_output=True, text=True
    )

    assert (done.returncode, done.stdout) == (0, "")


def test_codex_is_left_alone(repo: Path) -> None:
    edit(repo / "backend/new.py", "print(1)\n")

    assert stop(repo, turn_id="01") == ""


def test_a_slow_check_is_given_up(repo: Path, tmp_path: Path) -> None:
    sys.path.insert(0, str(HOOK.parent))
    import stop_check

    path = fake_charter(tmp_path, "exec sleep 30").split(os.pathsep)[0]
    entry = {"path": str(repo / "backend/new.py"), "root": str(repo), "before": None}

    assert stop_check.introduced(f"{path}/charter", repo, [entry], 0.2) == ""
