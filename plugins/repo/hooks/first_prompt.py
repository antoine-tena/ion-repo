#!/usr/bin/env python3
"""UserPromptSubmit, two things, silent otherwise:

- at the first prompt of a session where ion-repo offers an update, shows the logo of ion-repo in
  color with the update on offer, right before Claude asks the question. `session_start.py` leaves
  the notice in `~/.local/state/ion-repo/notices/<session id>`; it is shown once, then removed;
- gives Claude Code's title the name ion-repo keeps for the session (its branch or ticket), as
  `sessionTitle`: a title the person gave is never touched (`paused.title_to_set`).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paused
import reminders

NOTICES_DIR = reminders.ION_REPO_STATE / "notices"


def notice(session_id: str) -> str:
    if not session_id or "/" in session_id:
        return ""
    path = NOTICES_DIR / session_id
    try:
        text = path.read_text(encoding="utf-8")
        path.unlink()
    except OSError:
        return ""
    return text


def main() -> None:
    answer: dict[str, object] = {}
    try:
        payload = json.load(sys.stdin)
        if text := notice(str(payload.get("session_id", ""))):
            answer["systemMessage"] = text
        if title := paused.title_to_set(payload):
            answer["hookSpecificOutput"] = {
                "hookEventName": "UserPromptSubmit",
                "sessionTitle": title,
            }
    except Exception:  # a hook never breaks a prompt
        pass
    if answer:
        print(json.dumps(answer, ensure_ascii=False))


if __name__ == "__main__":
    main()
