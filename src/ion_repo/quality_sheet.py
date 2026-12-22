"""The quality sheet of a release note (ion-repo#T-220): what the grid holds and how fast it
scores, written by `ion repo version cut`. A figure nothing measures yet says so: precision,
recall and crashes need the labelled corpus, which does not exist.
"""

import re
import time
import urllib.request
from pathlib import Path

from ion_score.model import load_rules
from ion_score.score import score_repo
from ion_score.versions import installed_version as grid_version

# Read back by `tool_update.py` from a newer release's note.
SCORED_RULES = re.compile(r"Quality sheet: (\d+) scored rules")
CHANGELOG_URL = "https://raw.githubusercontent.com/antoine-tena/ion-repo/{tag}/CHANGELOG.md"
FETCH_TIMEOUT = 3
NOT_MEASURED = "median precision, recall on seeded faults and crashes on a corpus not measured yet"


def sheet_line(tree: Path) -> str:
    """One changelog line: the grid's figures, and the time taken to score the release's tree."""
    rules = load_rules()
    scored = sum(rule.is_scored for rule in rules)
    detected = sum(bool(rule.detector) for rule in rules)
    return (
        f"- Quality sheet: {scored} scored rules, {detected} rules with a detector, "
        f"{_speed(tree)}; {NOT_MEASURED}."
    )


def scored_rules_of(lines: list[str]) -> int | None:
    """The number of scored rules a release note's sheet announces."""
    for line in lines:
        if found := SCORED_RULES.search(line):
            return int(found.group(1))
    return None


def grid_date_line() -> str:
    """How old the grid's data is, said under a score read offline."""
    checked = max(source.checked for rule in load_rules() for source in rule.sources)
    return f"  Ion standard checked on {checked.isoformat()} (ion-score {grid_version()})."


def new_rules_in(tag: str) -> int | None:
    """Scored rules the release `tag` announces beyond this tool's; None unknown or none."""
    try:
        with urllib.request.urlopen(CHANGELOG_URL.format(tag=tag), timeout=FETCH_TIMEOUT) as answer:
            text = answer.read().decode("utf-8")
    except OSError, ValueError:
        return None
    announced = scored_rules_of(text.splitlines())  # the latest entry comes first
    if announced is None:
        return None
    added = announced - sum(rule.is_scored for rule in load_rules())
    return added if added > 0 else None


def _speed(tree: Path) -> str:
    started = time.monotonic()
    try:
        score_repo(tree)
    except Exception as error:  # a crash of the grid is a figure of the sheet, not of the cut
        return f"scoring ion-repo itself crashed ({type(error).__name__})"
    return f"ion-repo itself scored in {time.monotonic() - started:.1f} s"
