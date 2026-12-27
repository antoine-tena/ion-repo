"""pnpm updates from a fresh worktree, without `node_modules`."""

import os
from pathlib import Path

import pytest

from ion_repo.deps import update_node

FAKE_PNPM = """#!/bin/sh
case "$1" in
  install) mkdir -p node_modules ;;
  outdated)
    if [ -d node_modules ]; then
      echo '{"nuxt": {"current": "4.6.2", "latest": "4.7.0", "dependencyType": "dependencies"}}'
    else
      echo '{"nuxt": {"wanted": "4.6.2", "latest": "4.7.0", "dependencyType": "dependencies"}}'
    fi ;;
  add) echo "$@" > added.txt ;;
esac
"""


def test_pnpm_update_installs_before_reading_outdated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    pnpm = bin_dir / "pnpm"
    pnpm.write_text(FAKE_PNPM)
    pnpm.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    project_dir = tmp_path / "frontend"
    project_dir.mkdir()

    update_node(project_dir, allow_major=False)

    assert (project_dir / "added.txt").read_text().split() == ["add", "nuxt@4.7.0"]


FAKE_PNPM_NEW_MAJORS = """#!/bin/sh
case "$1" in
  outdated)
    echo '{"typescript": {"current": "5.9.3", "latest": "7.0.2"},
      "@types/node": {"current": "24.19.1", "latest": "26.6.12"}}' ;;
  view)
    case "$2" in
      typescript) echo '["5.9.3", "6.0.2", "6.0.3", "6.1.0-beta", "7.0.2"]' ;;
      *) echo '["24.19.1", "24.9.0", "24.19.5", "26.6.12"]' ;;
    esac ;;
  add) echo "$@" >> added.txt ;;
esac
"""


@pytest.mark.parametrize(
    ("allow_major", "added"),
    [
        (True, ["add", "typescript@6.0.3", "@types/node@24.19.5"]),
        (False, ["add", "@types/node@24.19.5"]),
    ],
)
def test_update_never_passes_a_held_major(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, allow_major: bool, added: list[str]
) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    pnpm = bin_dir / "pnpm"
    pnpm.write_text(FAKE_PNPM_NEW_MAJORS)
    pnpm.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    project_dir = tmp_path / "frontend"
    project_dir.mkdir()
    (project_dir / ".nvmrc").write_text("24\n")

    update_node(project_dir, allow_major=allow_major)

    assert (project_dir / "added.txt").read_text().split() == added


FAKE_PNPM_OUTDATED_ITSELF = """#!/bin/sh
case "$1" in
  outdated) echo '{"pnpm": {"current": "12.8.1", "latest": "12.31.0"},
    "vitest": {"current": "5.0.0", "latest": "5.1.0", "dependencyType": "devDependencies"}}' ;;
  add) shift; echo "$@" > added.txt ;;
esac
"""


def test_update_leaves_the_manager_itself_to_its_pin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """pnpm 12 lists itself as outdated: its version is `packageManager`, set by the template."""
    pnpm = tmp_path / "pnpm"
    pnpm.write_text(FAKE_PNPM_OUTDATED_ITSELF)
    pnpm.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")

    update_node(tmp_path, allow_major=False)

    assert (tmp_path / "added.txt").read_text().split() == ["--save-dev", "vitest@5.1.0"]
