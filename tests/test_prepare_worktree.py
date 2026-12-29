import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

from ion_repo import worktree
from ion_repo.dev import ports


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def test_worktree_copies_ignored_env_and_skips_tracked_example(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "develop")
    (repo / ".gitignore").write_text(
        ".env\n.env.*\n!.env.example\nbackend/.env\n.vercel/\n", encoding="utf-8"
    )
    backend = repo / "backend"
    backend.mkdir()
    (backend / ".env.example").write_text("SECRET_KEY=changeme\n", encoding="utf-8")
    _git(repo, "add", ".gitignore", "backend/.env.example")
    _git(repo, "commit", "-q", "-m", "init")

    env_content = "SECRET_KEY=real-local-secret\n"
    (backend / ".env").write_text(env_content, encoding="utf-8")
    link = repo / "frontend" / ".vercel" / "project.json"
    link.parent.mkdir(parents=True)
    link.write_text("{}\n", encoding="utf-8")
    # Modify tracked .env.example locally without committing: the ignore rule must not copy it.
    (backend / ".env.example").write_text("SECRET_KEY=dirty-main-tree\n", encoding="utf-8")

    created = worktree.create_worktree(repo, "feat/my-branch")

    assert created == repo / ".claude" / "worktrees" / "feat-my-branch"
    assert created.is_dir()
    assert (created / "backend" / ".env").read_text(encoding="utf-8") == env_content
    assert (created / "backend" / ".env.example").read_text(encoding="utf-8") == (
        "SECRET_KEY=changeme\n"
    )
    assert (created / "frontend" / ".vercel" / "project.json").read_text(encoding="utf-8") == "{}\n"
    assert capsys.readouterr().out.strip().splitlines()[-1] == str(created)


def test_worktree_shifts_copied_env_ports_by_worktree_offset(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "develop")
    (repo / ".gitignore").write_text(".env\n.env.*\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-q", "-m", "init")

    (repo / ".env").write_text(
        "# local ports\n"
        "PORT=8000\n"
        'NUXT_PORT="3000"\n'
        "API_URL=http://localhost:8000/api\n"
        "TIMEOUT=3000\n",
        encoding="utf-8",
    )

    created = worktree.create_worktree(repo, "feat/port-check")
    offset = ports.port_offset("feat-port-check")

    copied = (created / ".env").read_text(encoding="utf-8")
    assert f"PORT={8000 + offset}" in copied
    assert f'NUXT_PORT="{3000 + offset}"' in copied
    assert f"API_URL=http://localhost:{8000 + offset}/api" in copied
    assert "TIMEOUT=3000" in copied


def test_worktree_leaves_out_a_repository_nested_in_an_ignored_folder(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "develop")
    (repo / ".gitignore").write_text("private/\n.env\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-q", "-m", "init")
    nested = repo / "private" / "clone"
    nested.mkdir(parents=True)
    _git(nested, "init", "-q")
    (nested / ".env").write_text("KEY=nested\n", encoding="utf-8")
    (repo / ".env").write_text("KEY=local\n", encoding="utf-8")

    created = worktree.create_worktree(repo, "feat/nested")

    assert (created / ".env").read_text(encoding="utf-8") == "KEY=local\n"
    assert not (created / "private").exists()


def test_worktree_attaches_a_branch_that_already_exists(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q", "-b", "develop")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "init")
    _git(tmp_path, "branch", "feat/started")

    created = worktree.create_worktree(tmp_path, "feat/started")

    head = subprocess.run(
        ["git", "branch", "--show-current"], cwd=created, capture_output=True, text=True, check=True
    )
    assert head.stdout.strip() == "feat/started"


def test_worktree_survives_a_fetch_that_lost_the_race(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _git(tmp_path, "init", "-q", "--bare", "-b", "develop", "remote.git")
    _git(tmp_path, "init", "-q", "-b", "develop", "repo")
    repo = tmp_path / "repo"
    _git(repo, "commit", "-q", "--allow-empty", "-m", "init")
    _git(repo, "remote", "add", "origin", str(tmp_path / "remote.git"))
    _git(repo, "push", "-q", "origin", "develop")
    # A `git` that loses the first fetch of the ref, as git does to one of two fetching at once.
    shim = tmp_path / "bin" / "git"
    shim.parent.mkdir()
    lost = tmp_path / "lost"
    shim.write_text(
        f'#!/bin/sh\nif [ "$1" = fetch ] && [ ! -e {lost} ]; then : > {lost}; exit 1; fi\n'
        f'exec {shutil.which("git")} "$@"\n',
        encoding="utf-8",
    )
    shim.chmod(0o755)
    monkeypatch.setenv("PATH", f"{shim.parent}{os.pathsep}{os.environ['PATH']}")

    assert worktree.create_worktree(repo, "feat/race").is_dir()
    assert lost.exists()


def test_the_wheel_ships_every_script_the_preparation_calls() -> None:
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    included = project["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    scripts = root / "plugins" / "repo" / "scripts"
    needed = {"prepare-worktree.sh"}
    for name in ("prepare-worktree.sh", "warm-caches.sh"):
        text = (scripts / name).read_text(encoding="utf-8")
        needed.update(re.findall(r'\$\(dirname "\$0"\)/([\w.-]+)', text))

    assert "offset-env.py" in needed
    assert {f"plugins/repo/scripts/{name}" for name in needed} <= set(included)
