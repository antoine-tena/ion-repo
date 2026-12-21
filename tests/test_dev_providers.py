"""Widened `ion repo dev` detection: monorepos, Procfiles, task runners, devcontainers,
compose-only repos, and Railpack/Nixpacks-inspired language providers."""

import subprocess
from pathlib import Path

import pytest

from ion_repo.dev import containers, run_dev
from ion_repo.dev.processes import dev_processes, root_workspaces
from ion_repo.stack import Command


def test_heroku_procfile_runs_and_skips_release_phase(tmp_path: Path) -> None:
    (tmp_path / "Procfile").write_text(
        "release: python manage.py migrate\n"
        "web: gunicorn core.wsgi\n"
        "worker: celery -A core worker\n",
        encoding="utf-8",
    )

    assert dev_processes(tmp_path) == [
        Command("web", ".", ("sh", "-c", "gunicorn core.wsgi")),
        Command("worker", ".", ("sh", "-c", "celery -A core worker")),
    ]


def test_procfile_dev_overrides_procfile_of_same_name(tmp_path: Path) -> None:
    (tmp_path / "Procfile").write_text("web: gunicorn core.wsgi\n", encoding="utf-8")
    (tmp_path / "Procfile.dev").write_text("web: python manage.py runserver\n", encoding="utf-8")

    assert dev_processes(tmp_path) == [
        Command("web", ".", ("sh", "-c", "python manage.py runserver")),
    ]


def test_pnpm_workspace_monorepo_runs_each_app_when_root_has_no_dev_script(
    tmp_path: Path,
) -> None:
    (tmp_path / "pnpm-workspace.yaml").write_text(
        "packages:\n  - 'apps/*'\n  - '!apps/docs'\n",
        encoding="utf-8",
    )
    for app, script in (("web", "vite"), ("api", "tsx watch src/index.ts"), ("docs", "vitepress")):
        folder = tmp_path / "apps" / app
        folder.mkdir(parents=True)
        (folder / "package.json").write_text(
            f'{{"scripts": {{"dev": "{script}"}}}}',
            encoding="utf-8",
        )
        (folder / "pnpm-lock.yaml").touch()

    assert root_workspaces(tmp_path) == {"apps/web", "apps/api"}
    assert dev_processes(tmp_path) == [
        Command("apps-api-dev", "apps/api", ("pnpm", "run", "dev")),
        Command("apps-web-dev", "apps/web", ("pnpm", "run", "dev")),
    ]


def test_conventional_monorepo_subdirs_without_workspace_config(tmp_path: Path) -> None:
    (tmp_path / "api").mkdir()
    (tmp_path / "api/go.mod").write_text(
        "module example.com/api\nrequire github.com/go-chi/chi\n", encoding="utf-8"
    )
    (tmp_path / "api/main.go").write_text('package main\nimport "net/http"\n', encoding="utf-8")
    (tmp_path / "web").mkdir()
    (tmp_path / "web/package.json").write_text('{"scripts": {"dev": "vite"}}', encoding="utf-8")

    assert dev_processes(tmp_path) == [
        Command("api-go", "api", ("go", "run", ".")),
        Command("web-dev", "web", ("npm", "run", "dev")),
    ]


