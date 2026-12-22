"""`ion repo update --all --prepare`: what a first run leaves is taken up by the next one."""

import subprocess
from pathlib import Path

import pytest

from ion_repo import fleet
from ion_repo.shell import KilnError

SOURCE = "https://github.com/antoine-tena/ion-repo.git"
MARKER = "<<<<<<< before updating\nmine\n=======\ntheirs\n>>>>>>> after updating\n"


def git(folder: Path, *arguments: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(folder), *arguments], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def make_fleet_repo(tmp_path: Path, name: str = "shop") -> Path:
    """A repo of the code folder, on `develop`, with a bare `origin` beside the code folder."""
    origin = tmp_path / "origins" / f"{name}.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "develop", str(origin)], check=True)
    repo = tmp_path / "code" / name
    subprocess.run(["git", "clone", "-q", str(origin), str(repo)], check=True, capture_output=True)
    git(repo, "config", "user.name", "t")
    git(repo, "config", "user.email", "t@t")
    (repo / ".copier-answers.yml").write_text(f"_commit: abc1234\n_src_path: {SOURCE}\n")
    (repo / "config.txt").write_text("mine\n")
    git(repo, "add", ".copier-answers.yml", "config.txt")
    git(repo, "commit", "-q", "-m", "init")
    git(repo, "push", "-q", "origin", "HEAD:develop")
    return repo


class Update:
    """Stands for the install and the update run in a worktree: what each call was asked."""

    def __init__(self, files: dict[str, str]) -> None:
        self.files = files
        self.calls: list[bool] = []

    def __call__(self, worktree: Path, *, allow_major: bool, template: bool = True) -> None:
        self.calls.append(template)
        if template:
            for name, text in self.files.items():
                (worktree / name).write_text(text)


@pytest.fixture(autouse=True)
def quiet_fleet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fleet, "LOGS_DIR", tmp_path / "logs")
    monkeypatch.setattr(fleet, "require_tools", lambda *_: None)
    monkeypatch.setattr(fleet, "run_checks", lambda root: [])


def prepare(tmp_path: Path, answer: str) -> None:
    fleet.update_all(tmp_path / "code", allow_major=False, prepare=True, ask=lambda _: answer)


def published(tmp_path: Path, name: str = "shop") -> str:
    return git(tmp_path / "origins" / f"{name}.git", "ls-tree", "--name-only", "develop")


def pending_worktrees(repo: Path) -> list[Path]:
    return sorted((repo / fleet.WORKTREES_DIR).glob("chore-ion-repo-update-*"))


def test_what_was_prepared_and_refused_is_merged_by_the_next_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    repo = make_fleet_repo(tmp_path)
    update = Update({"updated.txt": "new\n"})
    monkeypatch.setattr(fleet, "update_worktree", update)

    prepare(tmp_path, "n")
    assert "updated.txt" not in published(tmp_path)
    prepare(tmp_path, "y")

    assert "updated.txt" in published(tmp_path)
    assert pending_worktrees(repo) == []
    assert git(repo, "branch", "--list", "chore/*") == ""
    # Prepared once: the second run checks and merges, it does not update again.
    assert update.calls == [True]
    assert "1 repos merged" in capfd.readouterr().out


def test_conflicts_settled_by_hand_are_finished_then_merged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    repo = make_fleet_repo(tmp_path)
    update = Update({"config.txt": MARKER})
    monkeypatch.setattr(fleet, "update_worktree", update)

    prepare(tmp_path, "y")
    assert "conflicts to resolve (config.txt)" in capfd.readouterr().out
    (worktree,) = pending_worktrees(repo)
    (worktree / "config.txt").write_text("both\n")
    prepare(tmp_path, "y")

    assert git(tmp_path / "origins" / "shop.git", "show", "develop:config.txt") == "both"
    # The conversions and dependencies the conflict had stopped, without the template.
    assert update.calls == [True, False]
    assert pending_worktrees(repo) == []


def test_conflicts_not_settled_are_reported_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    repo = make_fleet_repo(tmp_path)
    update = Update({"config.txt": MARKER})
    monkeypatch.setattr(fleet, "update_worktree", update)

    prepare(tmp_path, "y")
    capfd.readouterr()
    prepare(tmp_path, "y")

    assert "conflicts to resolve (config.txt)" in capfd.readouterr().out
    assert update.calls == [True]
    (worktree,) = pending_worktrees(repo)
    assert (worktree / "config.txt").read_text() == MARKER


def test_conflict_markers_committed_by_hand_are_never_merged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    repo = make_fleet_repo(tmp_path)
    monkeypatch.setattr(fleet, "update_worktree", Update({"config.txt": MARKER}))

    prepare(tmp_path, "y")
    (worktree,) = pending_worktrees(repo)
    git(worktree, "add", "config.txt")
    git(worktree, "commit", "-q", "-m", "chore: oops")
    capfd.readouterr()
    prepare(tmp_path, "y")

    assert "conflicts to resolve (config.txt)" in capfd.readouterr().out
    assert git(tmp_path / "origins" / "shop.git", "show", "develop:config.txt") == "mine"


