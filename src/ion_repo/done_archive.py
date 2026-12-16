"""`docs/backlog/done.md` keeps the current month; earlier months move to `done/YYYY-MM.md`.

The log gets one line per closed ticket and never shrinks, so it is cut by month: the file
stays short to open, and every month stays in one place. An entry is a line opening with
`- **YYYY-MM-DD**`, with the indented lines that follow it; anything before the first entry
(the intro) stays in `done.md`. Moving is idempotent: an entry already in the month's file
is not written twice.
"""

import re
from datetime import date
from pathlib import Path

from ion_repo import tracker

ENTRY = re.compile(r"^- \*\*(\d{4}-\d{2})-\d{2}\*\*")
MONTH_HEADING = "# Done · {month}\n"
EARLIER_LINE = "Earlier months: [done/](done/)."


def archive(root: Path, today: date) -> list[str]:
    """Move the entries of past months out of `done.md`; the months written, oldest first."""
    log = root / tracker.DONE
    if not log.is_file():
        return []
    intro, entries = _split(log.read_text("utf-8"))
    current = f"{today:%Y-%m}"
    past = {month for month, _ in entries if month < current}
    if not past:
        return []
    for month in sorted(past):
        _write_month(root, month, [block for m, block in entries if m == month])
    kept = [block for month, block in entries if month >= current]
    log.write_text(_join(_with_pointer(intro), kept), "utf-8")
    return sorted(past)


def closed_text(root: Path) -> str:
    """Everything the repo closed, for a search: `done.md` and every month file."""
    parts = [root / tracker.DONE, *sorted((root / tracker.DONE_DIR).glob("*.md"))]
    return "\n".join(path.read_text("utf-8") for path in parts if path.is_file())


def _split(text: str) -> tuple[list[str], list[tuple[str, str]]]:
    intro: list[str] = []
    entries: list[tuple[str, list[str]]] = []
    for line in text.splitlines():
        if found := ENTRY.match(line):
            entries.append((found[1], [line]))
        elif entries and line.strip():
            entries[-1][1].append(line)
        elif not entries:
            intro.append(line)
    return intro, [(month, "\n".join(lines)) for month, lines in entries]


def _with_pointer(intro: list[str]) -> list[str]:
    if EARLIER_LINE in intro:
        return intro
    return [*intro, "", EARLIER_LINE] if any(line.strip() for line in intro) else [EARLIER_LINE]


def _join(intro: list[str], blocks: list[str]) -> str:
    head = "\n".join(intro).rstrip("\n")
    return head + "\n\n" + "\n".join(blocks) + "\n" if blocks else head + "\n"


def _write_month(root: Path, month: str, blocks: list[str]) -> None:
    path = root / tracker.DONE_DIR / f"{month}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = _split(path.read_text("utf-8"))[1] if path.is_file() else []
    known = {block for _, block in existing}
    merged = [*(block for block in blocks if block not in known), *(b for _, b in existing)]
    path.write_text(_join([MONTH_HEADING.format(month=month).rstrip("\n")], merged), "utf-8")
