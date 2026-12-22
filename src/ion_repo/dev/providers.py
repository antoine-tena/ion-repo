"""Framework and task-runner detection for `ion repo dev`, inspired by Railpack and Nixpacks.

When a folder is not served by `ion-repo`'s own stack or a `package.json` dev script, `ion repo
dev` falls back to:
1. `Justfile` / `Makefile` dev-server targets (`dev`, `run`, `serve`, `start`, `watch`), else
   a poe task of those names in `pyproject.toml` that starts a server,
2. `.devcontainer/devcontainer.json` (`postStartCommand`, `postAttachCommand`), when the command
   starts a server: most of them prepare the container (`sudo`, `git config --global`), which must
   never run on the machine itself,
3. Language/framework providers (.NET Aspire, Python, Deno, Node/Bun, Go, Rust, Ruby, PHP,
   Java, Elixir, static HTML). A Go or Rust program counts only with a web library: a
   command-line tool is not run for being runnable.
"""

import contextlib
import json
import re
import tomllib
from pathlib import Path

from ion_repo.stack import ROOT_DIR, Command

JUSTFILE_NAMES = ("justfile", "Justfile", ".justfile")
MAKEFILE_NAMES = ("Makefile", "makefile", "GNUmakefile")
DEVCONTAINER_FILES = (".devcontainer/devcontainer.json", ".devcontainer.json")
TASK_TARGETS = ("dev", "run", "serve", "start", "watch")

# `@name:` is a recipe that does not echo its lines.
_JUST_RECIPE = re.compile(r"^@?([A-Za-z0-9_-]+)(?:\s+[^:#=]*)?:(?!=)")
_MAKE_TARGET = re.compile(r"^([A-Za-z0-9_-]+):(?!=)")
_JSONC_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)
_JSONC_STRING = re.compile(r'"(?:\\.|[^"\\])*"')

_PYTHON_ASGI_FILES = ("app/main.py", "main.py", "src/main.py", "app.py", "api/main.py", "server.py")
_PYTHON_FLASK_FILES = ("app.py", "wsgi.py", "main.py", "src/app.py")
_PYTHON_WEB_LIBS = ("aiohttp", "tornado", "sanic", "bottle", "starlette", "litestar", "falcon")
_NODE_WEB_LIBS = ("express", "fastify", "koa", "hono", "elysia", "restify", "polka", "@hapi/hapi")
_NODE_ENTRIES = ("server.ts", "server.js", "app.ts", "app.js", "index.ts", "index.js")
_GO_WEB_LIBS = (
    "net/http",
    "gin-gonic/gin",
    "labstack/echo",
    "gofiber/fiber",
    "go-chi/chi",
    "gorilla/mux",
)
_RUST_WEB_LIBS = ("axum", "actix-web", "rocket", "warp", "poem", "salvo", "tide", "hyper", "leptos")
_STARTS_SERVER = re.compile(
    r"\b(dev|serve|server|start|watch|runserver|uvicorn|gunicorn|flask|http\.server)\b"
)
# What may stand in for a stack's own server: a program that serves the application. `runserver`
# is left out: the stack runs it already, and `--port` knows how to move that one.
APP_SERVER = re.compile(
    r"\b(uvicorn|gunicorn|hypercorn|daphne|granian|runserver_plus|fastapi (dev|run))\b"
)
_PREPARES_CONTAINER = re.compile(r"\bsudo\b|\bapt(-get)?\b|\bgit config\b|--global\b|/workspaces?/")
_GO_CMD_PRIORITY = ("server", "api", "web", "app")


def dir_prefix(directory: str) -> str:
    """Label prefix for a subdirectory (`backend/` -> `backend-`, `.` -> ``)."""
    return "" if directory == ROOT_DIR else f"{directory.replace('/', '-')}-"


def task_runner_commands(root: Path, directory: str) -> list[Command]:
    """First dev target from a folder's Justfile or Makefile, if any."""
    folder = root / directory
    prefix = dir_prefix(directory)
    for names, pattern, tool in (
        (JUSTFILE_NAMES, _JUST_RECIPE, "just"),
        (MAKEFILE_NAMES, _MAKE_TARGET, "make"),
    ):
        for name in names:
            path = folder / name
            if not path.is_file():
                continue
            target = _first_target(path, pattern)
            if target is not None:
                return [Command(f"{prefix}{target}", directory, (tool, target))]
    if task := poe_task(folder):
        return [Command(f"{prefix}{task[0]}", directory, task[1])]
    return []