@pytest.mark.parametrize(
    "left",
    [
        # Half settled: the template's opening marker is gone.
        "mine\n=======\ntheirs\n>>>>>>> after updating\n",
        # A merge done by hand, committed or not with its conflict.
        "<<<<<<< HEAD\nmine\n=======\ntheirs\n>>>>>>> origin/develop\n",
    ],
)
@pytest.mark.parametrize("is_committed", [True, False])
def test_any_marker_left_is_neither_committed_nor_merged_even_with_yes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    left: str,
    is_committed: bool,
) -> None:
    repo = make_fleet_repo(tmp_path)
    monkeypatch.setattr(fleet, "update_worktree", Update({"config.txt": MARKER}))

    prepare(tmp_path, "n")
    (worktree,) = pending_worktrees(repo)
    (worktree / "config.txt").write_text(left)
    if is_committed:
        git(worktree, "commit", "-qam", "chore: oops")
    head = git(worktree, "rev-parse", "HEAD")
    capfd.readouterr()
    fleet.update_all(tmp_path / "code", allow_major=False, prepare=True, assume_yes=True)

    assert "conflicts to resolve (config.txt)" in capfd.readouterr().out
    assert git(worktree, "rev-parse", "HEAD") == head
    assert git(tmp_path / "origins" / "shop.git", "show", "develop:config.txt") == "mine"


def test_failed_checks_fixed_by_hand_are_checked_again_then_merged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    repo = make_fleet_repo(tmp_path)
    monkeypatch.setattr(fleet, "update_worktree", Update({"updated.txt": "broken\n"}))
    monkeypatch.setattr(
        fleet,
        "run_checks",
        lambda root: ["ruff"] if (root / "updated.txt").read_text() == "broken\n" else [],
    )

    prepare(tmp_path, "y")
    assert "failed checks (ruff)" in capfd.readouterr().out
    (worktree,) = pending_worktrees(repo)
    (worktree / "updated.txt").write_text("fixed\n")
    prepare(tmp_path, "y")

    assert git(tmp_path / "origins" / "shop.git", "show", "develop:updated.txt") == "fixed"


def test_what_reached_develop_meanwhile_is_checked_with_the_update(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = make_fleet_repo(tmp_path)
    monkeypatch.setattr(fleet, "update_worktree", Update({"updated.txt": "new\n"}))
    seen: list[bool] = []

    def checks(root: Path) -> list[str]:
        seen.append((root / "later.txt").is_file())
        return []

    monkeypatch.setattr(fleet, "run_checks", checks)

    prepare(tmp_path, "n")
    (repo / "later.txt").write_text("x\n")
    git(repo, "add", "later.txt")
    git(repo, "commit", "-q", "-m", "feat: later")
    git(repo, "push", "-q", "origin", "HEAD:develop")
    prepare(tmp_path, "y")

    assert seen == [False, True]
    assert {"later.txt", "updated.txt"} <= set(published(tmp_path).splitlines())


def test_a_conflict_with_develop_leaves_the_worktree_on_its_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    repo = make_fleet_repo(tmp_path)
    monkeypatch.setattr(fleet, "update_worktree", Update({"config.txt": "theirs\n"}))

    def develop_moves(_: str) -> str:
        (repo / "config.txt").write_text("moved\n")
        git(repo, "commit", "-q", "-am", "feat: moved")
        git(repo, "push", "-q", "origin", "HEAD:develop")
        return "y"

    fleet.update_all(tmp_path / "code", allow_major=False, prepare=True, ask=develop_moves)

    (worktree,) = pending_worktrees(repo)
    assert git(worktree, "status", "--porcelain") == ""
    assert git(worktree, "branch", "--show-current").startswith("chore/ion-repo-update-")
    capfd.readouterr()
    prepare(tmp_path, "y")
    assert "conflicts with develop" in capfd.readouterr().out
    assert git(worktree, "status", "--porcelain") == ""


def test_work_left_by_an_unknown_run_is_neither_merged_nor_touched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    repo = make_fleet_repo(tmp_path)

    def crash(worktree: Path, **_: object) -> None:
        (worktree / "half.txt").write_text("half\n")
        raise KilnError("uv lock failed")

    monkeypatch.setattr(fleet, "update_worktree", crash)
    prepare(tmp_path, "y")
    capfd.readouterr()
    monkeypatch.setattr(fleet, "update_worktree", Update({}))
    prepare(tmp_path, "y")

    assert "left work in" in capfd.readouterr().out
    (worktree,) = pending_worktrees(repo)
    assert (worktree / "half.txt").read_text() == "half\n"
    assert "half.txt" not in published(tmp_path)


def test_a_worktree_holding_commits_is_not_removed(tmp_path: Path) -> None:
    repo = make_fleet_repo(tmp_path)
    worktree = repo / fleet.WORKTREES_DIR / "chore-ion-repo-update-x"
    fleet._create_worktree(repo, worktree, "chore/ion-repo-update-x", "develop")
    git(worktree, "commit", "-q", "--allow-empty", "-m", "chore: maj")

    with pytest.raises(KilnError, match="left work in"):
        fleet._create_worktree(repo, worktree, "chore/ion-repo-update-x", "develop")

    assert worktree.is_dir()


def test_a_merge_started_by_hand_is_not_committed_around(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    repo = make_fleet_repo(tmp_path)
    monkeypatch.setattr(fleet, "update_worktree", Update({"config.txt": "theirs\n"}))

    prepare(tmp_path, "n")
    (worktree,) = pending_worktrees(repo)
    (repo / "later.txt").write_text("x\n")
    git(repo, "add", "later.txt")
    git(repo, "commit", "-q", "-m", "feat: later")
    git(repo, "push", "-q", "origin", "HEAD:develop")
    git(worktree, "fetch", "-q", "origin")
    git(worktree, "merge", "-q", "--no-commit", "--no-ff", "origin/develop")
    capfd.readouterr()
    prepare(tmp_path, "y")

    assert "a merge is in progress" in capfd.readouterr().out
    assert git(worktree, "rev-parse", "-q", "--verify", "MERGE_HEAD")
    assert "later.txt" in published(tmp_path)
    assert git(tmp_path / "origins" / "shop.git", "show", "develop:config.txt") == "mine"
