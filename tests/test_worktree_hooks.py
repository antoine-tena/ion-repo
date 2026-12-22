"""`WorktreeCreate` and `WorktreeRemove` hooks in `plugins/repo/hooks/`."""

import json
import os
import runpy
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from ion_repo.dev import ports

HOOKS = Path(__file__).resolve().parent.parent / "plugins/repo/hooks"


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def _run_hook(script: str, payload: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOKS / script)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        cwd=HOOKS,
        check=False,
    )


def _init_repo(path: Path) -> Path:
    path.mkdir()
    _git(path, "init", "-q", "-b", "develop")
    (path / ".gitignore").write_text(".env\nlocal.cfg\n", encoding="utf-8")
    (path / "charter.toml").write_text("", encoding="utf-8")
    _git(path, "add", ".gitignore", "charter.toml")
    _git(path, "commit", "-q", "-m", "init")
    return path


def test_worktree_create_prepares_env_setup_and_prints_only_path(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "repo")
    (repo / ".env").write_text("PORT=8000\nAPI_URL=http://localhost:8000/api\n", encoding="utf-8")
    setup = repo / ".claude" / "worktree-setup.sh"
    setup.parent.mkdir(parents=True)
    setup.write_text('#!/usr/bin/env bash\ntouch "$1/.setup-ran"\n', encoding="utf-8")

    result = _run_hook(
        "worktree_create.py",
        {"hook_event_name": "WorktreeCreate", "cwd": str(repo), "name": "my-feature"},
    )

    assert result.returncode == 0, result.stderr
    expected = repo / ".claude" / "worktrees" / "my-feature"
    assert result.stdout.strip() == str(expected)
    assert expected.is_dir()
    assert (expected / ".setup-ran").is_file()

    offset = ports.port_offset("my-feature")
    env_text = (expected / ".env").read_text(encoding="utf-8")
    assert f"PORT={8000 + offset}" in env_text
    assert f"API_URL=http://localhost:{8000 + offset}/api" in env_text


def test_worktree_remove_stops_dev_servers_and_removes_prepared_worktree(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "repo")
    (repo / ".env").write_text("PORT=8000\n", encoding="utf-8")

    created = _run_hook(
        "worktree_create.py",
        {"hook_event_name": "WorktreeCreate", "cwd": str(repo), "name": "to-remove"},
    )
    assert created.returncode == 0, created.stderr
    worktree = Path(created.stdout.strip())
    git_dir = Path(_git(worktree, "rev-parse", "--path-format=absolute", "--git-dir"))

    # Simulate a running `ion repo dev` background process in that worktree.
    proc = subprocess.Popen(["sleep", "60"], cwd=worktree, start_new_session=True)
    try:
        state_dir = git_dir / "ion-repo-dev"
        state_dir.mkdir(parents=True)
        (state_dir / "fastapi.json").write_text(
            json.dumps({"pid": proc.pid, "port": 8123}), encoding="utf-8"
        )

        removed = _run_hook(
            "worktree_remove.py",
            {
                "hook_event_name": "WorktreeRemove",
                "cwd": str(repo),
                "worktree_path": str(worktree),
            },
        )
        assert removed.returncode == 0, removed.stderr
        assert not worktree.exists()
        assert proc.wait(timeout=5) != 0
        with pytest.raises(ProcessLookupError):
            os.kill(proc.pid, 0)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def _create(repo: Path, name: str) -> subprocess.CompletedProcess[str]:
    return _run_hook("worktree_create.py", {"cwd": str(repo), "name": name})


def test_worktree_create_enters_one_that_exists_and_attaches_an_existing_branch(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    _git(repo, "branch", "started")

    first, again = _create(repo, "started"), _create(repo, "started")

    assert first.returncode == again.returncode == 0, first.stderr + again.stderr
    assert first.stdout == again.stdout
    assert _git(Path(first.stdout.strip()), "branch", "--show-current") == "started"


def test_a_failed_preparation_leaves_the_worktree(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "repo")
    setup = repo / ".claude" / "worktree-setup.sh"
    setup.parent.mkdir()
    setup.write_text("exit 3\n", encoding="utf-8")

    result = _create(repo, "half")

    assert result.returncode == 0
    assert Path(result.stdout.strip()).is_dir()
    assert "worktree-setup.sh failed" in result.stderr


def test_a_repo_ion_repo_does_not_follow_gets_its_worktreeinclude_and_nothing_run(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    _git(repo, "rm", "-q", "charter.toml")
    _git(repo, "commit", "-q", "-m", "not followed")
    (repo / ".worktreeinclude").write_text("local.cfg\nnotes.txt\n", encoding="utf-8")
    for name in (".env", "local.cfg", "notes.txt"):  # notes.txt is not ignored: git's business
        (repo / name).write_text("x\n", encoding="utf-8")
    setup = repo / ".claude" / "worktree-setup.sh"
    setup.parent.mkdir()
    setup.write_text('touch "$1/.setup-ran"\n', encoding="utf-8")

    worktree = Path(_create(repo, "plain").stdout.strip())

    assert (worktree / "local.cfg").is_file()
    assert not any((worktree / name).exists() for name in (".env", "notes.txt", ".setup-ran"))


def test_worktree_remove_deletes_the_merged_branch_and_keeps_unmerged_commits(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path / "repo")
    for name in ("merged", "ahead"):
        worktree = Path(_create(repo, name).stdout.strip())
        if name == "ahead":
            _git(worktree, "commit", "-q", "--allow-empty", "-m", "only here")
        result = _run_hook("worktree_remove.py", {"worktree_path": str(worktree)})
        assert result.returncode == 0, result.stderr
        assert not worktree.exists()
    assert _git(repo, "branch", "--format=%(refname:short)").splitlines() == ["ahead", "develop"]


def test_worktree_remove_keeps_uncommitted_work(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "repo")
    worktree = Path(_create(repo, "dirty").stdout.strip())
    (worktree / "draft.txt").write_text("not committed\n", encoding="utf-8")
    result = _run_hook("worktree_remove.py", {"worktree_path": str(worktree)})
    assert result.returncode == 1
    assert "worktree kept" in result.stderr
    assert (worktree / "draft.txt").is_file()


def test_worktree_remove_never_deletes_the_main_tree_nor_a_locked_one(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "repo")
    locked = Path(_create(repo, "locked").stdout.strip())
    _git(repo, "worktree", "lock", str(locked))
    (tmp_path / "plain").mkdir()

    for path in (repo, locked, tmp_path / "plain"):
        result = _run_hook("worktree_remove.py", {"worktree_path": str(path)})
        assert result.returncode == 1
        assert "worktree kept" in result.stderr
        assert path.is_dir()


def test_the_env_files_and_ion_repo_dev_shift_by_the_same_offset() -> None:
    offsets = runpy.run_path(str(HOOKS.parent / "scripts/offset-env.py"))
    assert offsets["DEV_PORTS"] == set(ports.DEV_PORTS.values()) - {ports.DEV_PORTS["tauri"]}
    for name in map(str, range(3000)):
        offset = ports.port_offset(name)
        assert offset == offsets["port_offset"](name)
        assert not {port + offset for port in offsets["DEV_PORTS"]} & ports.PORTS_AVOIDED
