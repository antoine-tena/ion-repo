"""What `ion repo dev` missed on a corpus of public repos (`docs/dev-detection.md`): one made-up
tree per miss."""

from pathlib import Path

import pytest

from ion_repo.dev.processes import dev_processes, node_installs
from ion_repo.stack import PNPM_LENIENT_BUILDS, Command


def lay(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


@pytest.mark.parametrize("pattern", [".", "./", "/elsewhere/*", "./packages/*", ""])
def test_a_workspace_pattern_naming_the_root_does_not_crash(tmp_path: Path, pattern: str) -> None:
    lay(
        tmp_path,
        {
            "package.json": f'{{"workspaces": ["{pattern}"], "scripts": {{"dev": "vite"}}}}',
            "packages/ui/package.json": "{}",
        },
    )

    assert dev_processes(tmp_path) == [Command("dev", ".", ("npm", "run", "dev"))]


def test_go_server_whose_main_file_has_another_name(tmp_path: Path) -> None:
    lay(
        tmp_path,
        {
            "go.mod": "module example.com/api\nrequire github.com/gin-gonic/gin v1\n",
            "doc.go": "// Package api.\npackage main\n",
            "hello.go": "package main\n\nfunc main() {}\n",
        },
    )

    assert dev_processes(tmp_path) == [Command("go", ".", ("go", "run", "."))]


@pytest.mark.parametrize(
    "files",
    [
        {"tool.go": "//go:build ignore\n\npackage main\n\nfunc main() {}\n"},
        {"lib.go": "package api\n\nfunc main() {}\n"},
        {"main_test.go": "package main\n\nfunc main() {}\n"},
    ],
)
def test_go_files_that_are_not_the_program_are_not_run(
    tmp_path: Path, files: dict[str, str]
) -> None:
    lay(tmp_path, {"go.mod": "module x\nrequire github.com/gin-gonic/gin v1\n", **files})

    assert dev_processes(tmp_path) == []


def test_streamlit_app_under_its_conventional_name(tmp_path: Path) -> None:
    lay(
        tmp_path,
        {
            "Pipfile": '[packages]\nstreamlit = "*"\n',
            "Pipfile.lock": "{}",
            "streamlit_app.py": "import streamlit\n",
        },
    )

    assert dev_processes(tmp_path) == [
        Command("streamlit", ".", ("pipenv", "run", "streamlit", "run", "streamlit_app.py"))
    ]


def test_quiet_just_recipe_is_a_target(tmp_path: Path) -> None:
    lay(tmp_path, {"Justfile": "@serve *options:\n  python -m http.server {{options}}\n"})

    assert dev_processes(tmp_path) == [Command("serve", ".", ("just", "serve"))]


def test_make_target_beats_the_production_procfile(tmp_path: Path) -> None:
    lay(tmp_path, {"Procfile": "web: feeds.app\n", "Makefile": "run: feeds\n\t./feeds\n"})

    assert dev_processes(tmp_path) == [Command("run", ".", ("make", "run"))]


@pytest.mark.parametrize(
    "scripts",
    [
        '"dev": "turbo watch dev", "dev:next": "turbo watch dev -F web..."',
        '"dev": "npm run i18n && turbo run dev -F web", "dev:docs": "turbo run dev -F docs"',
        '"dev": "vite dev", "dev:local": "API_HOST=http://127.0.0.1:8888 vite dev"',
        '"dev": "vite dev", "dev:staging": "cross-env API=https://x.test vite dev"',
        '"dev": "run-p build:*:watch", "watch": "run-p build:*:watch"',
    ],
)
def test_variants_of_the_dev_script_are_not_started_beside_it(tmp_path: Path, scripts: str) -> None:
    lay(tmp_path, {"package.json": f'{{"scripts": {{{scripts}}}}}'})

    assert dev_processes(tmp_path) == [Command("dev", ".", ("npm", "run", "dev"))]


@pytest.mark.parametrize(
    "dev", ["concurrently npm:dev:*", "run-p dev:api dev:web", "npm-run-all --parallel dev:*"]
)
def test_scripts_the_dev_script_runs_itself_are_not_started_twice(tmp_path: Path, dev: str) -> None:
    scripts = f'"dev": "{dev}", "dev:api": "node api.js", "dev:web": "vite"'
    lay(tmp_path, {"package.json": f'{{"scripts": {{{scripts}}}}}'})

    assert dev_processes(tmp_path) == [Command("dev", ".", ("npm", "run", "dev"))]


def test_a_watcher_beside_the_dev_server_still_runs(tmp_path: Path) -> None:
    lay(tmp_path, {"package.json": '{"scripts": {"dev": "vite", "dev:css": "tailwindcss -w"}}'})

    assert dev_processes(tmp_path) == [
        Command("dev", ".", ("npm", "run", "dev")),
        Command("dev-css", ".", ("npm", "run", "dev:css")),
    ]


def test_workspace_member_runs_and_installs_with_the_root_lock(tmp_path: Path) -> None:
    lay(
        tmp_path,
        {
            "package.json": '{"private": true}',
            "pnpm-workspace.yaml": "packages: ['apps/*']\n",
            "pnpm-lock.yaml": "",
            "apps/web/package.json": '{"scripts": {"dev": "vite"}}',
        },
    )

    commands = dev_processes(tmp_path)

    assert commands == [Command("apps-web-dev", "apps/web", ("pnpm", "run", "dev"))]
    assert node_installs(tmp_path, commands) == [
        Command("dependencies", ".", ("pnpm", "install", "--frozen-lockfile", PNPM_LENIENT_BUILDS))
    ]


@pytest.mark.parametrize(
    "delegation",
    [
        "bun run --filter frontend dev",
        "bun run --filter=web-front dev",
        "npm run dev --workspace=frontend",
        "npm run dev --prefix ./frontend",
        "yarn workspace web-front dev",
        "cd frontend && bun run dev",
    ],
)
def test_root_script_that_only_runs_a_served_folder_is_not_a_second_server(
    tmp_path: Path, delegation: str
) -> None:
    lay(
        tmp_path,
        {
            "package.json": f'{{"workspaces": ["frontend"], "scripts": {{"dev": "{delegation}"}}}}',
            "bun.lock": "",
            "backend/manage.py": "",
            "frontend/package.json": '{"name": "web-front", "scripts": {"dev": "vite"}}',
            "frontend/vite.config.ts": "",
            "frontend/nuxt.config.ts": "",
        },
    )

    assert dev_processes(tmp_path) == [
        Command("django", "backend", ("uv", "run", "python", "manage.py", "runserver")),
        Command("nuxt", "frontend", ("bun", "run", "dev")),
    ]


def test_declared_poe_task_runs_an_adopted_python_backend(tmp_path: Path) -> None:
    lay(
        tmp_path,
        {
            "manage.py": "",
            "uv.lock": "",
            "pyproject.toml": '[tool.poe.tasks]\nstart.cmd = "uvicorn shop.asgi:app --reload"\n',
        },
    )

    assert dev_processes(tmp_path) == [Command("django", ".", ("uv", "run", "poe", "start"))]


@pytest.mark.parametrize(
    "task",
    [
        'dev = "python manage.py runserver"',
        'watch = "ptw --now"',
        'start = "celery -A config worker"',
        'dev = "docker compose up db --watch"',
    ],
)
def test_a_generated_backend_keeps_runserver_beside_other_poe_tasks(
    tmp_path: Path, task: str
) -> None:
    lay(
        tmp_path,
        {
            ".copier-answers.yml": "backend: django\nfrontend: nuxt\n",
            "backend/manage.py": "",
            "backend/uv.lock": "",
            "backend/pyproject.toml": f"[tool.poe.tasks]\n{task}\n",
            "frontend/package.json": '{"scripts": {"dev": "nuxt dev"}}',
            "frontend/pnpm-lock.yaml": "",
        },
    )

    assert dev_processes(tmp_path) == [
        Command("django", "backend", ("uv", "run", "python", "manage.py", "runserver")),
        Command("nuxt", "frontend", ("pnpm", "dev")),
    ]


def test_poe_task_of_a_folder_without_stack(tmp_path: Path) -> None:
    lay(tmp_path, {"poetry.lock": "", "pyproject.toml": '[tool.poe.tasks]\ndev = "flask run"\n'})

    assert dev_processes(tmp_path) == [Command("dev", ".", ("poetry", "run", "poe", "dev"))]


def test_poe_task_that_starts_no_server_is_left_alone(tmp_path: Path) -> None:
    lay(tmp_path, {"uv.lock": "", "pyproject.toml": '[tool.poe.tasks]\nrun = "python etl.py"\n'})

    assert dev_processes(tmp_path) == []


def test_procfile_dev_line_running_a_script_is_not_started_again(tmp_path: Path) -> None:
    lay(
        tmp_path,
        {
            "package.json": '{"scripts": {"dev": "vite"}}',
            "yarn.lock": "",
            "Procfile.dev": "web: bin/rails server\nvite: yarn dev\n",
        },
    )

    assert dev_processes(tmp_path) == [
        Command("web", ".", ("sh", "-c", "bin/rails server")),
        Command("vite", ".", ("sh", "-c", "yarn dev")),
    ]


@pytest.mark.parametrize(
    ("composer", "expected"),
    [
        (
            '{"scripts": {"dev": ["@php artisan dev"]}}',
            [Command("laravel", ".", ("composer", "run", "dev"))],
        ),
        (
            "{}",
            [
                Command("laravel", ".", ("php", "artisan", "serve")),
                Command("dev", ".", ("npm", "run", "dev")),
            ],
        ),
    ],
)
def test_laravel_runs_its_php_server_beside_its_asset_scripts(
    tmp_path: Path, composer: str, expected: list[Command]
) -> None:
    lay(
        tmp_path,
        {
            "artisan": "",
            "composer.json": composer,
            "package.json": '{"scripts": {"dev": "vite"}}',
        },
    )

    assert dev_processes(tmp_path) == expected


def test_aspire_app_host_runs_the_whole_solution(tmp_path: Path) -> None:
    lay(tmp_path, {"aspire.config.json": '{"appHost": {"path": "src/AppHost/AppHost.csproj"}}'})

    assert dev_processes(tmp_path) == [Command("aspire", ".", ("aspire", "run"))]


def test_root_script_running_a_folder_nothing_else_serves_stays(tmp_path: Path) -> None:
    lay(
        tmp_path,
        {
            "package.json": '{"scripts": {"start": "pnpm --dir the-app start"}}',
            "pnpm-workspace.yaml": "packages: ['the-app']\n",
            "the-app/package.json": '{"scripts": {"start": "vite"}}',
        },
    )

    assert dev_processes(tmp_path) == [Command("start", ".", ("npm", "run", "start"))]


def test_production_procfile_never_joins_a_procfile_dev(tmp_path: Path) -> None:
    lay(
        tmp_path,
        {
            "Procfile": "web: bin/puma\nworker: bin/sidekiq\n",
            "Procfile.dev": "web: bin/rails s\nsidekiq: bin/sidekiq\n",
        },
    )

    assert dev_processes(tmp_path) == [
        Command("web", ".", ("sh", "-c", "bin/rails s")),
        Command("sidekiq", ".", ("sh", "-c", "bin/sidekiq")),
    ]


def test_laravel_production_procfile_does_not_join_its_dev_server(tmp_path: Path) -> None:
    lay(tmp_path, {"artisan": "", "Procfile": "web: vendor/bin/heroku-php-apache2 public/\n"})

    assert dev_processes(tmp_path) == [Command("laravel", ".", ("php", "artisan", "serve"))]
