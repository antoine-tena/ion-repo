"""What the modernize modules ask the Ion standard and git."""

import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from ion_score import fix, score
from ion_score.model import Rule, load_rules
from ion_score.score import Finding, Report

from ion_repo.renames import rule_id
from ion_repo.shell import KilnError


def rules_by_id() -> dict[str, Rule]:
    return {rule.id: rule for rule in load_rules()}


def known_rule(written: str) -> Rule:
    """The standard's rule, however its ID is written (former names included)."""
    found = rules_by_id().get(rule_id(written.strip().upper()))
    if found is None:
        raise KilnError(f"{written!r}: not a rule of the Ion standard (ion repo standard)")
    return found


def git(root: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=False
    )
    if completed.returncode != 0:
        raise KilnError(f"git {args[0]} failed: {completed.stderr.strip()}")
    return completed.stdout.strip()


def main_tree(root: Path) -> Path:
    """The repo's main tree, also from one of its worktrees: the project has one name."""
    return Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent


@contextmanager
def checked_out(root: Path, ref: str) -> Iterator[Path]:
    """A throwaway worktree of `ref`, the user's tree untouched."""
    with fix.scratch_worktree(root, "--detach", ref=ref) as copy:
        yield copy


def score_at(root: Path, ref: str, rules: list[Rule] | None = None) -> Report:
    with checked_out(root, ref) as copy:
        return score.score_repo(copy, rules)


def finding_of(report: Report, rule: str) -> Finding | None:
    return score.rule_finding(report, rule)
