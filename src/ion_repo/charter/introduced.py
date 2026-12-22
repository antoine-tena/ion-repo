"""`charter introduced [--bans] <before> <file>…`: what a change added to those files, for the
hook that runs when Claude says it is done (`stop_check.py`, ion-repo#T-365).

`<before>` holds each file as it was, at its path from the repo's root; a file absent from it is
new. The bans and, without `--bans`, the ratchets are measured on each file alone, before and
now: only what the change added is listed, so a finding the file already had never shows. Floors,
repo-wide bans, homonyms and the repo's local rules need the whole repo and are left to
`charter check`.

Exit 3 when something was added, 0 otherwise. Not 1: an older `charter` (its usage) or a broken
configuration exits 1, which the hook takes as nothing to say.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from ion_score.waivers import Waivers
from ion_score.waivers import load as load_waivers

from ion_repo.charter.bans import BANS
from ion_repo.charter.ratchets import COUNTERS
from ion_repo.charter.repo import Failure, Params, Repo, failure

FOUND_EXIT = 3
# Counted across files: one file alone says nothing.
CROSS_FILE_COUNTERS = {"constant-homonyms"}
# A line number, and the size or count a counter puts first: both move with every edit.
MOVING = re.compile(r":\d+|^\s*\d+\s+")


class Measure(NamedTuple):
    rule: str
    message: str
    value: int  # a ratchet's count, the number of culprits of a ban
    culprits: list[str]


def introduced(repo: Repo, before_root: Path, files: list[str], *, bans_only: bool) -> int:
    """Lists what each file gained since its copy in `before_root`."""
    waivers = load_waivers(repo.root)
    before = Repo(before_root, repo.config)
    before.generated = repo.generated
    found: list[str] = []
    for file in files:
        path = Path(file).resolve()
        if not path.is_file() or not path.is_relative_to(repo.root.resolve()):
            continue
        relative = path.relative_to(repo.root.resolve()).as_posix()
        if repo.git("check-ignore", "--", relative):
            continue
        repo.only = before.only = relative
        sections = ("bans",) if bans_only else ("bans", "ratchets")
        for section in sections:
            found += _added(repo, before, section, waivers)
    if not found:
        return 0
    print("\n\n".join(found))
    return FOUND_EXIT


def _added(repo: Repo, before: Repo, section: str, waivers: Waivers) -> list[str]:
    from ion_repo.charter.cli import REPO_WIDE_BANS, rules  # `cli` imports this module

    reports = []
    for name, params in rules(repo, section, waivers):
        rule = params.get("rule", name)
        if rule in REPO_WIDE_BANS or rule in CROSS_FILE_COUNTERS:
            continue
        before.waived = repo.waived
        try:
            now = _measure(repo, section, name, params)
            new_file = not (before.root / (repo.only or "")).is_file()
            was = [] if new_file else _measure(before, section, name, params)
        except SyntaxError, ValueError, OSError, KeyError:
            continue  # a file half written, or a rule that does not apply: the full check says it
        reports += _gained(was, now)
    return reports


def _measure(repo: Repo, section: str, name: str, params: Params) -> list[Measure]:
    rule = params.get("rule", name)
    if section == "ratchets":
        value, detail = COUNTERS[rule](repo, params)
        identifier = params.get("id", "RATCHET")
        return [Measure(identifier, params.get("message", name), value, detail)]
    return [
        Measure(found.rule, found.message, len(found.culprits), found.culprits)
        for found in BANS[rule](repo, params)
        if isinstance(found, Failure)
    ]


def _gained(was: list[Measure], now: list[Measure]) -> list[str]:
    """One report per rule whose culprits, line numbers aside, or whose count went up."""
    reports: list[str] = []
    for measure in now:
        old = [one for one in was if (one.rule, one.message) == (measure.rule, measure.message)]
        known = Counter(MOVING.sub("", line) for one in old for line in one.culprits)
        added = []
        for line in measure.culprits:
            key = MOVING.sub("", line)
            if known[key]:
                known[key] -= 1
            else:
                added.append(line)
        if not added and measure.value > sum(one.value for one in old):
            added = measure.culprits
        if added:
            reports.append(failure(measure.rule, measure.message, added))
    return reports
