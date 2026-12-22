#!/usr/bin/env python3
"""PostToolUse and UserPromptSubmit: near the end of the 5-hour usage window, Claude is told to
finish its step and keep the session's place (ion-repo#T-366).

A hook is not given the usage; the status line is, and leaves each session's samples in
`~/.local/state/ion-repo/usage/<session id>.json` (`statusline.py`, `keep_usage`): without
ion-repo's status line, this hook says nothing. It speaks at 90 %, or sooner when the pace of the
last minutes reaches the limit within 15 minutes and before the window resets, once per window.
Claude Code only.
"""

import os
import sys
import time

# Runs after every tool call: `json`, `pathlib` and `agent_io`, twice the cost of a bare `python3`,
# are imported only once the usage moved since the last look (`nothing_new`).
USAGE_DIR = os.path.join(
    os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "ion-repo", "usage"
)
SESSION_KEY = '"session_id"'
NEAR_PERCENT = 90
NEAR_MINUTES = 15
# A pace read over less than this is noise.
PACE_SPAN_SECONDS = 180
PACE_WINDOW_SECONDS = 600
# The status line redraws every few seconds: older, it no longer runs.
STALE_SECONDS = 600


def main() -> None:
    try:
        raw = sys.stdin.read()
        session = session_of(raw)
        if session and not nothing_new(session):
            speak(raw, session)
    except Exception:
        return


def session_of(raw: str) -> str:
    """The payload's session id, without parsing it; "" when it does not name a file."""
    parts = raw.partition(SESSION_KEY)[2].split('"', 2)
    session = parts[1] if len(parts) > 1 and parts[0].strip() == ":" else ""
    return "" if "/" in session or "\\" in session else session


def nothing_new(session: str) -> bool:
    """No usage kept, or none written since the last look (the status line writes once a minute at
    least)."""
    base = os.path.join(USAGE_DIR, session)
    try:
        written = os.stat(f"{base}.json").st_mtime_ns
    except OSError:
        return True
    try:
        return os.stat(f"{base}.seen").st_mtime_ns > written
    except OSError:
        return False


def speak(raw: str, session: str) -> None:
    import json
    from pathlib import Path

    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import agent_io

    payload = json.loads(raw)
    # A subagent does not pause the session.
    if agent_io.agent_of(payload) != agent_io.CLAUDE or payload.get("agent_id"):
        return
    base = Path(USAGE_DIR, session)
    Path(f"{base}.seen").write_text("", encoding="utf-8")
    warning = warn(json.loads(Path(f"{base}.json").read_text(encoding="utf-8")), time.time())
    told = Path(f"{base}.told")
    if not warning:
        return
    window, text = warning
    if told.exists() and told.read_text(encoding="utf-8") == window:
        return
    told.write_text(window, encoding="utf-8")
    hook_output = {"hookEventName": payload["hook_event_name"], "additionalContext": text}
    print(json.dumps({"hookSpecificOutput": hook_output}, ensure_ascii=False))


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
