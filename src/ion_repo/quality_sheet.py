"""The quality sheet of a release note (ion-repo#T-220): what the grid holds and how fast it
scores, written by `ion repo version cut`. A figure nothing measures yet says so: precision,
recall and crashes need the labelled corpus, which does not exist.
"""

import re
import time
from pathlib import Path

from ion_score.model import load_rules
from ion_score.score import score_repo

# Read back by `tool_update.py` from a newer release's note.
SCORED_RULES = re.compile(r"Quality sheet: (\d+) scored rules")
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


def _speed(tree: Path) -> str:
    started = time.monotonic()
    try:
        score_repo(tree)
    except Exception as error:  # a crash of the grid is a figure of the sheet, not of the cut
        return f"scoring ion-repo itself crashed ({type(error).__name__})"
    return f"ion-repo itself scored in {time.monotonic() - started:.1f} s"
