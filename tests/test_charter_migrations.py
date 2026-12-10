"""`charter migrations`: Django migrations rendered to PostgreSQL without a database, linted by
squawk (ion-repo#T-462). The first tests fake the two tools; the last ones (`-m e2e`: uv, uvx and
the network) run the real ones on a generated project."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from test_template import generate

from ion_repo.charter import migrations
from ion_repo.charter.cli import main
from ion_repo.charter.config import load
from ion_repo.charter.repo import Repo

CHANGE_OF_TYPE = """from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("jobs", "0001_initial")]

    operations = [
        migrations.AlterField(
            model_name="outboxevent",
            name="event_type",
            field=models.TextField(),
        ),
    ]
"""
# A check constraint to drop: Django looks it up in the database, which is never opened.
NEEDS_THE_DATABASE = CHANGE_OF_TYPE.replace(
    "models.TextField()", "models.BigIntegerField(default=0)"
).replace('name="event_type"', 'name="retry_count"')
NEW_TABLE = """from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("jobs", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="Note",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("text", models.TextField(default="")),
            ],
        ),
    ]
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repo with two migrations in one Django project and one in a folder without manage.py."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "charter.toml").write_text("")
    files = {
        "backend/manage.py": "# a Django project\n",
        "backend/jobs/__init__.py": "",
        "backend/jobs/migrations/__init__.py": "",
        "backend/jobs/migrations/0001_initial.py": "",
        "backend/jobs/migrations/0002_note.py": "",
        "tools/stray/__init__.py": "",
        "tools/stray/migrations/0001_initial.py": "",
    }
    for relative, text in files.items():
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_text(text)
    return tmp_path


