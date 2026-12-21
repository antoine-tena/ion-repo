import subprocess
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


def test_worktree_attaches_a_branch_that_already_exists(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q", "-b", "develop")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "init")
    _git(tmp_path, "branch", "feat/started")

    created = worktree.create_worktree(tmp_path, "feat/started")

    head = subprocess.run(
        ["git", "branch", "--show-current"], cwd=created, capture_output=True, text=True, check=True
    )
    assert head.stdout.strip() == "feat/started"
