"""A ratchet an update adds starts at the debt the repo already has.

The template writes `budget = 0`, right for a new repo; an older repo may already break the new
rule, and its first full check would turn red with nothing in the update to say why. The budget
then becomes the debt measured, as a ratchet means: never more, lowered as the code is fixed.
"""

from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path

from ion_repo.charter.cli import measures, waivers_of
from ion_repo.charter.config import CHARTER_FILE, load, normalize
from ion_repo.charter.repo import Repo

SEEDED_NOTE = "# Debt found when `ion repo update` added this ratchet: lower it as code is fixed."


def _ratchets_before(root: Path) -> set[str] | None:
    """The ratchets of the last commit's charter; None without one (a new repo, nothing to keep)."""
    shown = subprocess.run(
        ["git", "show", f"HEAD:{CHARTER_FILE}"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if shown.returncode != 0:
        return None
    try:
        return set(normalize(tomllib.loads(shown.stdout)).get("ratchets", {}))
    except tomllib.TOMLDecodeError:
        return None


def seed_new_ratchets(root: Path) -> list[str]:
    """Each ratchet absent from the last commit whose debt exceeds its budget gets that debt as
    budget. Returns `name: value` for each one raised. A charter left with conflict markers is
    not read: the person resolves it first."""
    path = root / CHARTER_FILE
    before = _ratchets_before(root)
    if before is None or not path.is_file():
        return []
    try:
        repo = Repo(root, load(root))
    except tomllib.TOMLDecodeError:
        return []
    text = path.read_text("utf-8")
    seeded = []
    for name, params, value, _ in measures(repo, "ratchets", waivers_of(repo)):
        if name in before or value <= params["budget"]:
            continue
        section = re.compile(
            rf"(^\[ratchets\.{re.escape(name)}\]\n(?:(?!\[)[^\n]*\n)*?)budget = \d+[^\n]*\n", re.M
        )
        text, found = section.subn(rf"\g<1>{SEEDED_NOTE}\nbudget = {value}\n", text, count=1)
        if found:
            seeded.append(f"{name}: {value}")
    path.write_text(text, "utf-8")
    return seeded
