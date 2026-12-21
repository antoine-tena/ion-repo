"""`WorktreeCreate` and `WorktreeRemove` hooks in `plugins/repo/hooks/`."""

import json
import os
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
    (path / ".gitignore").write_text(".env\n", encoding="utf-8")
    _git(path, "add", ".gitignore")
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
    proc = subprocess.Popen(["sleep", "60"], start_new_session=True)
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
