"""Near the end of the 5-hour window Claude is told to keep the session's place: the status line
leaves the samples (`keep_usage`), `usage_pause.py` reads them."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent / "plugins/repo"
HOOK = PLUGIN / "hooks/usage_pause.py"
STATUSLINE = PLUGIN / "scripts/statusline.py"
SESSION = "9f8e7d-session"


def hook(**more: object) -> str:
    """What Claude is told at a tool call, "" for nothing."""
    payload = {"session_id": SESSION, "hook_event_name": "PostToolUse", **more}
    done = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    if not done.stdout:
        return ""
    answer = json.loads(done.stdout)["hookSpecificOutput"]
    assert answer["hookEventName"] == payload["hook_event_name"]
    context = answer["additionalContext"]
    assert isinstance(context, str)
    return context


def usage_file() -> Path:
    return Path(os.environ["XDG_STATE_HOME"], "ion-repo/usage", f"{SESSION}.json")


def sampled(*samples: tuple[int, float], reset_in: int = 7200, seen: int = 0) -> None:
    """Samples given as (seconds ago, percent used)."""
    now = time.time()
    record = {
        "at": now - seen,
        "resets_at": now + reset_in,
        "samples": [[now - ago, used] for ago, used in samples],
    }
    usage_file().parent.mkdir(parents=True, exist_ok=True)
    usage_file().write_text(json.dumps(record))


def test_near_the_limit_claude_is_told_once_per_window() -> None:
    sampled((0, 91))

    told = hook()

    assert "91 % used" in told
    assert "ion repo pause" in told
    assert hook() == ""
    sampled((0, 92), reset_in=20_000)
    assert "92 % used" in hook(hook_event_name="UserPromptSubmit")


def test_a_fast_pace_tells_sooner() -> None:
    sampled((300, 50), (0, 70))

    assert "in about 8 min" in hook()


@pytest.mark.parametrize(
    "samples",
    [
        [(0, 60)],  # room left
        [(300, 60), (0, 62)],  # slow pace
        [(30, 50), (0, 70)],  # too short a span to tell a pace
    ],
)
def test_with_room_left_nothing_is_said(samples: list[tuple[int, float]]) -> None:
    sampled(*samples)

    assert hook() == ""


def test_a_window_resetting_before_the_limit_says_nothing() -> None:
    sampled((300, 50), (0, 70), reset_in=200)

    assert hook() == ""


@pytest.mark.parametrize(("reset_in", "seen"), [(-10, 0), (7200, 3600)])
def test_an_old_sample_says_nothing(reset_in: int, seen: int) -> None:
    sampled((0, 95), reset_in=reset_in, seen=seen)

    assert hook() == ""


@pytest.mark.parametrize("more", [{"agent_id": "agent-1"}, {"turn_id": "01"}])
def test_a_subagent_and_codex_are_not_told(more: dict[str, str]) -> None:
    sampled((0, 95))

    assert hook(**more) == ""


def test_without_the_status_line_nothing_is_said() -> None:
    assert hook() == ""


def render(used: float, resets_at: float, tmp_path: Path) -> None:
    """One draw of the status line, its own caches kept out of the machine's."""
    given = {
        "session_id": SESSION,
        "cwd": str(tmp_path),
        "rate_limits": {"five_hour": {"used_percentage": used, "resets_at": resets_at}},
    }
    subprocess.run(
        [sys.executable, str(STATUSLINE)],
        input=json.dumps(given),
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "HOME": str(tmp_path)},
    )


def test_the_status_line_keeps_the_samples_the_hook_reads(tmp_path: Path) -> None:
    resets_at = time.time() + 7200
    render(91, resets_at, tmp_path)
    render(91, resets_at, tmp_path)
    render(93, resets_at, tmp_path)

    kept = json.loads(usage_file().read_text())

    assert [used for _, used in kept["samples"]] == [91, 93]
    assert "93 % used" in hook()

    render(2, resets_at + 18_000, tmp_path)
    assert [used for _, used in json.loads(usage_file().read_text())["samples"]] == [2]
