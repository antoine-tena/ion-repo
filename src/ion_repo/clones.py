"""`ion repo clones`: the duplicated code the branch brought, each beside the original to reuse;
`--all`: every clone of the repo.

jscpd (MIT, Rust engine, run by uvx) scans the whole repo in a second or two and compares it
with the commit where the branch left the integration branch: only the clones absent there are
shown, renamed copies included (`--ignore-identifiers`), and functions of a like structure
written apart (`--similarity`, near-miss clones the exact mode misses).
Found without Claude, judged by it: reuse the original, adapt it to serve both, or keep the
copy. A report, never a failure: the
merge goes on whatever it finds.

Lockfiles, migrations and JSON data are left out; a repo's own `.jscpd.json` adds its `ignore`
patterns to those (jscpd's command line would replace them).

`--min-nodes 80` keeps --similarity off the small functions already reduced to one shared call,
which match each other by their shape alone; measured on a Django+Nuxt repo, it drops those
and keeps the near-miss clones of 10 lines and more. `--min-lines` would have cut the small
exact clones too.
"""

import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ion_score import ui

from ion_repo.check import branch_base, changed_files
from ion_repo.shell import KilnError, require_tools

JSCPD = "jscpd==5.4.3"
MIN_NODES = "80"
CONFIG = ".jscpd.json"
REPORT = "jscpd-report.json"
IGNORED = (
    "**/pnpm-lock.yaml",
    "**/package-lock.json",
    "**/yarn.lock",
    "**/bun.lock",
    "**/uv.lock",
    "**/poetry.lock",
    "**/Pipfile.lock",
    "**/Cargo.lock",
    "**/composer.lock",
    "**/Gemfile.lock",
    "**/go.sum",
    "**/migrations/**",
    "**/*.json",
)


@dataclass(frozen=True)
class Clone:
    copy: str
    original: str
    kind: str

    def line(self) -> str:
        mark = f" ({self.kind})" if self.kind in ("renamed", "similar") else ""
        return f"{self.copy} ← {self.original}{mark}"


def clones(root: Path, base: str | None = None, *, whole_repo: bool = False) -> None:
    """Shows the branch's new clones, or every clone of the repo, one line each: the copy,
    then the original."""
    if whole_repo:
        found = all_clones(root)
        kind, since = "", " in this repo"
    else:
        found = new_clones(root, base)
        kind, since = "new ", " since the integration branch"
    if not found:
        ui.success(f"No {kind}duplicated code{since}.")
        return
    blocks = "block" if len(found) == 1 else "blocks"
    advice = "reuse the original, adapt it, or keep the copy"
    ui.note(f"{len(found)} {kind}duplicated {blocks}: {advice}")
    for clone in found:
        print(clone.line())


def new_clones(root: Path, base: str | None = None) -> list[Clone]:
    """The clones absent from `base` (default: where the branch left the integration branch),
    the side the branch changed first."""
    require_tools("uv")
    base = base or branch_base(root)
    duplicates = _scan(root, "--baseline-from-ref", base)
    changed = set(changed_files(root))
    return [_oriented(duplicate, changed) for duplicate in duplicates if duplicate["isNew"]]


def all_clones(root: Path) -> list[Clone]:
    """Every clone of the repo, for a pass over the whole of it (`/repo:dedupe`)."""
    require_tools("uv")
    return [_oriented(duplicate, set()) for duplicate in _scan(root)]


def _scan(root: Path, *options: str) -> list[dict[str, Any]]:
    with tempfile.TemporaryDirectory(prefix="ion-repo-clones-") as output:
        command = [
            "uvx",
            "--from",
            JSCPD,
            "jscpd",
            ".",
            *options,
            "--ignore-identifiers",
            "--similarity",
            "--min-nodes",
            MIN_NODES,
            "--ignore",
            ",".join(ignored(root)),
            "--reporters",
            "json",
            "--output",
            output,
            "--no-colors",
        ]
        completed = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
        report = Path(output) / REPORT
        if completed.returncode != 0 or not report.is_file():
            raise KilnError(f"jscpd failed: {completed.stderr.strip() or completed.stdout.strip()}")
        found: list[dict[str, Any]] = json.loads(report.read_text(encoding="utf-8"))["duplicates"]
        return found


def ignored(root: Path) -> list[str]:
    """The default patterns, then the repo's own from `.jscpd.json`."""
    config = root / CONFIG
    own: list[str] = []
    if config.is_file():
        try:
            own = list(json.loads(config.read_text(encoding="utf-8")).get("ignore", []))
        except (json.JSONDecodeError, AttributeError) as error:
            raise KilnError(f"{CONFIG}: {error}") from error
    return [*IGNORED, *(pattern for pattern in own if pattern not in IGNORED)]


def _oriented(duplicate: dict[str, Any], changed: set[str]) -> Clone:
    first, second = (_place(duplicate[side]) for side in ("firstFile", "secondFile"))
    if duplicate["secondFile"]["name"] in changed and duplicate["firstFile"]["name"] not in changed:
        first, second = second, first
    return Clone(first, second, duplicate.get("kind", "exact"))


def _place(side: dict[str, Any]) -> str:
    return f"{side['name']}:{side['start']}-{side['end']}"