@pytest.fixture(autouse=True)
def _from_the_root(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Files are given relative to where pre-commit runs: the root of the repo."""
    monkeypatch.chdir(repo)


def _open(root: Path) -> Repo:
    return Repo(root, load(root))


def test_with_no_file_every_migration_of_a_django_project_is_listed(repo: Path) -> None:
    found = migrations.migration_files(_open(repo), [])
    assert found == [
        "backend/jobs/migrations/0001_initial.py",
        "backend/jobs/migrations/0002_note.py",
        "tools/stray/migrations/0001_initial.py",
    ]


def test_only_the_numbered_migrations_among_the_files_given_are_kept(repo: Path) -> None:
    given = [
        str(repo / "backend/jobs/migrations/0002_note.py"),
        str(repo / "backend/jobs/migrations/__init__.py"),
        str(repo / "backend/manage.py"),
        str(repo / "backend/jobs/migrations/0009_gone.py"),
    ]
    assert migrations.migration_files(_open(repo), given) == [
        "backend/jobs/migrations/0002_note.py"
    ]


def test_a_migration_without_a_manage_py_above_it_is_left_out(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = migrations.migration_files(_open(repo), [])
    groups = migrations.by_backend(_open(repo), paths)
    assert list(groups) == ["backend"]
    assert (
        "tools/stray/migrations/0001_initial.py: no manage.py above it" in capsys.readouterr().out
    )


def test_excluded_paths_are_applied_by_the_command_not_by_squawk(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / ".squawk.toml").write_text('excluded_paths = ["backend/jobs/migrations/0001_*"]\n')
    linted: list[list[str]] = []

    def lint(_repo: Repo, _backend: str, paths: list[str]) -> int:
        linted.append(paths)
        return 0

    monkeypatch.setattr(migrations, "lint_backend", lint)
    monkeypatch.setattr(migrations, "_on_path", lambda _tool: True)
    assert migrations.run(_open(repo), []) == 0
    assert linted == [["backend/jobs/migrations/0002_note.py"]]
    assert "0001_initial.py: left out by excluded_paths" in capsys.readouterr().out


def test_a_migration_squawk_refuses_fails_the_run(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sql = {
        "backend/jobs/migrations/0001_initial.py": 'CREATE TABLE "a" ("id" bigint);',
        "backend/jobs/migrations/0002_note.py": 'ALTER TABLE "a" ALTER COLUMN "id" TYPE text;',
    }
    monkeypatch.setattr(migrations, "_on_path", lambda _tool: True)
    monkeypatch.setattr(
        migrations,
        "render",
        lambda root, files: [{"file": f, "sql": sql[f"backend/{f}"]} for f in files],
    )
    refused = []

    def squawk(_repo: Repo, path: str, statements: str) -> bool:
        refused.append(path)
        return "TYPE" not in statements

    monkeypatch.setattr(migrations, "squawk_accepts", squawk)
    assert (
        migrations.run(
            _open(repo),
            ["backend/jobs/migrations/0001_initial.py", "backend/jobs/migrations/0002_note.py"],
        )
        == 1
    )
    assert refused == [
        "backend/jobs/migrations/0001_initial.py",
        "backend/jobs/migrations/0002_note.py",
    ]
    assert "1 of 2 refused" in capsys.readouterr().out


def test_a_migration_that_cannot_be_rendered_fails_with_the_way_out(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(migrations, "_on_path", lambda _tool: True)
    monkeypatch.setattr(
        migrations,
        "render",
        lambda root, files: [
            {"file": f, "error": "RuntimeError: reads the database"} for f in files
        ],
    )
    assert migrations.run(_open(repo), ["backend/jobs/migrations/0002_note.py"]) == 1
    out = capsys.readouterr().out
    assert "cannot be rendered to SQL without a database" in out
    assert "excluded_paths" in out


def test_without_uv_the_command_says_what_is_missing(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(migrations, "_on_path", lambda tool: tool != "uvx")
    assert migrations.run(_open(repo), []) == 2
    assert "needs uvx" in capsys.readouterr().out


def test_the_command_is_wired_in_the_charter_cli(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(repo)
    monkeypatch.setattr("sys.argv", ["charter", "migrations", "nothing.py"])
    assert main() == 0


# Networked and slow: uv installs the generated project, uvx fetches squawk.


@pytest.fixture(scope="module")
def django_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    if shutil.which("uv") is None or shutil.which("uvx") is None:
        pytest.skip("uv and uvx are needed")
    root = generate(tmp_path_factory.mktemp("migrations"), backend="django", frontend="none")
    subprocess.run(["uv", "sync", "--quiet"], cwd=root / "backend", check=True)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    return root


def _charter(root: Path, *files: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "uv",
            "run",
            "--project",
            str(Path(__file__).parent.parent),
            "charter",
            "migrations",
            *files,
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env={k: v for k, v in os.environ.items() if k != "DATABASE_URL"},
    )


@pytest.mark.e2e
def test_charter_migrations_accepts_every_migration_the_template_ships(
    django_project: Path,
) -> None:
    done = _charter(django_project)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "2 checked" in done.stdout


@pytest.mark.e2e
def test_charter_migrations_accepts_a_new_table(django_project: Path) -> None:
    path = django_project / "backend/jobs/migrations/0002_note.py"
    path.write_text(NEW_TABLE)
    try:
        done = _charter(django_project, str(path))
        assert done.returncode == 0, done.stdout + done.stderr
    finally:
        path.unlink()


@pytest.mark.e2e
def test_charter_migrations_refuses_a_column_type_change_without_any_database(
    django_project: Path,
) -> None:
    path = django_project / "backend/jobs/migrations/0002_note.py"
    path.write_text(CHANGE_OF_TYPE)
    try:
        done = _charter(django_project, str(path))
        assert done.returncode == 1, done.stdout + done.stderr
        assert "changing-column-type" in done.stdout
    finally:
        path.unlink()


@pytest.mark.e2e
def test_charter_migrations_reports_an_operation_that_reads_the_database(
    django_project: Path,
) -> None:
    path = django_project / "backend/jobs/migrations/0002_note.py"
    path.write_text(NEEDS_THE_DATABASE)
    try:
        done = _charter(django_project, str(path))
        assert done.returncode == 1, done.stdout + done.stderr
        assert "cannot be rendered to SQL without a database" in done.stdout
    finally:
        path.unlink()