def test_nestjs_start_dev_script_is_detected(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(
        '{"scripts": {"start:dev": "nest start --watch", "start:prod": "node dist/main"}}',
        encoding="utf-8",
    )

    assert dev_processes(tmp_path) == [
        Command("start-dev", ".", ("npm", "run", "start:dev")),
    ]


def test_justfile_beats_makefile_and_picks_first_dev_target(tmp_path: Path) -> None:
    (tmp_path / "Justfile").write_text("build:\n\tcargo build\ndev:\n\tcargo watch\n", "utf-8")
    (tmp_path / "Makefile").write_text("serve:\n\tpython3 -m http.server\n", encoding="utf-8")

    assert dev_processes(tmp_path) == [Command("dev", ".", ("just", "dev"))]


def test_makefile_target_runs_when_no_package_or_justfile(tmp_path: Path) -> None:
    (tmp_path / "Makefile").write_text(
        ".PHONY: test run\ntest:\n\tpytest\nrun:\n\tpython3 app.py\n",
        encoding="utf-8",
    )

    assert dev_processes(tmp_path) == [Command("run", ".", ("make", "run"))]


def test_devcontainer_post_start_command_with_jsonc_comments(tmp_path: Path) -> None:
    (tmp_path / ".devcontainer").mkdir()
    (tmp_path / ".devcontainer/devcontainer.json").write_text(
        "{\n"
        "  // start the server\n"
        '  "name": "app",\n'
        '  "postStartCommand": "uvicorn main:app --reload",\n'
        "}\n",
        encoding="utf-8",
    )

    assert dev_processes(tmp_path) == [
        Command("devcontainer", ".", ("sh", "-c", "uvicorn main:app --reload")),
    ]


def test_compose_only_repo_runs_containers_without_asking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "compose.yaml").write_text(
        "services:\n  web:\n    image: nginx\n",
        encoding="utf-8",
    )
    called: list[tuple[Path, bool]] = []
    monkeypatch.setattr(containers, "up", lambda root, *, detached: called.append((root, detached)))

    run_dev(tmp_path)

    assert called == [(tmp_path, True)]


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (
            {
                "pyproject.toml": '[project]\ndependencies = ["fastapi", "uvicorn"]\n',
                "uv.lock": "",
                "app/main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
            },
            [
                Command(
                    "fastapi",
                    ".",
                    ("uv", "run", "uvicorn", "app.main:app", "--reload", "--port", "8000"),
                )
            ],
        ),
        (
            {
                "pyproject.toml": '[project]\ndependencies = ["fastapi", "uvicorn"]\n',
                "uv.lock": "",
                "main.py": "from fastapi import FastAPI\napp = FastAPI()\n",
            },
            [Command("fastapi", ".", ("uv", "run", "uvicorn", "main:app", "--reload"))],
        ),
        (
            {
                "requirements.txt": "flask==3.0.0\n",
                "poetry.lock": "",
                "app.py": "from flask import Flask\napp = Flask(__name__)\n",
            },
            [Command("flask", ".", ("poetry", "run", "flask", "run", "--debug"))],
        ),
        (
            {
                "deno.jsonc": '// deno\n{"tasks": {"dev": "deno run --watch main.ts"}}\n',
            },
            [Command("deno", ".", ("deno", "task", "dev"))],
        ),
        (
            {
                "package.json": '{"dependencies": {"express": "^4.18.0"}}',
                "server.js": "console.log('hi')",
            },
            [Command("node", ".", ("node", "--watch", "server.js"))],
        ),
        (
            {
                "package.json": '{"dependencies": {"hono": "^4.0.0"}}',
                "bun.lock": "",
                "index.ts": "export default {}",
            },
            [Command("bun", ".", ("bun", "run", "--watch", "index.ts"))],
        ),
        (
            {
                "go.mod": "module example.com/svc\n",
                "cmd/server/main.go": "package main\nfunc main() {}\n",
            },
            [Command("go", ".", ("go", "run", "./cmd/server"))],
        ),
        (
            {
                "Cargo.toml": '[package]\nname = "srv"\n[dependencies]\naxum = "0.8"\n',
                "src/main.rs": "fn main() {}\n",
            },
            [Command("cargo", ".", ("cargo", "run"))],
        ),
        (
            {
                "Gemfile": 'source "https://rubygems.org"\ngem "rails"\n',
                "bin/rails": "#!/usr/bin/env ruby\n",
            },
            [Command("rails", ".", ("bundle", "exec", "rails", "server"))],
        ),
        (
            {
                "composer.json": '{"require": {"laravel/framework": "^11.0"}}',
                "artisan": "#!/usr/bin/env php\n",
            },
            [Command("laravel", ".", ("php", "artisan", "serve"))],
        ),
        (
            {
                "build.gradle.kts": 'plugins { id("org.springframework.boot") }\n',
                "gradlew": "",
            },
            [Command("spring", ".", ("./gradlew", "bootRun"))],
        ),
        (
            {
                "pom.xml": "<project><artifactId>quarkus-maven-plugin</artifactId></project>\n",
            },
            [Command("quarkus", ".", ("mvn", "quarkus:dev"))],
        ),
        (
            {
                "mix.exs": 'defp deps, do: [{:phoenix, "~> 1.7"}]\n',
            },
            [Command("phoenix", ".", ("mix", "phx.server"))],
        ),
        (
            {
                "public/index.html": "<h1>Hello</h1>\n",
            },
            [Command("http", ".", ("python3", "-m", "http.server", "8000", "-d", "public"))],
        ),
    ],
)
def test_provider_corpus_detects_server_without_asking(
    tmp_path: Path, files: dict[str, str], expected: list[Command]
) -> None:
    for rel, content in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    assert dev_processes(tmp_path) == expected


@pytest.mark.parametrize(
    "files",
    [
        {"pyproject.toml": '[project]\nname = "my-cli"\n', "src/my_cli/cli.py": ""},
        {"Cargo.toml": '[package]\nname = "my-lib"\n', "src/lib.rs": ""},
        {"Cargo.toml": '[package]\nname = "my-cli"\n', "src/main.rs": "fn main() {}\n"},
        {"go.mod": "module example.com/cli\n", "main.go": "package main\nfunc main() {}\n"},
        {".devcontainer.json": '{"postStartCommand": "git config --global init.x serve"}'},
        {".devcontainer.json": '{"postStartCommand": "sudo service postgresql start"}'},
        {"package.json": '{"name": "my-lib", "main": "dist/index.js"}'},
    ],
)
def test_libraries_and_clis_without_server_are_not_started(
    tmp_path: Path, files: dict[str, str]
) -> None:
    for rel, content in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    assert dev_processes(tmp_path) == []


def test_root_script_is_trusted_to_run_the_folders_beside_it(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(
        '{"scripts": {"dev": "concurrently \\"npm:dev --prefix client\\""}}', encoding="utf-8"
    )
    (tmp_path / "client").mkdir()
    (tmp_path / "client/package.json").write_text('{"scripts": {"dev": "vite"}}', encoding="utf-8")

    assert dev_processes(tmp_path) == [Command("dev", ".", ("npm", "run", "dev"))]


def test_production_procfile_never_joins_a_dev_server(tmp_path: Path) -> None:
    (tmp_path / "Procfile").write_text("web: node dist/server.js\n", encoding="utf-8")
    (tmp_path / "package.json").write_text('{"scripts": {"dev": "vite"}}', encoding="utf-8")

    assert dev_processes(tmp_path) == [Command("dev", ".", ("npm", "run", "dev"))]


@pytest.mark.parametrize(
    ("marker", "python"),
    [("uv.lock", ("uv", "run", "python")), (".venv/bin/python", None), ("", ("python3",))],
)
def test_django_runs_with_the_python_of_its_environment(
    tmp_path: Path, marker: str, python: tuple[str, ...] | None
) -> None:
    (tmp_path / "api").mkdir()
    (tmp_path / "api/manage.py").touch()
    if marker:
        (tmp_path / "api" / marker).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "api" / marker).touch()
    expected = python or (str(tmp_path / "api/.venv/bin/python"),)

    assert dev_processes(tmp_path) == [
        Command("api-django", "api", (*expected, "manage.py", "runserver"))
    ]
