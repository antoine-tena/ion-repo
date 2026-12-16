"""`ion repo check`: the commands it runs and what it says."""

from pathlib import Path

import pytest

from ion_repo import check
from ion_repo.stack import Stack


def _mypy_argv(root: Path) -> tuple[str, ...]:
    stack = Stack(backend="cli", frontend="none", has_podman=False, backend_dir=".")
    commands = check._check_commands(root, stack)
    return next(command.argv for command in commands if command.label == "root mypy")


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("pyproject.toml", '[tool.mypy]\nfiles = ["src"]\n'),
        ("pyproject.toml", '[tool.mypy]\npackages = ["tool"]\n'),
        ("mypy.ini", "[mypy]\nfiles = src\n"),
        ("setup.cfg", "[mypy]\nmodules = tool\n"),
    ],
)
def test_mypy_checks_what_its_config_names(tmp_path: Path, name: str, text: str) -> None:
    (tmp_path / name).write_text(text)
    assert _mypy_argv(tmp_path) == ("uv", "run", "mypy")


@pytest.mark.parametrize(
    "text", ["", "[tool.mypy]\nstrict = true\n", "[tool.ruff]\nfiles = 1\n", "not toml ["]
)
def test_mypy_checks_the_folder_when_its_config_names_nothing(tmp_path: Path, text: str) -> None:
    (tmp_path / "pyproject.toml").write_text(text)
    assert _mypy_argv(tmp_path) == ("uv", "run", "mypy", ".")
