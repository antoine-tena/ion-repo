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


def _django_project(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A repo without backend/.env, its database in the compose file; no check is run."""
    (root / "backend").mkdir()
    (root / "backend" / ".env.example").write_text("DJANGO_SECRET_KEY=\n")
    (root / "compose.yaml").write_text("services:\n  db:\n    image: postgres\n")
    monkeypatch.setattr(check, "load_stack", lambda _root: Stack("django", "none", True))
    monkeypatch.setattr(check, "_check_commands", lambda *_: [])


def test_a_written_env_says_how_to_start_its_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _django_project(tmp_path, monkeypatch)
    check.run_checks(tmp_path)
    printed = capsys.readouterr()
    assert "podman-compose -f compose.yaml up -d db" in printed.out + printed.err


def test_an_env_kept_or_a_database_started_says_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _django_project(tmp_path, monkeypatch)
    monkeypatch.setattr(check, "_needs_compose_databases", lambda _root: True)
    monkeypatch.setattr("shutil.which", lambda _name: "/usr/bin/podman")
    check.run_checks(tmp_path, with_tests=True)
    check.run_checks(tmp_path)
    printed = capsys.readouterr()
    assert "up -d" not in printed.out + printed.err


@pytest.mark.parametrize(
    ("with_tests", "message"),
    [(False, "All checks pass (tests not run: --tests)."), (True, "All checks pass.")],
)
def test_the_verdict_says_when_no_test_was_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    with_tests: bool,
    message: str,
) -> None:
    monkeypatch.setattr(check, "run_checks", lambda *_: [])
    monkeypatch.setattr(check, "_needs_compose_databases", lambda _root: False)
    monkeypatch.setattr(check, "_relay_rulesets", lambda _root: None)
    check.check_project(tmp_path, with_tests=with_tests, is_all=True)
    printed = capsys.readouterr()
    assert message in printed.out + printed.err


def test_checks_share_one_step(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from ion_repo.stack import Command

    steps: list[str] = []
    monkeypatch.setattr(check, "load_stack", lambda _root: Stack("cli", "none", False, "."))
    monkeypatch.setattr(check, "step", steps.append)
    monkeypatch.setattr(check, "_run_check", lambda *_args: 0)
    monkeypatch.setattr(
        check,
        "_check_commands",
        lambda *_args: [
            Command("root ruff check", ".", ("uv", "run", "ruff", "check", ".")),
            Command("root mypy", ".", ("uv", "run", "mypy")),
        ],
    )

    assert check.run_checks(tmp_path) == []
    assert steps == ["Checks"]


def test_no_checks_opens_no_step(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    steps: list[str] = []
    monkeypatch.setattr(check, "load_stack", lambda _root: Stack("cli", "none", False, "."))
    monkeypatch.setattr(check, "step", steps.append)
    monkeypatch.setattr(check, "_check_commands", lambda *_args: [])

    assert check.run_checks(tmp_path) == []
    assert steps == []
