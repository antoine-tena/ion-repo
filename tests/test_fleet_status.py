"""`ion repo status` stays fast: copier never loaded, the repos and the latest release asked at
the same time, one git call per repo."""

import subprocess
import sys
import threading
from pathlib import Path

import pytest

from ion_repo import fleet
from ion_repo.shell import capture

ANSWERS = "_commit: v0.4.13\n_src_path: https://github.com/antoine-tena/ion-repo.git\n"


def git(folder: Path, *arguments: str) -> None:
    subprocess.run(["git", "-C", str(folder), *arguments], capture_output=True, check=True)


def make_repo(folder: Path) -> Path:
    folder.mkdir(parents=True)
    git(folder, "init", "-q", "-b", "develop")
    git(folder, "config", "user.name", "t")
    git(folder, "config", "user.email", "t@t")
    (folder / ".copier-answers.yml").write_text(ANSWERS)
    git(folder, "add", ".copier-answers.yml")
    git(folder, "commit", "-q", "-m", "init")
    return folder


def status_line(shown: str, name: str) -> list[str]:
    return next(line.split() for line in shown.splitlines() if line.split()[:1] == [name])


def test_the_fleet_commands_never_import_copier(tmp_path: Path) -> None:
    make_repo(tmp_path / "shop")
    script = (
        "import sys, pathlib\n"
        "from ion_repo import cli, fleet, fleet_prepare, fleet_releases\n"
        "fleet.latest_release = lambda **_: None\n"
        "fleet.show_status(pathlib.Path(sys.argv[1]))\n"
        "fleet_releases.show_releases(pathlib.Path(sys.argv[1]))\n"
        "print('copier' in sys.modules)\n"
    )

    done = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path)], capture_output=True, text=True, check=True
    )

    assert done.stdout.splitlines()[-1] == "False"


def test_the_latest_release_is_asked_while_the_repos_are_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_repo(tmp_path / "shop")
    inspected = threading.Event()
    seen: list[bool] = []
    inspect = fleet._inspect_repo

    def inspect_and_tell(root: Path) -> object:
        snapshot = inspect(root)
        inspected.set()
        return snapshot

    def slow_network(**_: object) -> None:
        seen.append(inspected.wait(timeout=20))

    monkeypatch.setattr(fleet, "_inspect_repo", inspect_and_tell)
    monkeypatch.setattr(fleet, "latest_release", slow_network)

    fleet.show_status(tmp_path)

    assert seen == [True]


def test_one_git_call_per_repo_gives_branch_and_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    make_repo(tmp_path / "clean")
    dirty = make_repo(tmp_path / "dirty")
    git(dirty, "switch", "-q", "-c", "feat/work")
    (dirty / "note.txt").write_text("wip\n")
    detached = make_repo(tmp_path / "detached")
    git(detached, "switch", "-q", "--detach")
    calls: list[Path] = []

    def counted(command: list[str], root: Path) -> str:
        calls.append(root)
        return capture(command, root)

    monkeypatch.setattr(fleet, "capture", counted)
    monkeypatch.setattr(fleet, "latest_release", lambda **_: None)

    fleet.show_status(tmp_path)

    assert sorted(root.name for root in calls) == ["clean", "detached", "dirty"]
    shown = capsys.readouterr().out
    assert status_line(shown, "clean")[1:3] == ["develop", "clean"]
    assert status_line(shown, "dirty")[1:3] == ["feat/work", "dirty"]
    # A detached head has no branch to name.
    assert status_line(shown, "detached")[1] == "clean"
