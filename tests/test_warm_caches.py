"""`warm-caches.sh`: a new worktree gets the main tree's mypy and ruff caches, never a stale one
(annski#T-411)."""

import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "plugins/repo/scripts/warm-caches.sh"


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def warm(worktree: Path) -> str:
    done = subprocess.run(
        ["bash", str(SCRIPT), str(worktree)], check=True, capture_output=True, text=True
    )
    return done.stdout


@pytest.fixture
def trees(tmp_path: Path) -> tuple[Path, Path]:
    main = tmp_path / "demo"
    for folder in ("backend", "tools"):
        (main / folder).mkdir(parents=True)
        (main / folder / "uv.lock").write_text("lock 1\n")
        (main / folder / "pyproject.toml").write_text("[tool.mypy]\n")
    (main / ".gitignore").write_text(".mypy_cache\n.ruff_cache\n.claude/worktrees\n")
    git(main, "init", "-q", "-b", "develop")
    git(main, "add", "-A")
    git(main, "commit", "-qm", "start")
    for folder in ("backend", "tools"):
        (main / folder / ".mypy_cache").mkdir()
        (main / folder / ".mypy_cache/entry.json").write_text("warm\n")
        (main / folder / ".ruff_cache").mkdir()
        (main / folder / ".ruff_cache/entry").write_text("warm\n")
    worktree = main / ".claude/worktrees/work"
    git(main, "worktree", "add", "-q", "--no-track", str(worktree), "-b", "feat/work", "develop")
    return main, worktree


def test_a_new_worktree_gets_the_main_trees_caches(trees: tuple[Path, Path]) -> None:
    _, worktree = trees
    warm(worktree)
    assert (worktree / "backend/.mypy_cache/entry.json").read_text() == "warm\n"
    assert (worktree / "backend/.ruff_cache/entry").exists()
    assert (worktree / "tools/.mypy_cache/entry.json").exists()


def test_a_changed_lockfile_leaves_that_folder_cold(trees: tuple[Path, Path]) -> None:
    _, worktree = trees
    (worktree / "backend/uv.lock").write_text("lock 2\n")
    output = warm(worktree)
    assert not (worktree / "backend/.mypy_cache").exists()
    assert not (worktree / "backend/.ruff_cache").exists()
    assert "caches cold" in output


def test_a_changed_tool_config_leaves_that_folder_cold(trees: tuple[Path, Path]) -> None:
    _, worktree = trees
    (worktree / "backend/pyproject.toml").write_text("[tool.mypy]\nstrict = true\n")
    warm(worktree)
    assert not (worktree / "backend/.mypy_cache").exists()


def test_one_cold_folder_does_not_cool_the_other(trees: tuple[Path, Path]) -> None:
    _, worktree = trees
    (worktree / "backend/uv.lock").write_text("lock 2\n")
    warm(worktree)
    assert (worktree / "tools/.mypy_cache/entry.json").exists()


def test_the_main_tree_itself_is_left_alone(trees: tuple[Path, Path]) -> None:
    main, _ = trees
    assert warm(main) == ""