def poe_task(
    folder: Path, runs: re.Pattern[str] = _STARTS_SERVER
) -> tuple[str, tuple[str, ...]] | None:
    """The first dev task of `[tool.poe.tasks]` whose line matches `runs`, with its command."""
    try:
        project = tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8"))
    except OSError, UnicodeDecodeError, tomllib.TOMLDecodeError:
        return None
    tool = project.get("tool", {})
    poe = tool.get("poe", {}) if isinstance(tool, dict) else {}
    tasks = poe.get("tasks", {}) if isinstance(poe, dict) else {}
    for name in TASK_TARGETS:
        task = tasks.get(name) if isinstance(tasks, dict) else None
        line = (task.get("cmd") or task.get("shell")) if isinstance(task, dict) else task
        if isinstance(line, str) and runs.search(line):
            _, module_prefix = _python_runner(folder)
            module = "poethepoet" if module_prefix[-1] == "-m" else "poe"
            return name, (*module_prefix, module, name)
    return None


def laravel_server(folder: Path, directory: str) -> Command | None:
    """A Laravel app's server: Composer's `dev` script when it has one, else `artisan serve`."""
    if not (folder / "artisan").is_file():
        return None
    composer = _read_jsonc(folder / "composer.json")
    scripts = composer.get("scripts") if isinstance(composer, dict) else None
    dev = scripts.get("dev") if isinstance(scripts, dict) else None
    has_dev = dev is not None and _starts_server(" ".join(dev if isinstance(dev, list) else [dev]))
    argv = ("composer", "run", "dev") if has_dev else ("php", "artisan", "serve")
    return Command(f"{dir_prefix(directory)}laravel", directory, argv)


def _first_target(path: Path, pattern: re.Pattern[str]) -> str | None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    found = {match.group(1) for line in lines if (match := pattern.match(line))}
    return next((target for target in TASK_TARGETS if target in found), None)


def devcontainer_commands(root: Path, directory: str) -> list[Command]:
    """Start commands declared in `.devcontainer/devcontainer.json` or `.devcontainer.json`."""
    if directory != ROOT_DIR:
        return []
    for rel in DEVCONTAINER_FILES:
        data = _read_jsonc(root / rel)
        if not isinstance(data, dict):
            continue
        for key in ("postStartCommand", "postAttachCommand"):
            value = data.get(key)
            commands = [
                command
                for command in _parse_devcontainer_command(value, directory)
                if _starts_server(" ".join(command.argv))
            ]
            if commands:
                return commands
    return []


def _starts_server(line: str) -> bool:
    return bool(_STARTS_SERVER.search(line)) and not _PREPARES_CONTAINER.search(line)


def _parse_devcontainer_command(value: object, directory: str) -> list[Command]:
    if isinstance(value, str) and value.strip():
        return [Command("devcontainer", directory, ("sh", "-c", value.strip()))]
    if isinstance(value, list) and value and all(isinstance(item, str) for item in value):
        return [Command("devcontainer", directory, tuple(value))]
    if isinstance(value, dict):
        commands: list[Command] = []
        for name, cmd in value.items():
            if isinstance(cmd, str) and cmd.strip():
                commands.append(Command(str(name), directory, ("sh", "-c", cmd.strip())))
            elif isinstance(cmd, list) and cmd and all(isinstance(item, str) for item in cmd):
                commands.append(Command(str(name), directory, tuple(cmd)))
        return commands
    return []


def provider_commands(root: Path, directory: str, *, allow_static: bool = True) -> list[Command]:
    """Language/framework server command for `directory`, if any provider matches."""
    folder = root / directory
    prefix = dir_prefix(directory)
    detectors = [
        _detect_aspire,
        _detect_python,
        _detect_deno,
        _detect_node_entry,
        _detect_go,
        _detect_rust,
        _detect_ruby,
        _detect_php,
        _detect_java,
        _detect_elixir,
    ]
    if allow_static:
        detectors.append(_detect_static_html)
    for detector in detectors:
        detected = detector(folder, directory, prefix)
        if detected:
            return detected
    return []


def _detect_aspire(folder: Path, directory: str, prefix: str) -> list[Command]:
    if (folder / "aspire.config.json").is_file():
        return [Command(f"{prefix}aspire", directory, ("aspire", "run"))]
    return []


