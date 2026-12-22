#!/usr/bin/env python3
"""PreToolUse (Edit/Write) and Stop: Claude cannot say "done" with findings it just added
(ion-repo#T-365).

Before a session's first edit of a file, its content is copied to
`~/.local/state/ion-repo/stop/<session id>/`. When Claude stops, `charter introduced` compares
each file changed since with that copy: what was added comes back to Claude, which goes on. What a
file already had is never said, nor is anything about a file the session did not edit (a merge, a
pull), nor a file written by a shell command.

It never loops: nothing while Claude is already going on because of a Stop hook
(`stop_hook_active`), and a finding is said once per session. It does nothing in a repo without
`charter.toml`, with nothing changed since the last stop, or with `stop_check: off`; and whenever
the check cannot run (no `charter`, a broken configuration, too slow), Claude stops as usual.
Claude Code only: Codex's and agy's Stop answers are not verified.
"""

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_io
import reminders

# `shutil`, `subprocess` and `tempfile` are imported where used: most runs need none of them.

STATE_DIR = reminders.ION_REPO_STATE / "stop"
KEPT_DAYS = 7
CHECKED_SUFFIXES = (".py", ".ts", ".tsx", ".vue", ".astro", ".js", ".mjs", ".css", ".java", ".md")
MAX_BYTES = 1_000_000
CHARTER_FILES = ("charter.toml", "charte.toml")
# Under the hook's own timeout (`hooks.json`), so that it gives up by itself.
TIME_BUDGET_SECONDS = 20
FOUND_EXIT = 3
SETTING = re.compile(r"^stop_check:\s*['\"]?(\w+)", re.MULTILINE)
MOVING = re.compile(r":\d+|^\s*\d+\s+")


def main() -> None:
    try:
        payload = json.load(sys.stdin)
        session = str(payload.get("session_id") or "")
        if agent_io.agent_of(payload) != agent_io.CLAUDE or not session or "/" in session:
            return
        folder = STATE_DIR / session
        if payload.get("hook_event_name") == "PreToolUse":
            record(payload, folder)
        elif payload.get("hook_event_name") == "Stop" and (reason := check(payload, folder)):
            print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    except Exception:
        return  # never in the way of an edit nor of the end of a turn


def record(payload: dict[str, Any], folder: Path) -> None:
    """The file as it is before the session's first edit of it."""
    name = (payload.get("tool_input") or {}).get("file_path") or ""
    path = Path(name)
    if path.suffix not in CHECKED_SUFFIXES or not path.is_absolute():
        return
    root = charter_root(path)
    if root is None or threshold(root) == "off":
        return
    kept = folder / f"{digest(str(path))}.json"
    if kept.exists():
        return
    before = None
    if path.is_file():
        if path.stat().st_size > MAX_BYTES:
            return
        before = path.read_text(encoding="utf-8")
    if not folder.is_dir():
        forget_old_sessions()
        folder.mkdir(parents=True, exist_ok=True)
    entry = {"path": str(path), "root": str(root), "before": before}
    entry["agent"] = str(payload.get("agent_id") or "")
    kept.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")


def check(payload: dict[str, Any], folder: Path) -> str:
    """What Claude is told instead of stopping, "" to let it stop."""
    if payload.get("stop_hook_active") or not folder.is_dir():
        return ""
    changed = changed_records(folder, subagent_running(payload))
    if not changed:
        return ""
    state = digest("".join(f"{entry['path']}\0{now}\0" for entry, now in changed))
    checked = folder / "checked"
    if checked.exists() and checked.read_text(encoding="utf-8") == state:
        return ""
    import shutil

    engine = shutil.which("charter")
    if engine is None:
        return ""
    deadline = time.monotonic() + TIME_BUDGET_SECONDS
    reports = {}
    for root in sorted({entry["root"] for entry, _ in changed}):
        entries = [entry for entry, _ in changed if entry["root"] == root]
        if report := introduced(engine, Path(root), entries, deadline - time.monotonic()):
            reports[root] = report
    checked.write_text(state, encoding="utf-8")
    if not said_now(folder / "said.json", reports):
        return ""
    listed = "\n\n".join(f"In {root}:\n{report}" for root, report in reports.items())
    return (
        "ion-repo charter: this session added these findings to files it changed (what a file "
        f"already had is left out).\n\n{listed}\n\n"
        "Each is fixed before the task is called done; a deliberate deviation is declared with "
        '`ion repo waive <RULE> --paths <file> --reason "…"`, a false alarm is told to the user. '
        "This is said once."
    )


