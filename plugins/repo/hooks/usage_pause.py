#!/usr/bin/env python3
"""PostToolUse and UserPromptSubmit: near the end of the 5-hour usage window, Claude is told to
finish its step and keep the session's place (ion-repo#T-366).

A hook is not given the usage; the status line is, and leaves each session's samples in
`~/.local/state/ion-repo/usage/<session id>.json` (`statusline.py`, `keep_usage`): without
ion-repo's status line, this hook says nothing. It speaks at 90 %, or sooner when the pace of the
last minutes reaches the limit within 15 minutes and before the window resets, once per window.
Claude Code only.
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_io
import reminders

USAGE_DIR = reminders.ION_REPO_STATE / "usage"
NEAR_PERCENT = 90
NEAR_MINUTES = 15
# A pace read over less than this is noise.
PACE_SPAN_SECONDS = 180
PACE_WINDOW_SECONDS = 600
# The status line redraws every few seconds: older, it no longer runs.
STALE_SECONDS = 600


def main() -> None:
    try:
        payload = json.load(sys.stdin)
        session = str(payload.get("session_id") or "")
        if agent_io.agent_of(payload) != agent_io.CLAUDE or not session or "/" in session:
            return
        # A subagent does not pause the session.
        if payload.get("agent_id"):
            return
        usage = USAGE_DIR / f"{session}.json"
        if not usage.exists():
            return
        warning = warn(json.loads(usage.read_text(encoding="utf-8")), time.time())
        told = USAGE_DIR / f"{session}.told"
        if not warning:
            return
        window, text = warning
        if told.exists() and told.read_text(encoding="utf-8") == window:
            return
        told.write_text(window, encoding="utf-8")
        hook_output = {"hookEventName": payload["hook_event_name"], "additionalContext": text}
        print(json.dumps({"hookSpecificOutput": hook_output}, ensure_ascii=False))
    except Exception:
        return


def warn(record: dict, now: float) -> tuple[str, str] | None:
    """The window (its reset) and what to say of it, None while there is room."""
    resets_at = float(record["resets_at"])
    samples = record["samples"]
    used = float(samples[-1][1])
    if now - float(record["at"]) > STALE_SECONDS or now >= resets_at:
        return None
    minutes = minutes_left(samples, used, now)
    soon = minutes is not None and minutes <= NEAR_MINUTES and now + minutes * 60 < resets_at
    if used < NEAR_PERCENT and not soon:
        return None
    pace = f" (the limit in about {max(minutes, 1):.0f} min at this pace)" if soon else ""
    reset = time.strftime("%H:%M", time.localtime(resets_at))
    text = (
        f"ion-repo [USAGE-LIMIT]: the 5-hour usage window is {used:.0f} % used and resets at "
        f"{reset}{pace}. Work stops at the limit: the step under way is finished and committed on "
        'its branch, the session\'s place is kept with /repo:pause (`ion repo pause "<the work>" '
        '--next "<the next step>"`), the user is told, and nothing new is started before the reset.'
    )
    return f"{resets_at:.0f}", text


def minutes_left(samples: list, used: float, now: float) -> float | None:
    """Until 100 % at the pace of the last minutes; None without a long enough or rising pace."""
    recent = [one for one in samples if now - float(one[0]) <= PACE_WINDOW_SECONDS]
    if not recent:
        return None
    since, then = float(recent[0][0]), float(recent[0][1])
    if now - since < PACE_SPAN_SECONDS or used <= then:
        return None
    return (100 - used) / (used - then) * (now - since) / 60


if __name__ == "__main__":
    main()