def _detect_python(folder: Path, directory: str, prefix: str) -> list[Command]:
    deps_text = _python_deps_text(folder)
    if deps_text is None and not (folder / "manage.py").is_file():
        return []
    python, module_prefix = _python_runner(folder)
    if (folder / "manage.py").is_file():
        return [Command(f"{prefix}django", directory, (*python, "manage.py", "runserver"))]
    deps = (deps_text or "").lower()
    if "fastapi" in deps or "uvicorn" in deps:
        for rel in _PYTHON_ASGI_FILES:
            if (folder / rel).is_file():
                module = rel.removesuffix(".py").replace("/", ".")
                return [
                    Command(
                        f"{prefix}fastapi",
                        directory,
                        (*module_prefix, "uvicorn", f"{module}:app", "--reload"),
                    )
                ]
    if "flask" in deps:
        for rel in _PYTHON_FLASK_FILES:
            if (folder / rel).is_file():
                args: tuple[str, ...] = ("flask", "run", "--debug")
                if rel != "app.py":
                    args = ("flask", "--app", rel, "run", "--debug")
                return [Command(f"{prefix}flask", directory, (*module_prefix, *args))]
    if "streamlit" in deps:
        for rel in ("streamlit_app.py", "app.py"):
            if (folder / rel).is_file():
                argv = (*module_prefix, "streamlit", "run", rel)
                return [Command(f"{prefix}streamlit", directory, argv)]
    if any(lib in deps for lib in _PYTHON_WEB_LIBS):
        for rel in ("app.py", "main.py", "server.py"):
            if (folder / rel).is_file():
                return [Command(f"{prefix}python", directory, (*python, rel))]
    return []


def _python_deps_text(folder: Path) -> str | None:
    chunks: list[str] = []
    for name in ("pyproject.toml", "requirements.txt", "Pipfile", "setup.py"):
        path = folder / name
        if path.is_file():
            with contextlib.suppress(OSError):
                chunks.append(path.read_text(encoding="utf-8"))
    return "\n".join(chunks) if chunks else None


