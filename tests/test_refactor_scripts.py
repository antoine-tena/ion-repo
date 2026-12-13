"""The two scripts the refactor skills lean on: the public surface and the sizes."""

import subprocess
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / "plugins" / "repo" / "skills"


def run(script: str, *arguments: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(SKILLS / script), *arguments],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def make_repo(root: Path) -> None:
    (root / "cli.py").write_text(
        "import argparse\np = argparse.ArgumentParser()\n"
        "p.add_argument('--kill')\nsub = p.add_subparsers()\nsub.add_parser('scan')\n"
    )
    (root / "pyproject.toml").write_text('[project.scripts]\nsweep = "sweep.cli:main"\n')
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)


def test_surface_lists_a_cli_s_options_and_entry_points(tmp_path: Path) -> None:
    make_repo(tmp_path)
    result = run("tidy/scripts/surface.py", cwd=tmp_path)
    assert "option --kill" in result.stdout
    assert "subcommand scan" in result.stdout
    assert "entry point sweep = sweep.cli:main" in result.stdout


def test_surface_says_when_it_is_empty(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "README.md").write_text("x")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    assert "empty" in run("tidy/scripts/surface.py", cwd=tmp_path).stderr


def test_sizes_fails_on_a_folder_without_tracked_files(tmp_path: Path) -> None:
    make_repo(tmp_path)
    result = run("split/scripts/sizes.py", "back", cwd=tmp_path)
    assert result.returncode != 0
    assert "no tracked file" in result.stderr
