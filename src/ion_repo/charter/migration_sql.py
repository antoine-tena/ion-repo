"""The PostgreSQL of Django migrations, printed without a database.

Run by the Python of the project the migrations belong to (`uv run --project <backend> python
migration_sql.py`), never imported by ion-repo: ion-repo has no Django. It prints one JSON list
`[{"file": ..., "sql": ...}]` on stdout, what `manage.py sqlmigrate` would write for each file
given, forwards.

`sqlmigrate` opens a connection, if only to quote a literal. Here the PostgreSQL schema editor
writes its statements without one: literals are quoted by psycopg alone, and the transaction
and the server version the editor asks for are given. An operation that has to look at the
database (dropping an index it finds by introspection) cannot be rendered; it is reported on
`error`, not skipped.

Usage: migration_sql.py <backend dir> <migration file>...
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

# PostgreSQL 16: the version of the template's compose file and CI. Only the statements that
# depend on the server's version change with it.
POSTGRES_VERSION_NUMBER = 160000


def quote_offline() -> None:
    """Makes the PostgreSQL backend write its statements without an open connection."""
    from django.db.backends.postgresql.operations import DatabaseOperations
    from django.db.backends.postgresql.schema import DatabaseSchemaEditor
    from psycopg import sql

    def quote_value(_editor: object, value: object) -> str:
        return str(sql.quote(value))

    def compose_sql(_operations: object, statement: str, params: object) -> str:
        if not params:
            return statement
        values = params if isinstance(params, tuple | list) else (params,)
        return statement % tuple(sql.quote(value) for value in values)

    DatabaseSchemaEditor.quote_value = quote_value  # type: ignore[method-assign]
    DatabaseOperations.compose_sql = compose_sql  # type: ignore[method-assign]


def refuse_the_database() -> None:
    """A cursor is never opened: an operation that needs one fails with a message that says so."""
    from django.db.backends.base.base import BaseDatabaseWrapper

    def cursor(_connection: object) -> Any:  # noqa: ANN401
        raise RuntimeError("this operation reads the database, which this command never opens")

    BaseDatabaseWrapper.cursor = cursor  # type: ignore[method-assign]


def app_label(path: Path) -> str:
    """The label of the app whose `migrations` folder holds the file."""
    from django.apps import apps

    app_folder = path.parent.parent
    for config in apps.get_app_configs():
        if Path(config.path).resolve() == app_folder:
            return str(config.label)
    raise SystemExit(f"{path}: no installed app lives in {app_folder}")


def render(path: Path) -> str:
    """The SQL the migration runs forwards, as `sqlmigrate` prints it."""
    from django.db import connection
    from django.db.migrations.loader import MigrationLoader

    label = app_label(path)
    spec = importlib.util.spec_from_file_location(f"lint_{label}_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"{path}: not a Python module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    migration = module.Migration(path.stem, label)
    # The state the migration starts from is the one its dependencies leave.
    loader = MigrationLoader(None, replace_migrations=False)
    parents = [key for dep in migration.dependencies if (key := loader.check_key(dep, label))]
    state = loader.project_state(parents)
    # atomic=False: opening the transaction is what would ask for a connection.
    with connection.schema_editor(collect_sql=True, atomic=False) as editor:
        migration.apply(state, editor, collect_sql=True)
    return "\n".join(editor.collected_sql)


def main(arguments: list[str]) -> int:
    backend, *files = arguments
    sys.path.insert(0, backend)
    import django

    django.setup()
    from django.db import connection

    quote_offline()
    refuse_the_database()
    # The server's version, which the editor reads from the connection.
    connection.__dict__["pg_version"] = POSTGRES_VERSION_NUMBER
    rendered = []
    for file in files:
        path = Path(file).resolve()
        try:
            rendered.append({"file": file, "sql": render(path)})
        except Exception as error:
            rendered.append({"file": file, "error": f"{type(error).__name__}: {error}"})
    sys.stdout.write(json.dumps(rendered))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
