"""The score before and after `ion repo update` (ion-repo#T-194).

Both sides are measured by the installed grid. The rules the repo's former version already had
(`since`) are compared apart: a drop among them is the update's doing and stops it, a drop from
rules added since is explained by the grid.
"""

from dataclasses import dataclass
from pathlib import Path

from ion_score import ui
from ion_score.model import Rule, load_rules
from ion_score.score import FAILED, PASSED, Report, score_repo
from packaging.version import Version

from ion_repo.shell import KilnError
from ion_repo.versions import release_version


@dataclass(frozen=True)
class Baseline:
    """The repo scored before the update, on the rules its version already had."""

    previous: str
    rules: list[Rule]
    old_rules: list[Rule]
    report: Report


def measure(root: Path, previous: str) -> Baseline | None:
    """Before anything is touched; None when the grid cannot score the repo (never blocks)."""
    try:
        rules = load_rules()
        old_rules = [rule for rule in rules if not _is_newer(rule, previous)]
        return Baseline(previous, rules, old_rules, score_repo(root, old_rules))
    except Exception as error:  # the score is shown, never a reason to fail before the update
        ui.note(f"score not measured before the update ({type(error).__name__}: {error})")
        return None


def compare(root: Path, baseline: Baseline | None) -> None:
    """Score before and after, the grid's changes that touch this repo; `KilnError` when rules
    the repo already met are lost and its score on them is lower."""
    if baseline is None:
        return
    try:
        old = score_repo(root, baseline.old_rules)
        full = score_repo(root, baseline.rules)
    except Exception as error:
        ui.note(f"score not measured after the update ({type(error).__name__}: {error})")
        return
    before = baseline.report
    print(f"\n  ion repo score: {_shown(before.score)} → {_shown(full.score)}")
    old_ids = {rule.id for rule in baseline.old_rules}
    added = [
        found
        for found in full.findings
        if found.rule not in old_ids and found.status in (PASSED, FAILED)
    ]
    if added:
        said = ", ".join(
            f"{found.rule} ({'met' if found.status == PASSED else 'to close'})" for found in added
        )
        print(f"  Rules new since {baseline.previous} that apply here: {said}")
    met = {found.rule for found in before.findings if found.status == PASSED}
    lost = [found.rule for found in old.gaps if found.rule in met]
    if lost and before.score is not None and old.score is not None and old.score < before.score:
        raise KilnError(
            f"the update lowered the score ({before.score} → {old.score} on the rules this repo "
            f"already had): {', '.join(lost)} no longer met. The new rules do not explain it: "
            f"nothing is committed, fix or waive (`ion repo waive <ID>`) in {root}, then commit"
        )


def _is_newer(rule: Rule, previous: str) -> bool:
    """Added to the grid after the version the repo comes from (a plain commit: unknown, no)."""
    base, since = release_version(previous), release_version(f"v{rule.since}")
    return base is not None and since is not None and since > Version(base.base_version)


def _shown(score: int | None) -> str:
    return "n/a" if score is None else f"{score}/100"
