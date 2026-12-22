#!/usr/bin/env python3
"""Reminders: when to ask again whether to update ion-repo (the tool, or a repo) or the other Ion
tools (`ion-tools`), or whether the person wants to change the look of the chat and the status
line (`look`).

Each question has a key (`tool`, `ion-tools`, `look`, or the root of a repo). An update question
is asked at the first session where it applies, then, after each "no", again after 5, 10, 30 and
50 sessions in the place where it is asked: staying behind costs something. A question of taste
is no update: asked once, then again only when what it offers grows (its version in `NEWS`),
whatever the answer; "never" closes either for good.

State: `~/.local/state/ion-repo/reminders.json` (`rappels.json` before kiln 0.4, migrated; kiln's
folder of before ion-repo 0.4.15 moved in at the first session start). Answers,
given by Claude after the question: `python3 reminders.py yes|no|never <key>`.
"""

import contextlib
import json
import os
import sys
from pathlib import Path
from typing import Any

STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
ION_REPO_STATE = STATE_DIR / "ion-repo"
LEGACY_STATE_NAME = "kiln"  # before ion-repo 0.4.15
STATE_PATH = ION_REPO_STATE / "reminders.json"
LEGACY_STATE_PATH = ION_REPO_STATE / "rappels.json"
SCRIPT = f'python3 "{Path(__file__).resolve()}"'

ANSWERS = ("yes", "no", "never")
# Answers of kiln 0.3, still accepted.
LEGACY_ANSWERS = {"oui": "yes", "non": "no", "jamais": "never"}
DELAYS = (5, 10, 30, 50)
# Least time between two asks of one update question, by the machine's `update_reminders`.
DAY = 24 * 60 * 60
PACES = {"each": 0, "daily": DAY, "weekly": 7 * DAY}
DEFAULT_PACE = "weekly"
TOOL_KEY = "tool"
LOOK_KEY = "look"
ION_TOOLS_KEY = "ion-tools"
# Questions of taste, by version of what they offer: asked again only when it grows.
NEWS = {LOOK_KEY: 2}

State = dict[str, Any]
Question = dict[str, Any]


def move_legacy_state() -> None:
    """kiln's state (before ion-repo 0.4.15) moved into ion-repo's, but for what is there already.

    Read at the call, not at import: a test's `XDG_STATE_HOME` is set after."""
    base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    merge_dir(base / LEGACY_STATE_NAME, base / "ion-repo")


def merge_dir(legacy: Path, current: Path) -> None:
    if not legacy.is_dir() or legacy.is_symlink():
        return
    current.mkdir(parents=True, exist_ok=True)
    for entry in legacy.iterdir():
        target = current / entry.name
        if target.is_dir() and entry.is_dir():
            merge_dir(entry, target)
        elif not target.exists():
            with contextlib.suppress(OSError):
                entry.replace(target)
    with contextlib.suppress(OSError):
        legacy.rmdir()  # only when empty: a file of both places stays in the old one


def load() -> State:
    move_legacy_state()
    for path in (STATE_PATH, LEGACY_STATE_PATH):
        try:
            loaded = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        return migrate(loaded if isinstance(loaded, dict) else {})
    return {"questions": {}}


def migrate(state: State) -> State:
    """Brings an older state to the current format.

    kiln 0.3 kept questions by kind (`maj:<key>`, `adoption:<key>`) with French fields, and
    before that the update questions alone, at the root.
    """
    if "questions" not in state or not isinstance(state["questions"], dict):
        state = {
            "questions": {
                f"maj:{key}": entry for key, entry in state.items() if isinstance(entry, dict)
            }
        }
    questions: dict[str, Question] = {}
    for key, entry in state["questions"].items():
        if not isinstance(entry, dict):
            continue
        kind, colon, rest = key.partition(":")
        if colon and kind == "adoption":
            continue
        if colon and kind == "maj":
            key = TOOL_KEY if rest == "outil" else rest
        questions[key] = {
            "sessions": int(entry.get("sessions") or 0),
            "refusals": int(entry.get("refusals", entry.get("refus")) or 0),
            "next": int(entry.get("next", entry.get("prochaine")) or 0),
        }
        if entry.get("never") or entry.get("jamais"):
            questions[key]["never"] = True
        if "asked" in entry:
            questions[key]["asked"] = int(entry["asked"])
        if "silent" in entry:
            questions[key]["silent"] = str(entry["silent"])
        if "version" in entry:
            questions[key]["version"] = int(entry["version"])
    return {"questions": questions}


def save(state: State) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False))


def question(state: State, key: str) -> Question:
    questions = state.setdefault("questions", {})
    entry: Question = questions.setdefault(key, {"sessions": 0, "refusals": 0, "next": 0})
    return entry


def count_session(state: State, key: str) -> Question:
    """One more session where the question is asked; once per session start."""
    entry = question(state, key)
    entry["sessions"] += 1
    return entry


def is_due(state: State, key: str) -> bool:
    entry = question(state, key)
    if entry.get("never"):
        return False
    if key in NEWS:
        return int(entry.get("version", 0)) < NEWS[key]
    return int(entry["sessions"]) >= int(entry["next"])


def is_spaced(state: State, key: str, pace: str, now: float) -> bool:
    """Was this question last put long enough ago? A clock set back never silences it."""
    elapsed = now - int(question(state, key).get("asked", 0))
    return elapsed < 0 or elapsed >= PACES.get(pace, PACES[DEFAULT_PACE])


def mark_asked(state: State, key: str, now: float) -> None:
    question(state, key)["asked"] = int(now)


def delays(key: str) -> tuple[int, ...]:
    return DELAYS


def is_long_refusal(state: State, key: str) -> bool:
    return int(question(state, key)["refusals"]) >= len(delays(key))


def record(state: State, key: str, verdict: str) -> None:
    entry = question(state, key)
    if key in NEWS:
        entry["version"] = NEWS[key]
    if verdict == "yes":
        entry["refusals"] = 0
        entry["next"] = 0
        return
    entry["refusals"] += 1
    if verdict == "never":
        entry["never"] = True
        return
    pace = delays(key)
    entry["next"] = entry["sessions"] + pace[min(entry["refusals"], len(pace)) - 1]


def main(arguments: list[str]) -> None:
    # kiln 0.3 passed a kind: `relances.py non maj outil`.
    if len(arguments) == 3 and arguments[1] in ("maj", "update"):
        arguments = [arguments[0], TOOL_KEY if arguments[2] == "outil" else arguments[2]]
    if len(arguments) == 2:
        arguments[0] = LEGACY_ANSWERS.get(arguments[0], arguments[0])
    if len(arguments) != 2 or arguments[0] not in ANSWERS:
        sys.exit(f"usage: reminders.py {'|'.join(ANSWERS)} <key>")
    verdict, key = arguments
    state = load()
    record(state, key, verdict)
    save(state)


if __name__ == "__main__":
    main(sys.argv[1:])
