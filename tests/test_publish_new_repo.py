"""`ion repo publish` of a new project: `main` pushed alone, then `develop`, and the workflow
GitHub did not register said (ion-repo#T-168). GitHub is a fake `gh` and a local bare repo."""

import os
import subprocess
from pathlib import Path

import pytest

from ion_repo import github

REPOSITORY = "someone/sprout"
URL = f"https://github.com/{REPOSITORY}.git"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A new project on `develop`; the fake `gh` lists what `$WORKFLOWS` holds."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(
        "#!/bin/sh\n"
        'echo "gh $*" >> "$CALLS"\n'
        'case "$*" in\n'
        f'  "repo create"*) git remote add origin {URL} ;;\n'
        '  *actions/workflows*) [ "$WORKFLOWS" != refused ] || exit 1; echo "$WORKFLOWS" ;;\n'
        "esac\n"
    )
    (bin_dir / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("CALLS", str(tmp_path / "calls.txt"))
    monkeypatch.setenv("WORKFLOWS", ".github/workflows/ci.yml")
    monkeypatch.setattr(github, "REGISTRATION_PAUSE", 0)

    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    # One line per push: the refs it brought.
    hook = remote / "hooks" / "pre-receive"
    hook.write_text(f'#!/bin/sh\ncut -d" " -f3 | paste -sd" " >> {tmp_path / "pushes.txt"}\n')
    hook.chmod(0o755)

    root = tmp_path / "sprout"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / ".github" / "workflows" / "ci.yml").write_text("on: workflow_dispatch\n")
    for command in (
        ["add", "-A"],
        ["commit", "-q", "-m", "chore: init"],
        ["switch", "-q", "-c", "develop"],
        ["config", f"url.{remote}.pushInsteadOf", URL],
    ):
        subprocess.run(["git", *command], cwd=root, check=True)
    return root


def calls(project: Path) -> str:
    return (project.parent / "calls.txt").read_text()


def test_main_is_pushed_alone_before_develop(project: Path) -> None:
    github.publish(project, REPOSITORY, [])

    pushes = (project.parent / "pushes.txt").read_text().splitlines()
    assert pushes == ["refs/heads/main", "refs/heads/develop"]
    assert f"repo edit {REPOSITORY} --default-branch develop" in calls(project)


def test_a_registered_workflow_is_silent(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    github.publish(project, REPOSITORY, [])

    assert calls(project).count("actions/workflows") == 1
    assert "not registered" not in capsys.readouterr().out


@pytest.mark.parametrize("listed", ["", "dynamic/dependabot/dependabot-updates"])
def test_an_unregistered_workflow_is_said_with_the_way_out(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    listed: str,
) -> None:
    monkeypatch.setenv("WORKFLOWS", listed)

    github.publish(project, REPOSITORY, [])

    said = capsys.readouterr().out
    assert "GitHub has not registered .github/workflows/ci.yml" in said
    assert f"https://github.com/{REPOSITORY}/actions" in said
    assert calls(project).count("actions/workflows") == github.REGISTRATION_ATTEMPTS


@pytest.mark.parametrize("case", ["refused", "no workflow"])
def test_nothing_is_said_when_nothing_can_be_told(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: str,
) -> None:
    monkeypatch.setenv("WORKFLOWS", "refused")
    if case == "no workflow":
        (project / ".github" / "workflows" / "ci.yml").unlink()

    github.publish(project, REPOSITORY, [])

    assert "not registered" not in capsys.readouterr().out
    assert calls(project).count("actions/workflows") == (1 if case == "refused" else 0)
