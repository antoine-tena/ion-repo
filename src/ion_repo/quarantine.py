"""Quarantined flaky tests: `@pytest.mark.quarantine(until="YYYY-MM-DD", reason="...")`.

A quarantine never becomes permanent: past its date `ion repo check` fails, and a date further
than `QUARANTINE_MAX_DAYS` from today is refused too (a fortnight is the most to fix a test).
"""

import datetime
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

QUARANTINE_MAX_DAYS = 14
# A decorator, a `pytestmark = ...` line or a `marks=` argument; never the text inside a string.
QUARANTINE_MARKER = re.compile(
    r"^\s*(?:@|pytestmark\s*=.*|.*\bmarks\s*=.*)pytest\.mark\.quarantine\(([^)]*)\)"
)
_UNTIL = re.compile(r"""until\s*=\s*["']([^"']*)["']""")


@dataclass(frozen=True)
class Quarantine:
    path: str
    line: int
    until: datetime.date | None

    def problem(self, today: datetime.date) -> str | None:
        """Why the marker fails the check, None when it is fine."""
        if self.until is None:
            return 'needs until="YYYY-MM-DD"'
        if self.until < today:
            return f"expired on {self.until.isoformat()}"
        if self.until > today + datetime.timedelta(days=QUARANTINE_MAX_DAYS):
            return f"until {self.until.isoformat()} is more than {QUARANTINE_MAX_DAYS} days away"
        return None


def quarantines(root: Path) -> list[Quarantine]:
    """Every quarantine marker in the Python test files under `root`."""
    found: list[Quarantine] = []
    listing = subprocess.run(
        ["git", "ls-files", "*test_*.py", "*_test.py"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    for name in sorted(listing.stdout.splitlines()):
        if not (root / name).is_file():
            continue
        for number, line in enumerate((root / name).read_text(encoding="utf-8").splitlines(), 1):
            if marker := QUARANTINE_MARKER.search(line):
                found.append(Quarantine(name, number, _until(marker[1])))
    return found


def _until(arguments: str) -> datetime.date | None:
    match = _UNTIL.search(arguments)
    if match is None:
        return None
    try:
        return datetime.date.fromisoformat(match[1])
    except ValueError:
        return None


def quarantine_problems(root: Path, today: datetime.date) -> list[str]:
    """One line per quarantine that fails the check."""
    lines = []
    for quarantine in quarantines(root):
        if problem := quarantine.problem(today):
            lines.append(f"{quarantine.path}:{quarantine.line}: quarantine {problem}")
    return lines
