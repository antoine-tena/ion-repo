"""The coding agents a person uses, or none: asked once per machine, then the `agents` answer of
each repo ion-repo creates or adopts.

Claude Code alone is the default, and what every repo of before the question has: instructions in
`CLAUDE.md`, nothing else. Any other answer gets `AGENTS.md`, the file Codex, Cursor and Copilot
read; Claude Code's `CLAUDE.md` and Gemini CLI's `GEMINI.md` then only import it. Without an agent,
`AGENTS.md` is the page a person reads.
"""

import shutil
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path

from ion_score import ui

from ion_repo import palette
from ion_repo.config import AGENTS, CLAUDE, UserConfig, config_path, save_config
from ion_repo.shell import KilnError

CLAUDE_ALONE = (CLAUDE,)
NO_AGENT = "none"
LABELS = {
    "claude": "Claude Code",
    "codex": "Codex",
    "cursor": "Cursor",
    "gemini": "Gemini CLI",
    "copilot": "GitHub Copilot",
}
# The command that opens each agent in the repo.
COMMANDS = {
    "claude": "claude",
    "codex": "codex",
    "cursor": "cursor .",
    "gemini": "gemini",
    "copilot": "copilot",
}
# What an existing repo shows of the agents its team uses. `AGENTS.md` is read by several: Codex
# stands for them, it has no file of its own.
MARKERS = (
    ("codex", "AGENTS.md"),
    ("codex", ".codex"),
    ("cursor", ".cursor"),
    ("cursor", ".cursorrules"),
    ("gemini", "GEMINI.md"),
    ("gemini", ".gemini"),
    ("copilot", ".github/copilot-instructions.md"),
)


def parse_agents(names: Sequence[str]) -> tuple[str, ...]:
    """Known agents, each once, in ion-repo's order; `none` alone, or nothing: no agent."""
    given = {name.strip().lower() for name in names if name.strip()}
    if given == {NO_AGENT}:
        return ()
    if unknown := sorted(given - set(AGENTS)):
        raise KilnError(
            f"agents: {', '.join(unknown)}? Several of {', '.join(AGENTS)}, or {NO_AGENT} alone"
        )
    return tuple(agent for agent in AGENTS if agent in given)


def agents_in(answers: Mapping[str, object]) -> tuple[str, ...]:
    """The agents of a repo, from its answers; Claude Code when it never said."""
    declared = answers.get("agents")
    return parse_agents([str(a) for a in declared]) if isinstance(declared, list) else CLAUDE_ALONE


def uses_claude(config: UserConfig) -> bool:
    return config.agents is None or CLAUDE in config.agents


def described(agents: Sequence[str]) -> str:
    return ", ".join(agents) or NO_AGENT


def installed_agents() -> tuple[str, ...]:
    """What the question proposes: Claude Code when it is there or when nothing is, otherwise the
    agents found on the machine."""
    found = tuple(a for a in AGENTS if shutil.which(COMMANDS[a].split()[0]) is not None)
    return CLAUDE_ALONE if CLAUDE in found or not found else found


def ask_agents(ask: Callable[[str], str] = input) -> tuple[str, ...]:
    """A numbered menu where several choices hold (`1,3`); Enter takes what the machine has."""
    default = installed_agents()
    print(f"\n{ui.paint('Which coding agents do you use?', bold=True)}")
    for number, agent in enumerate(AGENTS, start=1):
        mark = ui.paint("  (default)", ui.STONE) if agent in default else ""
        print(f"  {ui.paint(str(number), palette.CHOICE)}  {LABELS[agent]}{mark}")
    print(f"  {ui.paint('0', palette.CHOICE)}  None: I work without an agent")
    numbers = {str(number): agent for number, agent in enumerate(AGENTS, start=1)}
    numbers["0"] = NO_AGENT
    while True:
        reply = ask(f"One or several, separated by commas [{described(default)}]: ")
        names = [name.strip() for name in reply.split(",") if name.strip()]
        if not names:
            return default
        try:
            return parse_agents([numbers.get(name, name) for name in names])
        except KilnError as error:
            print(error)


def ensure_agents(config: UserConfig) -> UserConfig:
    """Asked once, then kept in the machine settings; outside a terminal nothing is asked nor
    kept, and Claude Code stays the default."""
    if config.agents is not None or not sys.stdin.isatty():
        return config
    updated = replace(config, agents=ask_agents())
    save_config(updated)
    print(f"Agents saved in {config_path()} (change: ion repo set --global agents=…).")
    return updated


def agents_found(root: Path) -> set[str]:
    """The agents an existing repo is already set up for, beside the person's."""
    return {agent for agent, marker in MARKERS if (root / marker).exists()}
