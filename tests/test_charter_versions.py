"""`stack-versions` ban: the stack's versions agree across sources and with docs/versions.md
(ion-repo#T-417)."""

import subprocess
from pathlib import Path

import pytest
from test_template import generate

from ion_repo.charter.cli import main
from ion_repo.charter.config import load
from ion_repo.charter.repo import Repo
from ion_repo.charter.versions import stack_versions

CHARTER = '[bans.stack-versions]\nid = "VERSIONS"\n'
TABLE = (
    "| Component | Version |\n|---|---|\n| Python | 3.14 |\n| Node.js | 24 |\n| PostgreSQL | 16 |\n"
)
PACKAGE = '{"engines": {"node": ">=24"}, "devDependencies": {"@types/node": "^22"}}'
FILES = {
    "docs/versions.md": TABLE,
    "backend/.python-version": "3.14\n",
    "backend/Containerfile": "FROM ghcr.io/astral-sh/uv:python3.14-trixie-slim@sha256:abc\n",
    "frontend/Containerfile": "FROM docker.io/library/node:24-trixie-slim@sha256:abc\n",
    "frontend/.nvmrc": "24\n",
    "frontend/package.json": PACKAGE,
    "compose.yaml": "services:\n  db:\n    image: docker.io/library/postgres:16-alpine\n",
    ".github/workflows/ci.yml": "steps:\n  - with:\n      node-version: 24\n",
}


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "charter.toml").write_text(CHARTER)
    for relative, text in FILES.items():
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_text(text)
    return tmp_path


def run(root: Path) -> list[str]:
    return stack_versions(Repo(root, load(root)), {})


def test_a_consistent_stack_passes(repo: Path) -> None:
    assert run(repo) == []


def test_an_image_drifting_from_the_others_is_found(repo: Path) -> None:
    (repo / "frontend/Containerfile").write_text("FROM docker.io/library/node:22-slim\n")
    [problem] = run(repo)
    assert "Node.js: different versions across sources" in problem
    assert "frontend/Containerfile: 22" in problem


def test_a_table_left_behind_is_found(repo: Path) -> None:
    (repo / "docs/versions.md").write_text(TABLE.replace("PostgreSQL | 16", "PostgreSQL | 15"))
    [problem] = run(repo)
    assert "docs/versions.md says 15, sources say 16" in problem


def test_a_declared_component_missing_from_the_table_is_found(repo: Path) -> None:
    (repo / "docs/versions.md").write_text(TABLE.replace("| Python | 3.14 |\n", ""))
    assert "Python: not in the table" in run(repo)[0]


def test_a_missing_table_is_found(repo: Path) -> None:
    (repo / "docs/versions.md").unlink()
    assert "docs/versions.md is missing" in run(repo)[0]


def test_a_python_minor_drift_is_found_but_a_patch_is_not(repo: Path) -> None:
    (repo / "backend/.python-version").write_text("3.14.2\n")
    assert run(repo) == []
    (repo / "backend/.python-version").write_text("3.13\n")
    assert "Python: different versions" in run(repo)[0]


def test_a_component_nothing_declares_is_not_required(repo: Path) -> None:
    (repo / "compose.yaml").unlink()
    (repo / "docs/versions.md").write_text(TABLE.replace("| PostgreSQL | 16 |\n", ""))
    assert run(repo) == []


def test_the_versions_command_fails_on_drift_and_passes_when_clean(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(repo)
    monkeypatch.setattr("sys.argv", ["charter", "versions"])
    assert main() == 0
    (repo / "frontend/.nvmrc").write_text("22\n")
    assert main() == 1
    assert "[VERSIONS]" in capsys.readouterr().out


@pytest.mark.parametrize("language", ["en", "fr"])
@pytest.mark.parametrize(
    ("backend", "frontend", "size"),
    [("django", "nuxt", "large"), ("fastapi", "next", "medium"), ("none", "tauri", "small"),
     ("data", "streamlit", "large"), ("cli", "none", "tiny")],
)  # fmt: skip
def test_a_generated_repo_passes_its_own_check(
    tmp_path: Path, backend: str, frontend: str, size: str, language: str
) -> None:
    root = generate(
        tmp_path / "demo", backend=backend, frontend=frontend, size=size, language_docs=language
    )
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    assert (root / "docs/versions.md").is_file()
    assert run(root) == []
