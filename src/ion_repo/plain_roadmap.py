"""`ion repo score --roadmap` for a person without Claude Code: the same gaps as ion-score's
roadmap, as a checklist in plain words. Each one says why it matters, where to look, what to do and
the command that proves it done; what a script can close is named first, it costs nobody's time."""

from pathlib import Path
from typing import TextIO

from ion_score import ui
from ion_score.score import Finding, Report

from ion_repo.agents import CLAUDE, agents_in
from ion_repo.config import load_config
from ion_repo.stack import ANSWERS_FILE, read_answers

SHOWN_PLACES = 5
# ion-score names Claude Code where a gap needs judgment; these readers do it themselves.
CLAUDE_WORDS = ("by judgment (Claude Code)", "by judgment (Claude, roadmap)")


class PlainOutput:
    """An output that says "by hand" where ion-score's screens say Claude Code."""

    def __init__(self, out: TextIO) -> None:
        self._out = out

    def write(self, text: str) -> int:
        for words in CLAUDE_WORDS:
            text = text.replace(words, "by hand")
        return self._out.write(text)

    def flush(self) -> None:
        self._out.flush()


def without_claude(root: Path) -> bool:
    """The repo's agents; in a repo that does not say, the person's."""
    if (root / ANSWERS_FILE).is_file() and "agents" in (answers := read_answers(root)):
        return CLAUDE not in agents_in(answers)
    agents = load_config().agents
    return agents is not None and CLAUDE not in agents


def checklist(report: Report) -> list[str]:
    items = report.roadmap()
    title = ui.paint("ion-repo roadmap", ui.FIRE, bold=True)
    lines = [f"\n  {title}  {ui.paint(_counted(len(items)), ui.GLOW, bold=True)}"]
    if scripted := sum(found.by_script for found in report.gaps):
        lines.append(
            f"  First run `ion repo fix`: it closes {scripted} more on its own, on a branch."
        )
    if not items:
        return lines
    lines.append(
        ui.paint("  The certain and the quickest first. One branch each is enough.", ui.STONE)
    )
    for number, found in enumerate(items, 1):
        lines += _item(number, found)
    lines.append(
        ui.paint(
            "\n  Not a real problem here? Say why once, it is never shown again:\n"
            '  ion repo waive <ID> --paths <file> --permanent --reason "…"',
            ui.STONE,
        )
    )
    return lines


def _counted(count: int) -> str:
    return "nothing to do by hand" if count == 0 else f"{count} to do by hand"


def _item(number: int, found: Finding) -> list[str]:
    lines = [f"\n  [ ] {number}. {found.title}  {ui.paint(found.rule, ui.EMBER, bold=True)}"]
    lines.append(ui.paint(f"      Why: {found.why}", ui.STONE_LIGHT))
    if found.confirm:
        lines.append("      Look first: the places below are only suspected.")
    lines += [f"      Where: {place}" for place in found.locations[:SHOWN_PLACES]]
    if (more := len(found.locations) - SHOWN_PLACES) > 0:
        lines.append(f"      … and {more} more: ion repo score --rule {found.rule}")
    if found.detail:
        lines.append(f"      {found.detail}")
    lines.append(ui.paint(f"      How others do it: {found.source}", ui.STONE))
    lines.append(
        ui.paint(f"      Done when this passes: ion repo score --rule {found.rule}", ui.STONE)
    )
    return lines
