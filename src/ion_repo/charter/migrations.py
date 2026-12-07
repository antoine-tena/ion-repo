"""`charter migrations [files]`: the SQL of Django migrations, linted by squawk before it reaches
a big table. One copy here, instead of a script per project.

Each migration is rendered to the PostgreSQL it would run, without a database, by the project's
own Python (`uv run --project <backend>`, see `migration_sql.py`), then piped to squawk, run by
uvx at a pinned version like jscpd in `clones.py`. A rule that locks a table for long (a column
NOT NULL without default, an index built without CONCURRENTLY, a column type change…) fails the
run. Rules left out sit in the project's `.squawk.toml`; its `excluded_paths` is applied here,
since squawk ignores it on stdin.

With no file, every migration of the repo is linted; the pre-commit hook gives the changed ones.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tomllib
from fnmatch import fnmatch
from pathlib import Path

from ion_repo.charter.repo import Repo

SQUAWK = "squawk-cli==2.74.0"
CONFIG = ".squawk.toml"
RENDERER = Path(__file__).with_name("migration_sql.py")
# <app>/migrations/0001_name.py: the numbered files only, not `__init__.py`.
MIGRATION = re.compile(r"(?:^|/)[^/]+/migrations/\d{4}_[^/]*\.py$")
SETTINGS_MODULE = re.compile(r"""DJANGO_SETTINGS_MODULE["']\s*,\s*["']([\w.]+)["']""")
# PostgreSQL dialect, never connected to: the port is one nothing listens on.
OFFLINE_DATABASE_URL = "postgres://squawk@127.0.0.1:1/squawk"
OFFLINE_SECRET_KEY = "charter-migrations-never-used"
TIMEOUT_SECONDS = 120


def run(repo: Repo, files: list[str]) -> int:
    """Lints the migrations among `files` (every migration of the repo when none is given)."""
    paths = migration_files(repo, files)
    if not paths:
        print("Migrations: none to lint.")
        return 0
    if missing := [tool for tool in ("uv", "uvx") if not _on_path(tool)]:
        print(f"charter migrations needs {', '.join(missing)} (https://docs.astral.sh/uv/).")
        return 2
    excluded = excluded_paths(repo)
    failures = 0
    for backend, group in by_backend(repo, paths).items():
        linted = [path for path in group if not _is_excluded(path, excluded)]
        for path in set(group) - set(linted):
            print(f"{path}: left out by excluded_paths of {CONFIG}.")
        failures += lint_backend(repo, backend, linted)
    checked = len(paths)
    if failures:
        print(f"\nMigrations: {failures} of {checked} refused by squawk or not renderable.")
        return 1
    print(f"Migrations: {checked} checked, none locks a table for long.")
    return 0


def migration_files(repo: Repo, files: list[str]) -> list[str]:
    """The migration files among `files`, relative to the repo's root; all of them when empty."""
    if not files:
        return sorted(
            str(path.relative_to(repo.root))
            for path in repo.tracked("*.py", excluded=False)
            if MIGRATION.search(str(path.relative_to(repo.root)))
            and (path.parent.parent / "__init__.py").is_file()
        )
    root = repo.root.resolve()
    found = []
    for file in files:
        absolute = Path(file).resolve()
        if absolute.is_relative_to(root) and absolute.is_file():
            relative = absolute.relative_to(root).as_posix()
            if MIGRATION.search(relative):
                found.append(relative)
    return sorted(set(found))


def by_backend(repo: Repo, paths: list[str]) -> dict[str, list[str]]:
    """The migrations grouped by the Django project they belong to: the nearest folder above
    them with a `manage.py`. A migration with none is left out, and said so."""
    groups: dict[str, list[str]] = {}
    for path in paths:
        backend = next(
            (
                folder.relative_to(repo.root).as_posix()
                for folder in (repo.root / path).parents
                if folder.is_relative_to(repo.root) and (folder / "manage.py").is_file()
            ),
            None,
        )
        if backend is None:
            print(f"{path}: no manage.py above it, not a Django project: left out.")
            continue
        groups.setdefault(backend, []).append(path)
    return groups


def excluded_paths(repo: Repo) -> list[str]:
    """`excluded_paths` of the repo's `.squawk.toml`: migrations too small to matter."""
    config = repo.root / CONFIG
    if not config.is_file():
        return []
    return list(tomllib.loads(config.read_text(encoding="utf-8")).get("excluded_paths", []))


def _is_excluded(path: str, patterns: list[str]) -> bool:
    return any(fnmatch(path, pattern) for pattern in patterns)


def _on_path(tool: str) -> bool:
    from shutil import which

    return which(tool) is not None


def lint_backend(repo: Repo, backend: str, paths: list[str]) -> int:
    """The number of migrations of one Django project that squawk refuses or that cannot be
    rendered."""
    if not paths:
        return 0
    root = repo.root / backend
    rendered = render(root, [(repo.root / path).relative_to(root).as_posix() for path in paths])
    if isinstance(rendered, str):
        print(rendered)
        return len(paths)
    failures = 0
    for path, entry in zip(paths, rendered, strict=True):
        if "error" in entry:
            print(
                f"{path}: cannot be rendered to SQL without a database: {entry['error']}\n"
                f"  Read its SQL (manage.py sqlmigrate), then list the file under excluded_paths "
                f"of {CONFIG} if it is safe."
            )
            failures += 1
        elif entry["sql"].strip() and not squawk_accepts(repo, path, entry["sql"]):
            failures += 1
    return failures


def render(root: Path, files: list[str]) -> list[dict[str, str]] | str:
    """The SQL of each file by the project's Python, or what went wrong as a message."""
    settings = _settings_module(root)
    env = {
        **os.environ,
        # Never the project's own database, whatever its `.env` says.
        "DATABASE_URL": OFFLINE_DATABASE_URL,
        "DJANGO_SECRET_KEY": os.environ.get("DJANGO_SECRET_KEY", OFFLINE_SECRET_KEY),
        **({"DJANGO_SETTINGS_MODULE": settings} if settings else {}),
    }
    command = ["uv", "run", "--project", str(root), "python", str(RENDERER), str(root), *files]
    try:
        completed = subprocess.run(
            command,
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return f"{root}: rendering the migrations took more than {TIMEOUT_SECONDS} s."
    if completed.returncode != 0:
        return f"{root}: the project's Python could not render:\n{completed.stderr.strip()}"
    try:
        rendered: list[dict[str, str]] = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return f"{root}: unreadable answer of the renderer:\n{completed.stdout.strip()}"
    return rendered


def _settings_module(root: Path) -> str | None:
    """The settings module `manage.py` names, which the environment may already hold."""
    if os.environ.get("DJANGO_SETTINGS_MODULE"):
        return None
    manage = root / "manage.py"
    found = SETTINGS_MODULE.search(manage.read_text(encoding="utf-8")) if manage.is_file() else None
    return found[1] if found else None


def squawk_accepts(repo: Repo, path: str, statements: str) -> bool:
    """True when squawk accepts the SQL; its report goes to stdout under the migration's path."""
    config = repo.root / CONFIG
    # gcc: one plain line per finding, where the default report is drawn for a terminal.
    command = ["uvx", "--from", SQUAWK, "squawk", "--reporter", "gcc"]
    if config.is_file():
        command += ["--config", str(config)]
    command += ["--stdin-filepath", path]
    completed = subprocess.run(
        command,
        input=statements,
        cwd=repo.root,
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )
    print((completed.stdout + completed.stderr).rstrip())
    return completed.returncode == 0
