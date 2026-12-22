"""The project's instructions follow its agents (`ion repo set agents=…`).

`CLAUDE.md` and `AGENTS.md` belong to the project once written: Copier never writes them again,
and would leave the repo map a project filled in under a name its agents do not read. So the text
moves: into `AGENTS.md` when another agent joins or replaces Claude Code (`CLAUDE.md` then only
imports it), back into `CLAUDE.md` when Claude Code is alone again. A file the project keeps as its
own (`kept`, frozen, or an `AGENTS.md` written before) is never overwritten: a note says what is
left to do by hand.
"""

import re
from collections.abc import Collection, Mapping
from pathlib import Path

from ion_repo.agents import CLAUDE_ALONE, agents_in
from ion_repo.migrations import committed

CLAUDE_FILE, AGENTS_FILE, GEMINI_FILE = "CLAUDE.md", "AGENTS.md", "GEMINI.md"
# What the template writes in the files that only import AGENTS.md (a test holds them to it).
CLAUDE_IMPORT = "@AGENTS.md"
CLAUDE_POINTER = f"""\
{CLAUDE_IMPORT}

## Claude Code

The skills (`/repo:…`), the hooks and the status line come from ion-repo's plugins
(`.claude/settings.json`). Here, only what Claude Code alone needs; the rest goes in `AGENTS.md`.
"""
GEMINI_POINTER = "@./AGENTS.md\n"
POINTERS = {"claude": (CLAUDE_FILE, CLAUDE_POINTER), "gemini": (GEMINI_FILE, GEMINI_POINTER)}
# Where AGENTS.md sends every agent to the rules, up to the next section.
RULES_SECTION = re.compile(r"^## Rules of the repo\n.*?(?=^## |\Z)", re.MULTILINE | re.DOTALL)
FIRST_SECTION = re.compile(r"^## ", re.MULTILINE)


def follow_agents(
    root: Path,
    previous: Mapping[str, object],
    current: Mapping[str, object],
    spared: Collection[str],
) -> list[str]:
    """After Copier, the instructions under the names the repo's agents read; returns what was
    done, or left to do."""
    before, after = agents_in(previous), agents_in(current)
    if before == after:
        return []
    if before == CLAUDE_ALONE:
        notes = _into_agents_file(root, spared, keeps_claude="claude" in after)
    elif after == CLAUDE_ALONE:
        notes = _into_claude_file(root, spared)
    else:
        notes = _drop_pointer(root, "claude", spared) if "claude" not in after else []
    if "gemini" in before and "gemini" not in after:
        notes += _drop_pointer(root, "gemini", spared)
    return notes + _unlinked(root, after)


def _into_agents_file(root: Path, spared: Collection[str], *, keeps_claude: bool) -> list[str]:
    text = committed(root, CLAUDE_FILE)
    if text is None:
        return []
    taken = committed(root, AGENTS_FILE) is not None
    if taken or CLAUDE_FILE in spared or AGENTS_FILE in spared:
        (root / CLAUDE_FILE).write_text(text)
        return [
            f"{CLAUDE_FILE} left as it is: move by hand into {AGENTS_FILE} what every agent needs"
        ]
    target = root / AGENTS_FILE
    section = RULES_SECTION.search(target.read_text())
    target.write_text(_with_rules(text, section.group(0) if section else ""))
    if keeps_claude:
        (root / CLAUDE_FILE).write_text(CLAUDE_POINTER)
        return [f"{CLAUDE_FILE} moved to {AGENTS_FILE}, which it now imports"]
    (root / CLAUDE_FILE).unlink(missing_ok=True)
    return [f"{CLAUDE_FILE} moved to {AGENTS_FILE}"]


def _into_claude_file(root: Path, spared: Collection[str]) -> list[str]:
    text = committed(root, AGENTS_FILE)
    if text is None:
        return []
    own = committed(root, CLAUDE_FILE)
    if AGENTS_FILE in spared or CLAUDE_FILE in spared:
        (root / AGENTS_FILE).write_text(text)
        if own is not None:
            (root / CLAUDE_FILE).write_text(own)
        return [f"{AGENTS_FILE} left as it is: Claude Code reads it only through {CLAUDE_FILE}"]
    text = RULES_SECTION.sub("", text)
    if own is not None and (extra := _own_lines(own)):
        text = f"{text.rstrip()}\n\n{extra}\n"
    (root / CLAUDE_FILE).write_text(text)
    (root / AGENTS_FILE).unlink(missing_ok=True)
    return [f"{AGENTS_FILE} moved back to {CLAUDE_FILE}"]


def _with_rules(text: str, section: str) -> str:
    """The rules' section before the first one of the project's own text."""
    first = FIRST_SECTION.search(text)
    if first is None:
        return f"{text.rstrip()}\n\n{section.rstrip()}\n" if section else text
    return text[: first.start()] + section + text[first.start() :]


def _own_lines(pointer: str) -> str:
    """What the project added to the `CLAUDE.md` that only imported `AGENTS.md`."""
    heading, _, stock = CLAUDE_POINTER.removeprefix(CLAUDE_IMPORT).strip().partition("\n\n")
    own = pointer.replace(CLAUDE_IMPORT, "", 1).replace(stock, "", 1).strip()
    return "" if own == heading else re.sub(r"\n{3,}", "\n\n", own)


def _drop_pointer(root: Path, agent: str, spared: Collection[str]) -> list[str]:
    """The file that only imported `AGENTS.md` goes with its agent; one the project wrote in
    stays."""
    name, stock = POINTERS[agent]
    text = committed(root, name)
    if text is None:
        return []
    if name in spared or text.strip() != stock.strip():
        (root / name).write_text(text)
        return [f"{name} holds the project's own lines: move them to {AGENTS_FILE}, then delete it"]
    (root / name).unlink(missing_ok=True)
    return []


def _unlinked(root: Path, agents: Collection[str]) -> list[str]:
    """A file of before the change that an agent reads instead of `AGENTS.md`."""
    if not (root / AGENTS_FILE).is_file():
        return []
    return [
        f"{name} does not import {AGENTS_FILE}: add the line `{stock.splitlines()[0]}` to it"
        for agent, (name, stock) in POINTERS.items()
        if agent in agents
        and (root / name).is_file()
        and AGENTS_FILE not in (root / name).read_text()
    ]