def _python_runner(folder: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The start of a script's command (`uv run python`) and of a module's (`uv run`), in the
    folder's Python environment."""
    if (folder / "uv.lock").is_file() or _has_text(folder / "pyproject.toml", "[tool.uv]"):
        return ("uv", "run", "python"), ("uv", "run")
    if (folder / "poetry.lock").is_file():
        return ("poetry", "run", "python"), ("poetry", "run")
    if (folder / "Pipfile.lock").is_file():
        return ("pipenv", "run", "python"), ("pipenv", "run")
    venv_python = folder / ".venv" / "bin" / "python"
    if venv_python.is_file():
        py = str(venv_python)
        return (py,), (py, "-m")
    return ("python3",), ("python3", "-m")


def _detect_deno(folder: Path, directory: str, prefix: str) -> list[Command]:
    for name in ("deno.json", "deno.jsonc"):
        data = _read_jsonc(folder / name)
        if not isinstance(data, dict):
            continue
        tasks = data.get("tasks")
        if isinstance(tasks, dict):
            for task in ("dev", "start"):
                if task in tasks:
                    return [Command(f"{prefix}deno", directory, ("deno", "task", task))]
        for entry in ("main.ts", "server.ts", "app.ts", "main.js"):
            if (folder / entry).is_file():
                return [
                    Command(
                        f"{prefix}deno",
                        directory,
                        ("deno", "run", "--allow-all", "--watch", entry),
                    )
                ]
    return []


def _detect_node_entry(folder: Path, directory: str, prefix: str) -> list[Command]:
    pkg = _read_jsonc(folder / "package.json")
    if not isinstance(pkg, dict):
        return []
    deps: dict[str, object] = {}
    for key in ("dependencies", "devDependencies"):
        section = pkg.get(key)
        if isinstance(section, dict):
            deps.update(section)
    if not any(lib in deps for lib in _NODE_WEB_LIBS):
        return []
    candidates = list(_NODE_ENTRIES)
    main_field = pkg.get("main")
    if isinstance(main_field, str) and main_field.strip():
        candidates.insert(0, main_field.strip())
    entry = next((item for item in candidates if (folder / item).is_file()), None)
    if entry is None:
        return []
    if (folder / "bun.lock").is_file() or (folder / "bun.lockb").is_file():
        return [Command(f"{prefix}bun", directory, ("bun", "run", "--watch", entry))]
    return [Command(f"{prefix}node", directory, ("node", "--watch", entry))]


def _detect_go(folder: Path, directory: str, prefix: str) -> list[Command]:
    if not (folder / "go.mod").is_file():
        return []
    if (folder / "main.go").is_file():
        if not _go_serves(folder, folder / "main.go"):
            return []
        return [Command(f"{prefix}go", directory, ("go", "run", "."))]
    mains = [p.parent.name for p in sorted((folder / "cmd").glob("*/main.go")) if p.is_file()]
    if not mains:
        # A program whose `main` is in another file of the folder (`hello.go`).
        if any(_is_go_program(path) and _go_serves(folder, path) for path in folder.glob("*.go")):
            return [Command(f"{prefix}go", directory, ("go", "run", "."))]
        return []
    cmd_dir = folder / "cmd"
    chosen = next((name for name in _GO_CMD_PRIORITY if name in mains), mains[0])
    if chosen not in _GO_CMD_PRIORITY and not _go_serves(folder, cmd_dir / chosen / "main.go"):
        return []
    return [Command(f"{prefix}go", directory, ("go", "run", f"./cmd/{chosen}"))]


def _is_go_program(path: Path) -> bool:
    if path.name.endswith("_test.go") or _has_text(path, "//go:build ignore"):
        return False
    return _has_text(path, "package main") and _has_text(path, "\nfunc main()")


def _go_serves(folder: Path, main: Path) -> bool:
    return any(_has_text(folder / "go.mod", lib) or _has_text(main, lib) for lib in _GO_WEB_LIBS)


def _detect_rust(folder: Path, directory: str, prefix: str) -> list[Command]:
    cargo = folder / "Cargo.toml"
    if not cargo.is_file() or (folder / "src-tauri" / "tauri.conf.json").is_file():
        return []
    if not any(_has_text(cargo, lib) for lib in _RUST_WEB_LIBS):
        return []
    if not (folder / "src" / "main.rs").is_file() and not _has_text(cargo, "[[bin]]"):
        return []
    return [Command(f"{prefix}cargo", directory, ("cargo", "run"))]


def _detect_ruby(folder: Path, directory: str, prefix: str) -> list[Command]:
    if not (folder / "Gemfile").is_file():
        return []
    if (folder / "bin" / "rails").is_file() or (folder / "config" / "application.rb").is_file():
        return [Command(f"{prefix}rails", directory, ("bundle", "exec", "rails", "server"))]
    if (folder / "config.ru").is_file():
        return [Command(f"{prefix}rack", directory, ("bundle", "exec", "rackup"))]
    return []


def _detect_php(folder: Path, directory: str, prefix: str) -> list[Command]:
    if server := laravel_server(folder, directory):
        return [server]
    if (folder / "public" / "index.php").is_file():
        return [
            Command(
                f"{prefix}php",
                directory,
                ("php", "-S", "localhost:8000", "-t", "public"),
            )
        ]
    if (folder / "index.php").is_file():
        return [Command(f"{prefix}php", directory, ("php", "-S", "localhost:8000"))]
    return []


def _detect_java(folder: Path, directory: str, prefix: str) -> list[Command]:
    for gradle_file in ("build.gradle", "build.gradle.kts"):
        path = folder / gradle_file
        if _has_text(path, "spring-boot") or _has_text(path, "springframework.boot"):
            gradle = "./gradlew" if (folder / "gradlew").is_file() else "gradle"
            return [Command(f"{prefix}spring", directory, (gradle, "bootRun"))]
    pom = folder / "pom.xml"
    if pom.is_file():
        mvn = "./mvnw" if (folder / "mvnw").is_file() else "mvn"
        if _has_text(pom, "spring-boot"):
            return [Command(f"{prefix}spring", directory, (mvn, "spring-boot:run"))]
        if _has_text(pom, "quarkus"):
            return [Command(f"{prefix}quarkus", directory, (mvn, "quarkus:dev"))]
    return []


def _detect_elixir(folder: Path, directory: str, prefix: str) -> list[Command]:
    if _has_text(folder / "mix.exs", "phoenix"):
        return [Command(f"{prefix}phoenix", directory, ("mix", "phx.server"))]
    return []


def _detect_static_html(folder: Path, directory: str, prefix: str) -> list[Command]:
    if (folder / "index.html").is_file():
        return [Command(f"{prefix}http", directory, ("python3", "-m", "http.server", "8000"))]
    if (folder / "public" / "index.html").is_file():
        return [
            Command(
                f"{prefix}http",
                directory,
                ("python3", "-m", "http.server", "8000", "-d", "public"),
            )
        ]
    return []


def _has_text(path: Path, needle: str) -> bool:
    if not path.is_file():
        return False
    try:
        return needle in path.read_text(encoding="utf-8")
    except OSError:
        return False


def _read_jsonc(path: Path) -> object:
    if not path.is_file():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None

    def _strip(match: re.Match[str]) -> str:
        text = match.group(0)
        return text if text.startswith('"') else ""

    cleaned = re.sub(rf"{_JSONC_STRING.pattern}|{_JSONC_COMMENT.pattern}", _strip, raw)
    # Remove trailing commas before } or ] (common in devcontainer.json / deno.jsonc).
    cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return None