def changed_records(folder: Path, without_subagents: bool) -> list[tuple[dict[str, Any], str]]:
    """The recorded files whose content is no longer the one kept, with its digest."""
    changed = []
    for kept in sorted(folder.glob("*.json")):
        if kept.name == "said.json":
            continue
        entry = json.loads(kept.read_text(encoding="utf-8"))
        path = Path(entry["path"])
        # A subagent still at work has its files half written.
        if (without_subagents and entry.get("agent")) or not path.is_file():
            continue
        try:
            now = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if now != entry["before"]:
            changed.append((entry, digest(now)))
    return changed


def introduced(engine: str, root: Path, entries: list[dict[str, Any]], seconds: float) -> str:
    """`charter introduced` against the kept copies; "" when nothing was added or it cannot run."""
    if seconds <= 0 or not root.is_dir():
        return ""
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory(prefix="ion-repo-stop-") as copies:
        files = []
        for entry in entries:
            path = Path(entry["path"])
            if not path.is_relative_to(root):
                continue
            files.append(str(path))
            if entry["before"] is not None:
                copy = Path(copies) / path.relative_to(root)
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_text(entry["before"], encoding="utf-8")
        bans_only = ["--bans"] if threshold(root) == "bans" else []
        try:
            done = subprocess.run(
                [engine, "introduced", *bans_only, copies, *files],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=seconds,
            )
        except (OSError, subprocess.SubprocessError):
            return ""
    return done.stdout.rstrip() if done.returncode == FOUND_EXIT else ""


def said_now(memo: Path, reports: dict[str, str]) -> bool:
    """Whether a finding was not said yet in this session; all of them are remembered."""
    found = set()
    for root, report in reports.items():
        rule = ""
        for line in report.splitlines():
            if line.startswith("  ["):
                rule = line.strip()
            elif line.strip():
                found.add(f"{root}\t{rule}\t{MOVING.sub('', line).strip()}")
    said = set(json.loads(memo.read_text(encoding="utf-8"))) if memo.exists() else set()
    if not found - said:
        return False
    memo.write_text(json.dumps(sorted(said | found), ensure_ascii=False), encoding="utf-8")
    return True


def subagent_running(payload: dict[str, Any]) -> bool:
    return any(
        task.get("type") == "subagent" and task.get("status") == "running"
        for task in payload.get("background_tasks") or []
    )


def charter_root(path: Path) -> Path | None:
    """The root of `path`'s repo when it has a charter, without running git."""
    for folder in path.parents:
        if (folder / ".git").exists():
            return folder if any((folder / name).is_file() for name in CHARTER_FILES) else None
    return None


def threshold(root: Path) -> str:
    """The repo's `stop_check` answer: `all` (default), `bans` or `off`."""
    try:
        found = SETTING.search((root / ".copier-answers.yml").read_text(encoding="utf-8"))
    except OSError:
        return "all"
    return found[1] if found else "all"


def forget_old_sessions() -> None:
    import shutil

    limit = time.time() - KEPT_DAYS * 86_400
    for folder in STATE_DIR.glob("*"):
        if folder.is_dir() and os.path.getmtime(folder) < limit:
            shutil.rmtree(folder, ignore_errors=True)


def digest(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()[:16]


if __name__ == "__main__":
    main()
