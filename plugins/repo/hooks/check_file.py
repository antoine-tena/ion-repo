#!/usr/bin/env python3
"""PostToolUse (Edit/Write, apply_patch): checks each edited file, to see the violation right away.

ruff for a .py (the nearest `.venv/bin/ruff` going up), ESLint with cache for a .ts/.vue/.js
(the nearest `node_modules/.bin/eslint`), then the repo's charter: `charter file`, the bans on
the edited file alone (ratchets and floors run at commit and in CI), if it has a `charter.toml`
(`charte.toml` before kiln 0.4), otherwise the script named by
`ION_REPO_CHARTER_SCRIPT` (`PROJET_CHARTE` before 0.4; path relative to the root of the repo) in its
`.claude/settings.json`. Unused and undefined names are left out of ruff and ESLint: between two
edits of one change (an import added, its use next) they are false, and the commit and the checks
still report them. A charter violation is reported once, then again when it changes:
ongoing debt does not repeat its report at every edit. Works in a worktree too. Exit 2 = the
report is sent back to the agent; without the tool installed, stay quiet.
"""

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import agent_io
import paused
import score_cache

TICKET_HEADING = re.compile(r"^#{1,3}\s+(\S+#T-\d+|T-\d+)\s+·\s+(.+)$")
STATUS_IN_PROGRESS = re.compile(
    r"^-\s+\*\*Status\*\*:\s*in progress(?:\s+[—-]+\s+branch\s+([^,\s]+))?", re.IGNORECASE
)

ESLINT_SUFFIXES = (".ts", ".vue", ".js", ".mjs")
CHARTER_SUFFIXES = (".py", ".ts", ".vue", ".js", ".mjs", ".css")
# End of the useful report: the rest lists unverified rules, noise at every edit (the engine
# before kiln 0.4.0 listed them all; today's counts them in one line).
LEGACY_REPORT_END = "\nRègles de CLAUDE.md non vérifiées"
CHARTER_FILES = ("charter.toml", "charte.toml")
# What the other half of a change settles: a name not used yet, or not defined yet.
RUFF_HALF_DONE = re.compile(r":\d+:\d+: F(?:401|821) ")
RUFF_FINDING = re.compile(r":\d+:\d+: ")
ESLINT_HALF_DONE = {
    "no-undef",
    "no-unused-vars",
    "@typescript-eslint/no-unused-vars",
    "unused-imports/no-unused-imports",
    "unused-imports/no-unused-vars",
    "vue/no-undef-components",
    "vue/no-unused-components",
}


def find_upward(start: Path, relative: str) -> Path | None:
    for folder in [start, *start.parents]:
        if (folder / relative).exists():
            return folder / relative
    return None


def lint_command(path: Path) -> tuple[list[str], Path] | None:
    if path.suffix == ".py":
        ruff = find_upward(path.parent, ".venv/bin/ruff")
        if ruff:
            return (
                [str(ruff), "check", "--quiet", "--output-format", "concise", str(path)],
                ruff.parents[2],
            )
    if path.suffix in ESLINT_SUFFIXES:
        eslint = find_upward(path.parent, "node_modules/.bin/eslint")
        if eslint:
            project = eslint.parents[2]
            cache = str(project / "node_modules/.cache/eslint-hook")
            options = ["--no-color", "--cache", "--cache-location", cache]
            return ([str(eslint), *options, str(path)], project)
    return None


