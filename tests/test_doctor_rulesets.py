"""`ion repo doctor` and `ion repo check --all` warn when the main and develop rulesets are missing
(ion-repo#T-479)."""

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from ion_repo import check, github
from ion_repo.doctor import Finding, Level, repo_findings, rulesets_findings

FakeGh = Callable[..., Path]
REPOSITORY = "someone/cinematch"


def _repo_on_github(tmp_path: Path, *, production: bool = True) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    url = f"https://github.com/{REPOSITORY}.git"
    subprocess.run(["git", "remote", "add", "origin", url], cwd=tmp_path, check=True)
    if not production:
        (tmp_path / ".copier-answers.yml").write_text("production: false\n")
    return tmp_path


@pytest.fixture
def fake_gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeGh:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "calls.txt"
    calls.touch()
    monkeypatch.setenv("CALLS", str(calls))
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")

    def install(
        *rulesets: str | tuple[str, str],
        stderr: str = "",
        code: int = 0,
        bypass: int = 1,
        commits: int = 1,
    ) -> Path:
        """A ruleset is its name, or `(name, enforcement)`; `bypass` = actors of `Protection
        main`, `commits` = what GitHub's page of two returns for `main`."""
        rows = [(r, "active") if isinstance(r, str) else r for r in rulesets]
        listing = "\\n".join(f"{n}\\t{name}\\t{mode}" for n, (name, mode) in enumerate(rows, 1))
        script = (
            '#!/bin/sh\necho "$*" >> "$CALLS"\n'
            'case "$*" in\n'
            '  "api user"*) echo someone ;;\n'
            f"  *commits*) echo {commits} ;;\n"
            f"  *rulesets/*) echo {bypass} ;;\n"
            f'  *rulesets*) printf "{listing}\\n"; echo "{stderr}" >&2; exit {code} ;;\n'
            "esac\n"
        )
        (bin_dir / "gh").write_text(script)
        (bin_dir / "gh").chmod(0o755)
        return calls

    return install


def _rulesets(root: Path) -> list[Finding]:
    return [f for f in repo_findings(root, None) if f.label == "rulesets"]


def test_both_rulesets_present_is_ok(tmp_path: Path, fake_gh: FakeGh) -> None:
    fake_gh("Protection main", "Protection develop")

    [finding] = _rulesets(_repo_on_github(tmp_path))

    assert finding.level is Level.OK


def test_one_ruleset_missing_warns_and_names_it(tmp_path: Path, fake_gh: FakeGh) -> None:
    fake_gh("Protection main")

    [finding] = _rulesets(_repo_on_github(tmp_path))

    assert finding.level is Level.WARN
    assert finding.detail == "missing: Protection develop"
    assert finding.fix == "ion repo publish"


def test_no_ruleset_warns_with_both_names(tmp_path: Path, fake_gh: FakeGh) -> None:
    fake_gh()

    [finding] = _rulesets(_repo_on_github(tmp_path))

    assert finding.level is Level.WARN
    assert finding.detail == "missing: Protection main, Protection develop"


def test_a_plan_without_rulesets_warns_it_does_not_protect(tmp_path: Path, fake_gh: FakeGh) -> None:
    fake_gh(stderr="Upgrade to GitHub Pro or make this repository public", code=1)

    [finding] = _rulesets(_repo_on_github(tmp_path))

    assert finding.level is Level.WARN
    assert "refuses to list rulesets" in finding.detail


def test_a_403_on_the_listing_is_read_as_a_plan_without_rulesets(
    tmp_path: Path, fake_gh: FakeGh
) -> None:
    fake_gh(stderr="gh: Forbidden (HTTP 403)", code=1)

    [finding] = _rulesets(_repo_on_github(tmp_path))

    assert finding.level is Level.WARN
    assert "refuses to list rulesets" in finding.detail


def test_an_unanswered_api_says_nothing(tmp_path: Path, fake_gh: FakeGh) -> None:
    fake_gh(stderr="HTTP 502", code=1)

    assert _rulesets(_repo_on_github(tmp_path)) == []


