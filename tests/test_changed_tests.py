"""`ion repo test --changed`: what is run for an edit; one run with the real testmon."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from ion_repo import changed_tests
from ion_repo.shell import KilnError
from ion_repo.stack import Command


def _git(directory: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", *arguments], cwd=directory, check=True, capture_output=True, text=True
    )
    return completed.stdout.strip()


def _write(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def _repo(root: Path, files: dict[str, str]) -> Path:
    root.mkdir(exist_ok=True)
    _git(root, "init", "-q", "-b", "develop")
    _write(root, files)
    _git(root, "add", "--all")
    _git(root, "commit", "-q", "-m", "chore: start")
    _git(root, "switch", "-q", "-c", "feat/x")
    return root


PYTHON_FILES = {
    "backend/pyproject.toml": '[project]\nname = "demo"\n',
    "backend/treasury/cash.py": "def cash() -> int:\n    return 1\n",
    "backend/treasury/test_cash.py": "def test_cash() -> None: ...\n",
}
FRONT_FILES = {
    "frontend/nuxt.config.ts": "export default {}\n",
    "frontend/package.json": json.dumps({"devDependencies": {"vitest": "5.0.3"}}),
    "frontend/pnpm-lock.yaml": "lockfileVersion: '9.0'\n",
    "frontend/app/utils/money.ts": "export const one = 1\n",
    "frontend/app/utils/date.ts": "export const two = 2\n",
}


@pytest.fixture
def ran(monkeypatch: pytest.MonkeyPatch) -> list[Command]:
    """The commands run, without running them; nothing is installed."""
    commands: list[Command] = []

    def record(root: Path, command: Command) -> int:
        commands.append(command)
        return 0

    monkeypatch.setattr(changed_tests, "_run_check", record)
    monkeypatch.setattr(changed_tests, "pnpm_behind", lambda folder: False)
    return commands


def _fake_uv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, code: int) -> None:
    """`uv` as far as the probe of testmon goes."""
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "uv").write_text(f"#!/bin/sh\nexit {code}\n")
    (tools / "uv").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}:{os.environ['PATH']}")


def test_nothing_edited_runs_nothing(tmp_path: Path, ran: list[Command]) -> None:
    root = _repo(tmp_path / "repo", PYTHON_FILES | FRONT_FILES)

    changed_tests.run_tests(root, changed_only=True)

    assert ran == []


def test_a_python_edit_runs_testmon_with_its_data_in_the_git_folder(
    tmp_path: Path, ran: list[Command], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path / "repo", PYTHON_FILES)
    _fake_uv(tmp_path, monkeypatch, code=0)
    _write(root, {"backend/treasury/cash.py": "def cash() -> int:\n    return 2\n"})

    changed_tests.run_tests(root, changed_only=True)

    data = root / ".git/ion-repo/testmon/backend"
    assert [command.argv for command in ran] == [
        ("env", f"TESTMON_DATAFILE={data}", "uv", "run", "--with", "pytest-testmon", "pytest",
         "-q", "--testmon")
    ]  # fmt: skip
    assert ran[0].label == "backend pytest"  # so that a Django one gets its CI job's databases
    assert _git(root, "status", "--porcelain") == "M backend/treasury/cash.py"


def test_coverage_is_off_for_a_subset(
    tmp_path: Path, ran: list[Command], monkeypatch: pytest.MonkeyPatch
) -> None:
    pyproject = '[dependency-groups]\ndev = ["pytest-cov"]\n'
    root = _repo(tmp_path / "repo", PYTHON_FILES | {"backend/pyproject.toml": pyproject})
    _fake_uv(tmp_path, monkeypatch, code=0)
    _write(root, {"backend/treasury/new.py": ""})  # not tracked yet: an edit all the same

    changed_tests.run_tests(root, changed_only=True)

    assert ran[0].argv[-1] == "--no-cov"


def test_without_testmon_the_changed_packages_tests_run(
    tmp_path: Path, ran: list[Command], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path / "repo", PYTHON_FILES)
    _fake_uv(tmp_path, monkeypatch, code=1)
    _write(root, {"backend/treasury/cash.py": "def cash() -> int:\n    return 2\n"})

    changed_tests.run_tests(root, changed_only=True)

    assert [command.argv for command in ran] == [("uv", "run", "pytest", "-q", "treasury")]


@pytest.mark.parametrize(("code", "is_failure"), [(0, False), (5, False), (1, True)])
def test_no_test_left_to_run_is_no_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: int, is_failure: bool
) -> None:
    root = _repo(tmp_path / "repo", PYTHON_FILES)
    _fake_uv(tmp_path, monkeypatch, code=0)
    _write(root, {"backend/treasury/cash.py": ""})
    monkeypatch.setattr(changed_tests, "_run_check", lambda root, command: code)

    if is_failure:
        with pytest.raises(KilnError, match="backend pytest"):
            changed_tests.run_tests(root, changed_only=True)
    else:
        changed_tests.run_tests(root, changed_only=True)


def test_a_front_edit_runs_the_related_specs(tmp_path: Path, ran: list[Command]) -> None:
    root = _repo(tmp_path / "repo", FRONT_FILES)
    _write(root, {"frontend/app/utils/money.ts": "export const one = 2\n"})

    changed_tests.run_tests(root, changed_only=True)

    assert [(command.directory, command.argv) for command in ran] == [
        ("frontend", ("pnpm", "exec", "vitest", "related", "--run", "--passWithNoTests",
                      "app/utils/money.ts"))
    ]  # fmt: skip


@pytest.mark.parametrize("edit", ["frontend/nuxt.config.ts", "frontend/package.json"])
def test_a_change_no_import_tells_runs_every_spec(
    tmp_path: Path, ran: list[Command], edit: str
) -> None:
    root = _repo(tmp_path / "repo", FRONT_FILES)
    _write(root, {edit: (root / edit).read_text() + "\n"})

    changed_tests.run_tests(root, changed_only=True)

    assert ran[0].argv == ("pnpm", "exec", "vitest", "run", "--passWithNoTests")


def test_a_deleted_front_file_runs_every_spec(tmp_path: Path, ran: list[Command]) -> None:
    root = _repo(tmp_path / "repo", FRONT_FILES)
    (root / "frontend/app/utils/date.ts").unlink()

    changed_tests.run_tests(root, changed_only=True)

    assert ran[0].argv == ("pnpm", "exec", "vitest", "run", "--passWithNoTests")


def test_an_npm_front_runs_vitest_through_npm(tmp_path: Path, ran: list[Command]) -> None:
    files = {name: text for name, text in FRONT_FILES.items() if "pnpm-lock" not in name}
    root = _repo(tmp_path / "repo", files | {"frontend/package-lock.json": "{}\n"})
    _write(root, {"frontend/app/utils/money.ts": ""})

    changed_tests.run_tests(root, changed_only=True)

    assert ran[0].argv[:6] == ("npm", "exec", "--no", "--", "vitest", "related")


def test_without_changed_every_suite_runs(tmp_path: Path, ran: list[Command]) -> None:
    files = dict(FRONT_FILES)
    files["frontend/package.json"] = json.dumps(
        {"scripts": {"test": "vitest run"}, "devDependencies": {"vitest": "5.0.3"}}
    )
    root = _repo(tmp_path / "repo", PYTHON_FILES | files)

    changed_tests.run_tests(root)

    assert [command.argv for command in ran] == [
        ("uv", "run", "pytest", "-q"),
        ("pnpm", "test"),
    ]


def test_a_new_worktree_starts_from_the_main_tree_s_data(
    tmp_path: Path, ran: list[Command], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path / "repo", PYTHON_FILES)
    main_data = changed_tests._testmon_data(root, "backend")
    subprocess.run(
        ["python3", "-c", "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); "
         "c.execute('create table seen(x)'); c.commit()", str(main_data)],
        check=True,
    )  # fmt: skip
    _git(root, "worktree", "add", "-q", str(tmp_path / "other"), "-b", "feat/y")

    data = changed_tests._testmon_data(tmp_path / "other", "backend")

    assert data != main_data and data.read_bytes()


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv needed")
def test_testmon_runs_only_what_an_edit_reaches(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    pyproject = (
        '[project]\nname = "probe"\nversion = "0"\nrequires-python = ">=3.14"\n'
        '[dependency-groups]\ndev = ["pytest"]\n'
        '[tool.pytest.ini_options]\npythonpath = ["."]\n'
    )
    root = _repo(
        tmp_path / "repo",
        {
            ".gitignore": ".venv/\n__pycache__/\n.pytest_cache/\n",
            "backend/pyproject.toml": pyproject,
            "backend/a.py": "def a() -> int:\n    return 1\n",
            "backend/b.py": "def b() -> int:\n    return 2\n",
            "backend/tests/test_a.py": "from a import a\n\ndef test_a():\n    assert a() == 1\n",
            "backend/tests/test_b.py": "from b import b\n\ndef test_b():\n    assert b() == 2\n",
        },
    )
    if changed_tests._testmon_argv(root, "backend") is None:
        pytest.skip("pytest-testmon cannot be downloaded")
    _write(root, {"backend/a.py": "def a() -> int:\n    return 1 + 0\n"})
    changed_tests.run_tests(root, changed_only=True)
    assert "2 passed" in capfd.readouterr().out

    _write(root, {"backend/a.py": "def a() -> int:\n    return 2 - 1\n"})
    changed_tests.run_tests(root, changed_only=True)

    assert "1 passed" in capfd.readouterr().out