def git_root(path: Path) -> Path | None:
    top = subprocess.run(
        ["git", "-C", str(path.parent), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    return Path(top) if top else None


def charter_command(path: Path) -> tuple[list[str], Path] | None:
    if path.suffix not in CHARTER_SUFFIXES:
        return None
    top = git_root(path)
    if not top:
        return None
    if any((top / name).exists() for name in CHARTER_FILES):
        # `charter` comes with ion-repo (uv tool install ion-repo) and checks the edited file only;
        # `charte`, its name before 0.4.0, only knows the whole repo.
        if engine := shutil.which("charter"):
            return ([engine, "file", str(path)], top)
        engine = shutil.which("charte")
        return ([engine], top) if engine else None
    script = (
        os.environ.get("ION_REPO_CHARTER_SCRIPT")
        or os.environ.get("KILN_CHARTER_SCRIPT")
        or os.environ.get("PROJET_CHARTE")
    )
    if not script or not (top / script).exists():
        return None
    return ([sys.executable, str(top / script)], top)


def final_state_report(linter: str, report: str) -> str:
    """The linter's report without the findings of a half-done change, "" when no error is left.

    Read from the printed text: an `--ignore` of ruff would make `RUF100` report each `noqa`.
    """
    if linter == "ruff":
        lines = report.splitlines()
        kept = [line for line in lines if not RUFF_HALF_DONE.search(line)]
        if len(kept) == len(lines):
            return report
        return "\n".join(kept) if any(map(RUFF_FINDING.search, kept)) else ""
    if linter != "eslint":
        return report
    lines = report.splitlines()
    kept = [line for line in lines if not (set(line.split()[-1:]) & ESLINT_HALF_DONE)]
    if len(kept) == len(lines):
        return report
    if not any(line.split()[1:2] == ["error"] for line in kept):
        return ""
    # The totals count what was left out.
    return "\n".join(
        line for line in kept if not line.startswith("✖ ") and "potentially fixable" not in line
    )


def failure_report(command: tuple[list[str], Path] | None) -> str:
    if not command:
        return ""
    argv, cwd = command
    completed = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=60)
    if completed.returncode == 0:
        return ""
    report = completed.stdout + completed.stderr
    if argv[1:2] == ["file"] and report.startswith("charter: checks a repo"):
        # A `charter` older than `charter file` prints its usage: the whole repo, then.
        return failure_report((argv[:1], cwd))
    if LEGACY_REPORT_END in report:
        report = report.split(LEGACY_REPORT_END)[0]
    return final_state_report(Path(argv[0]).name, report.strip()).strip()


def is_new_charter_report(report: str, edited: Path) -> bool:
    """A violation already reported (ongoing debt) is not repeated at every edit.

    The signature ignores digits, which move with every line written; a new offending file or a
    new broken rule changes it, and the report comes back.
    """
    signature = "\n".join(
        sorted({"".join(c for c in line if not c.isdigit()) for line in report.splitlines()})
    )
    memo = (
        Path(tempfile.gettempdir())
        / f"charte-hook-{hashlib.sha1(str(edited).encode()).hexdigest()[:12]}"
    )
    previous = memo.read_text(encoding="utf-8") if memo.exists() else ""
    memo.write_text(signature, encoding="utf-8")
    return signature != previous


def checked(file_path: str) -> str:
    """The report of one edited file, "" when it has nothing to say."""
    if "node_modules" in file_path or not os.path.isfile(file_path):
        return ""
    path = Path(file_path)
    charter = charter_command(path)
    charter_report = failure_report(charter)
    if charter and not is_new_charter_report(charter_report, path.resolve()):
        charter_report = ""
    reports = [r for r in (failure_report(lint_command(path)), charter_report) if r]
    if not reports:
        return ""
    return f"Check failed after editing {file_path}:\n\n" + "\n\n".join(reports)


def _git_branch(cwd: Path) -> str:
    done = subprocess.run(
        ["git", "-C", str(cwd), "branch", "--show-current"],
        capture_output=True,
        text=True,
        check=False,
    )
    return done.stdout.strip() if done.returncode == 0 else ""


def _name_from_backlog(call: agent_io.Call, file_path: str) -> None:
    """When `/repo:backlog start` marks a ticket in progress on a work branch, name the session."""
    if not call.session_id or call.agent_id:  # a subagent never renames its parent's session
        return
    path = Path(file_path)
    if not path.is_file() or path.suffix != ".md":
        return
    is_ticket = path.parent.name == "tickets" and path.parent.parent.name == "backlog"
    is_legacy = path.name == "backlog.md" and path.parent.name == "backlog"
    if not is_ticket and not is_legacy:
        return
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return
    git_branch = _git_branch(path.parent)
    ticket_id, title = "", ""
    for line in lines:
        if heading := TICKET_HEADING.match(line.strip()):
            ticket_id, title = heading.group(1), heading.group(2).strip()
            continue
        if ticket_id and (status := STATUS_IN_PROGRESS.match(line.strip())):
            branch = status.group(1) or git_branch
            # Another session's ticket, edited from here: not what this session works on.
            if git_branch and branch != git_branch:
                continue
            if branch and branch not in paused.SHARED_BRANCHES:
                name = f"{ticket_id}: {title.removesuffix('...')}"
                paused.auto_name(call.session_id, name, path.parent, branch, call.transcript_path)
                return


def refresh_score(paths: list[str]) -> None:
    """Keep the cached ion-repo score fresh after edits in a git repo."""
    seen: set[Path] = set()
    for raw in paths:
        if "node_modules" in raw or not os.path.isfile(raw):
            continue
        if (root := git_root(Path(raw))) and root not in seen:
            seen.add(root)
            score_cache.refresh_async(str(root), force=True)


call = agent_io.read()
for path in call.paths:
    _name_from_backlog(call, path)
found = [text for path in call.paths if (text := checked(path))]
refresh_score(call.paths)
if found:
    agent_io.report(call, "\n\n".join(found))
