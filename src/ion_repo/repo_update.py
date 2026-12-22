"""The update of a repo, offered after a command typed in a terminal.

Unlike `tool_update.py`, this also runs when ion-repo itself is installed from a checkout: any
command typed by hand in a repo behind the latest release ends by offering `ion repo update`, at
the pace of `update-reminders` (default weekly). A yes runs the update in a worktree and merges
it when the checks pass; a conflict sends the user to `/repo:update`.

State: `~/.local/state/ion-repo/repo-update.json`.
"""

import json
import subprocess
import time
from pathlib import Path
from typing import Any

from ion_score import ui

from ion_repo import config, fleet, tool_update, update
from ion_repo.stack import ANSWERS_FILE, read_answers
from ion_repo.versions import latest_release, release_version

STATE_PATH = Path("repo-update.json")  # in `config.state_dir()`
SILENT_COMMANDS = tool_update.SILENT_COMMANDS | frozenset({"update", "new", "adopt"})
REMINDER_DELAYS = {
    "each": 0,
    "daily": tool_update.CHECK_INTERVAL,
    "weekly": tool_update.REFUSAL_DELAY,
}
REMINDER_LABELS = {
    "each": "next time",
    "daily": "tomorrow",
    "weekly": "in a week",
}
# The hook's opt-outs, `kiln.` before ion-repo 0.4.15.
UPDATE_CHECK_GIT_CONFIGS = ("ion-repo.update-check", "kiln.update-check")

State = dict[str, Any]


def load() -> State:
    try:
        loaded = json.loads((config.state_dir() / STATE_PATH).read_text())
    except OSError, ValueError:
        return {}
    return loaded if isinstance(loaded, dict) else {}


def save(state: State) -> None:
    try:
        path = config.state_dir() / STATE_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, indent=2))
    except OSError:
        pass


def should_check(command: str | None) -> bool:
    return command not in SILENT_COMMANDS and tool_update.is_interactive_terminal()


def find_repo(cwd: Path | None = None) -> tuple[Path, str] | None:
    """The ion-repo-generated repo containing `cwd` and its `_commit`; None for a worktree (its
    work is on another branch), a repo left at an old release on purpose or opted out."""
    start = (cwd or Path.cwd()).resolve()
    root = next((place for place in (start, *start.parents) if (place / ".git").exists()), None)
    if root is None or not (root / ".git").is_dir() or not (root / ANSWERS_FILE).is_file():
        return None
    answers = read_answers(root)
    source = str(answers.get("_src_path", ""))
    if not any(marker in source for marker in fleet.ION_REPO_SOURCE_MARKERS):
        return None
    if _is_frozen(root) or _is_opted_out(root):
        return None
    return root, str(answers.get("_commit", ""))


def _is_frozen(root: Path) -> bool:
    settings = config.load_config()
    frozen = {(settings.code_dir / repo).resolve() for repo in settings.frozen_repos}
    return root in frozen or (root / fleet.FROZEN_MARKER).exists()


def _is_opted_out(root: Path) -> bool:
    for key in UPDATE_CHECK_GIT_CONFIGS:
        result = subprocess.run(
            ["git", "config", "--get", key], cwd=root, capture_output=True, text=True, check=False
        )
        if result.stdout.strip().lower() == "false":
            return True
    return False


def cached_latest_release(state: State, now: float) -> str | None:
    """The latest release, asking GitHub at most once a day."""
    if now - float(state.get("checked", 0)) >= tool_update.CHECK_INTERVAL:
        state["checked"] = now
        state["latest"] = latest_release()
    latest = state.get("latest")
    return latest if isinstance(latest, str) else None


def is_repo_late(commit: str, tag: str) -> bool:
    available = release_version(tag)
    if available is None:
        return False
    current = release_version(commit)
    return current is None or current < available


def reminder_pace() -> str:
    pace = config.load_config().update_reminders
    return pace if pace in REMINDER_DELAYS else config.DEFAULT_UPDATE_PACE


def is_due(state: State, root: Path, now: float) -> bool:
    """The question is spaced from the last time, whichever release it was about."""
    entry = state.get("repos", {}).get(str(root), {})
    if not isinstance(entry, dict) or "asked_at" not in entry:
        return True
    return now - float(entry["asked_at"]) >= REMINDER_DELAYS[reminder_pace()]


def _apply_update(root: Path, tag: str) -> None:
    prepared = fleet.prepare_one(root, allow_major=False)
    if prepared.worktree.exists() and (conflicted := update.conflicted_files(prepared.worktree)):
        ui.note(
            f"Conflicts in {', '.join(conflicted)} ({prepared.worktree}): "
            "run /repo:update in Claude Code to resolve them."
        )
        return
    if prepared.is_clean:
        outcome = fleet.merge_prepared(prepared)
        if outcome.startswith("merged into "):
            ui.success(f"{root.name} updated to {tag} ({outcome}).")
        else:
            ui.error(outcome)
        return
    if prepared.outcome == "already up to date":
        ui.note(f"{root.name}: {prepared.outcome}.")
        return
    ui.error(f"{root.name}: {prepared.outcome}")


def offer(command: str | None, *, cwd: Path | None = None, now: float | None = None) -> None:
    """After a command in a repo behind the latest release: offers `ion repo update`."""
    if not should_check(command):
        return
    repo = find_repo(cwd)
    if repo is None:
        return
    root, commit = repo
    now = time.time() if now is None else now
    state = load()
    tag = cached_latest_release(state, now)
    if tag is None or not is_repo_late(commit, tag) or not is_due(state, root, now):
        save(state)
        return
    print()
    ui.note(f"{root.name} follows ion-repo {commit or '?'}, {tag} is available.")
    try:
        answer = input("Run ion repo update now? [Y/n] ").strip().lower()
    except EOFError, KeyboardInterrupt:
        answer = "n"
        print()
    # A yes counts too: an update that stops on a conflict must not be offered at each command.
    repos = state.setdefault("repos", {})
    if isinstance(repos, dict):
        repos[str(root)] = {"asked_at": now}
    save(state)
    if answer in ("", "y", "yes", "o", "oui"):
        _apply_update(root, tag)
        return
    when = REMINDER_LABELS[reminder_pace()]
    ui.note(f"Offered again {when}. Never: export {tool_update.OPT_OUT_VARIABLE}=1.")