def test_without_a_github_origin_says_nothing(tmp_path: Path, fake_gh: FakeGh) -> None:
    calls = fake_gh("Protection main")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    assert rulesets_findings(tmp_path) == []
    assert "rulesets" not in calls.read_text()


def test_logged_out_or_missing_gh_says_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo_on_github(tmp_path)
    monkeypatch.setattr(github, "login", lambda: None)

    assert rulesets_findings(root) == []


def test_check_all_relays_the_warning_and_still_passes(
    tmp_path: Path,
    fake_gh: FakeGh,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake_gh("Protection main")
    root = _repo_on_github(tmp_path)
    monkeypatch.setattr(check, "run_checks", lambda *args: [])
    monkeypatch.setattr(check, "quarantine_problems", lambda *args: [])

    check.check_project(root, is_all=True)

    assert "missing: Protection develop" in capsys.readouterr().out


def test_a_plain_check_never_calls_gh(
    tmp_path: Path, fake_gh: FakeGh, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = fake_gh("Protection main")
    root = _repo_on_github(tmp_path)
    monkeypatch.setattr(check, "changed_files", lambda root: ["a.py"])
    monkeypatch.setattr(check, "run_checks", lambda *args: [])
    monkeypatch.setattr(check, "quarantine_problems", lambda *args: [])

    check.check_project(root)

    assert calls.read_text() == ""


def test_a_disabled_ruleset_warns_it_protects_nothing(tmp_path: Path, fake_gh: FakeGh) -> None:
    fake_gh("Protection main", ("Protection develop", "disabled"))

    [finding] = _rulesets(_repo_on_github(tmp_path))

    assert finding.level is Level.WARN
    assert finding.detail == "not enforced: Protection develop"
    assert finding.fix == "ion repo publish"


def test_an_evaluate_ruleset_warns_too(tmp_path: Path, fake_gh: FakeGh) -> None:
    fake_gh(("Protection main", "evaluate"), "Protection develop")

    [finding] = _rulesets(_repo_on_github(tmp_path))

    assert finding.level is Level.WARN
    assert finding.detail == "not enforced: Protection main"


def test_doctor_unchanged_when_production(tmp_path: Path, fake_gh: FakeGh) -> None:
    """A repo that ships: one OK finding, the bypass and the commits of main never asked."""
    calls = fake_gh("Protection main", "Protection develop", commits=2)

    findings = [f for f in repo_findings(_repo_on_github(tmp_path), None) if f.label != "template"]

    assert [(f.label, f.level) for f in findings] == [("rulesets", Level.OK)]
    assert "commits" not in calls.read_text()


def test_doctor_warns_bypass_left_on_main_ruleset(tmp_path: Path, fake_gh: FakeGh) -> None:
    fake_gh("Protection main", "Protection develop", bypass=1)

    [finding] = _rulesets(_repo_on_github(tmp_path, production=False))

    assert finding.level is Level.WARN
    assert "no production" in finding.detail
    assert finding.fix == "ion repo publish"


def test_no_production_without_bypass_is_ok(tmp_path: Path, fake_gh: FakeGh) -> None:
    fake_gh("Protection main", "Protection develop", bypass=0)

    [finding] = _rulesets(_repo_on_github(tmp_path, production=False))

    assert finding.level is Level.OK


def test_doctor_warns_main_ahead_of_initial_commit(tmp_path: Path, fake_gh: FakeGh) -> None:
    fake_gh("Protection main", "Protection develop", bypass=0, commits=2)

    findings = repo_findings(_repo_on_github(tmp_path, production=False), None)
    [main] = [f for f in findings if f.label == "main"]

    assert main.level is Level.WARN
    assert "develop" in main.detail


def test_main_at_its_initial_commit_is_fine_without_production(
    tmp_path: Path, fake_gh: FakeGh
) -> None:
    fake_gh("Protection main", "Protection develop", bypass=0, commits=1)

    findings = repo_findings(_repo_on_github(tmp_path, production=False), None)

    assert [f for f in findings if f.label == "main"] == []
