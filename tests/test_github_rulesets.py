"""The rulesets `ion repo publish` makes and repairs (ion-repo#T-480)."""

import os
import subprocess
from pathlib import Path

import pytest

from ion_repo import github

REPOSITORY = "someone/mockup"


def test_main_ruleset_has_admin_bypass_when_production() -> None:
    ruleset = github.main_ruleset(production=True)

    assert ruleset["bypass_actors"] == [
        {"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}
    ]
    assert ruleset["rules"] == [{"type": "deletion"}, {"type": "update"}]


def test_main_ruleset_has_no_bypass_when_no_production() -> None:
    ruleset = github.main_ruleset(production=False)

    assert "bypass_actors" not in ruleset
    assert ruleset["rules"] == [
        {"type": "deletion"},
        {"type": "update"},
        {"type": "non_fast_forward"},
    ]


def _repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, production: bool) -> Path:
    """A repo whose gh lists `Protection main` (id 7, bypass actor present) and `Protection
    develop` (id 8), both active; every call is logged."""
    root = tmp_path / "repo"
    (root / "bin").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "develop", str(root)], check=True)
    (root / ".copier-answers.yml").write_text(f"production: {str(production).lower()}\n")
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("CALLS", str(calls))
    monkeypatch.setenv("PATH", f"{root / 'bin'}{os.pathsep}{os.environ['PATH']}")
    script = (
        '#!/bin/sh\necho "$*" >> "$CALLS"\ncat >> "$CALLS" 2>/dev/null\n'
        'case "$*" in\n'
        '  *rulesets/7*"length") echo 1 ;;\n'
        '  *"api repos/someone/mockup/rulesets --jq"*)'
        ' printf "7\\tProtection main\\tactive\\n8\\tProtection develop\\tactive\\n" ;;\n'
        "esac\n"
    )
    (root / "bin" / "gh").write_text(script)
    (root / "bin" / "gh").chmod(0o755)
    return root


def test_publish_updates_drifted_main_ruleset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path, monkeypatch, production=False)

    github.protect_branches(root, REPOSITORY)

    calls = (tmp_path / "calls.txt").read_text()
    assert "-X PUT repos/someone/mockup/rulesets/7" in calls
    assert "-X POST" not in calls


def test_publish_leaves_a_matching_ruleset_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path, monkeypatch, production=True)

    github.protect_branches(root, REPOSITORY)

    calls = (tmp_path / "calls.txt").read_text()
    assert "-X PUT repos/someone/mockup/rulesets" not in calls
    assert "-X POST" not in calls
