"""`ion repo status --releases`: what each repo has to release, read from its refs."""

import subprocess
from pathlib import Path

import pytest

from ion_repo import fleet_releases

ANSWERS = "_commit: v0.4.13\n_src_path: https://github.com/antoine-tena/ion-repo.git\n"


def git(folder: Path, *arguments: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(folder), *arguments], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def make_repo(folder: Path, answers: str = "") -> Path:
    """A generated repo on `develop`, level with `main`."""
    folder.mkdir(parents=True)
    git(folder, "init", "-q", "-b", "main")
    git(folder, "config", "user.name", "t")
    git(folder, "config", "user.email", "t@t")
    (folder / ".copier-answers.yml").write_text(ANSWERS + answers)
    git(folder, "add", ".copier-answers.yml")
    git(folder, "commit", "-q", "-m", "init")
    git(folder, "switch", "-q", "-c", "develop")
    return folder


def commit(folder: Path, name: str) -> None:
    (folder / name).write_text(f"{name}\n")
    git(folder, "add", name)
    git(folder, "commit", "-q", "-m", f"feat: {name}")


def test_a_release_is_shown_over_its_candidates_and_the_floating_tag(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "shop")
    for tag in ("v0.4.9", "v0.4.12-rc.1", "v0.4.12", "v0.4.11-rc.2", "v1"):
        git(repo, "tag", tag)

    assert fleet_releases.release_status(repo).last_tag == "v0.4.12"


def test_a_tag_that_is_no_release_number_is_still_shown(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "shop")
    git(repo, "tag", "v1")

    assert fleet_releases.release_status(repo).last_tag == "v1"


def test_a_local_main_left_behind_does_not_count_what_was_released(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "shop")
    commit(repo, "released.txt")
    # Released from a worktree and pushed: origin's `main` moved, the local one did not.
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    commit(repo, "waiting.txt")

    assert fleet_releases.release_status(repo).ahead == 1


def test_a_local_develop_left_behind_does_not_hide_what_waits(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "shop")
    commit(repo, "merged-elsewhere.txt")
    git(repo, "update-ref", "refs/remotes/origin/develop", "HEAD")
    git(repo, "reset", "-q", "--keep", "main")

    assert fleet_releases.release_status(repo).ahead == 1


def test_the_merge_back_of_a_release_is_nothing_to_release(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "shop")
    commit(repo, "feature.txt")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "develop", "-m", "Release v0.1.0")
    git(repo, "switch", "-q", "develop")
    git(repo, "merge", "-q", "--no-ff", "main", "-m", "Merge branch 'main' into develop")

    assert fleet_releases.release_status(repo).ahead == 0


def test_release_status_reports_ahead_tag_license_pypi_and_deploy(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "ion-host",
        "license: MIT\npypi_name: ion-host\npypi_publish: true\nclaude_plugin: true\n",
    )
    git(repo, "tag", "v0.1.0")
    (repo / ".github" / "workflows").mkdir(parents=True)
    commit(repo, ".github/workflows/pypi.yml")

    assert fleet_releases.release_status(repo) == fleet_releases.ReleaseStatus(
        ahead=1,
        last_tag="v0.1.0",
        license="MIT",
        pypi_name="ion-host",
        deployment="pypi, plugin",
        blockers=(),
    )


def test_release_status_flags_pypi_without_license_and_dirty_tree(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "ion-deal", "pypi_name: ion-deal\npypi_publish: true\n")
    (repo / "untracked.txt").write_text("wip\n")

    info = fleet_releases.release_status(repo)

    assert info.ahead == 0
    assert info.last_tag == "—"
    assert info.license == "—"
    assert info.blockers == ("dirty tree", "no license for PyPI", "no pypi.yml")


def test_releases_are_listed_in_the_order_of_the_repos_with_a_summary(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    code_dir = tmp_path / "code"
    commit(make_repo(code_dir / "blocked", "production: false\n"), "b.txt")
    commit(make_repo(code_dir / "ready"), "a.txt")

    fleet_releases.show_releases(code_dir)

    out = capfd.readouterr().out
    assert out.index("blocked") < out.index("ready ")
    assert "production=false" in out
    assert "1 ready to release" in out
    assert "1 ahead but blocked" in out
