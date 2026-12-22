"""What `ion repo dev` runs on the machine: the stack's servers and each folder's `Procfile.dev`.

A `Procfile.dev` (the format of foreman and of Rails' `bin/dev`) lists one process per line,
`name: command`, run in its folder (`backend/`, `frontend/` or the root) through `sh -c`: a Celery
worker, a scheduler, a CSS watcher. A name taken by the stack (`django`) replaces its server.

A folder the stack does not serve (an adopted repo: Vite and Express at the root) runs the
scripts of its `package.json` that keep running while one edits: `dev`, `dev:*`, `server`,
`serve`, `watch`, `watch:*`, else `start`; through the package manager its lock names (npm
without one). A `Procfile.dev` line of the same name replaces such a script. Its dependencies are
installed first when `node_modules/` is missing or older than the lock (a fresh clone): the
script would otherwise stop on `vite: not found`. The stack's front (`pnpm dev`) also goes
through the manager of its lock: an adopted Nuxt app kept on npm runs `npm run dev`.

Each process gets the `.env` of its folder, then, when a process outside the front runs too, its
`.env.dev` (what the full local stack changes, such as the API's address or a production key to
blank out: an empty value is kept), the shell's environment winning over both. A front run alone
thus keeps its `.env`, which may name a remote API. Each process leads its own process group:
stopping it stops the children a `sh -c` or `uv run` started.
"""

import contextlib
import json
import os
import re
import signal
import subprocess
from pathlib import Path
from typing import IO

import yaml

from ion_repo.dev.ports import Ports
from ion_repo.dev.providers import (
    APP_SERVER,
    devcontainer_commands,
    dir_prefix,
    laravel_server,
    poe_task,
    provider_commands,
    task_runner_commands,
)
from ion_repo.dev.scripts import delegates_to, run_by_lines, without_variants
from ion_repo.stack import (
    BACKEND_DIR,
    FRONTEND_DIR,
    PNPM_LENIENT_BUILDS,
    ROOT_DIR,
    Command,
    Stack,
    load_stack,
)

ENV_FILE = ".env"
DEV_ENV_FILE = ".env.dev"
# Run by a coding agent, `astro dev` detaches itself and exits, which reads as a server that
# stopped at start; this variable, Astro's mark of its own background child, keeps it attached.
STAY_ATTACHED_ENV = {"ASTRO_DEV_BACKGROUND": "1"}
# `runserver` spawns one thread per request; persistent connections would fill Postgres.
RUNSERVER_ENV = {"DATABASE_CONN_MAX_AGE": "0"}
_RUNSERVER = re.compile(r"\brunserver\b")
PROCFILE = "Procfile.dev"
HEROKU_PROCFILE = "Procfile"
PROCFILE_DIRS = (BACKEND_DIR, FRONTEND_DIR, ROOT_DIR)
MONOREPO_CONTAINERS = ("apps", "services", "packages")
SERVICE_DIRS = ("api", "server", "web", "client", "app", "worker")
_PROCFILE_LINE = re.compile(r"^([A-Za-z0-9_-]+):\s*(\S.*)$")
PACKAGE_FILE = "package.json"
DEV_SCRIPTS = ("dev", "server", "serve", "watch", "start:dev", "start:watch")
DEV_SCRIPT_PREFIXES = ("dev:", "watch:")
# `start` often serves the build, as in production: only when nothing else is there.
FALLBACK_SCRIPT = "start"
# Lock file, in search order, and the package manager that wrote it.
PNPM_LOCKFILE = "pnpm-lock.yaml"
LOCK_MANAGERS = (
    ("pnpm-lock.yaml", "pnpm"),
    ("yarn.lock", "yarn"),
    ("bun.lock", "bun"),
    ("bun.lockb", "bun"),
    ("package-lock.json", "npm"),
)
# Install from the lock, by package manager, and the file it writes once done.
NODE_INSTALLS = {
    "pnpm": (("pnpm", "install", "--frozen-lockfile", PNPM_LENIENT_BUILDS), ".modules.yaml"),
    "yarn": (("yarn", "install", "--frozen-lockfile"), ".yarn-integrity"),
    "bun": (("bun", "install", "--frozen-lockfile"), ""),
    "npm": (("npm", "ci"), ".package-lock.json"),
}
NPM_WITHOUT_LOCK = ("npm", "install")


def dev_processes(root: Path) -> list[Command]:
    """The stack's servers, package scripts, task runners, providers and Procfiles."""
    stack = load_stack(root)
    by_label = {command.label: _server(root, stack, command) for command in stack.dev_commands()}
    served = {command.directory for command in by_label.values()}
    workspaces = root_workspaces(root)
    monorepo = monorepo_subdirs(root) - excluded_workspaces(root)
    # The root runs its workspaces itself (`npm run dev` at the root), and as often the folders it
    # does not name (`concurrently` over `client/` and `server/`): never twice.
    if (
        ROOT_DIR in served
        or package_script_commands(root, ROOT_DIR)
        or procfile_commands(root, ROOT_DIR)
        or (not by_label and task_runner_commands(root, ROOT_DIR))
    ):
        served |= workspaces | (monorepo - {stack.backend_dir, stack.frontend_dir})
    extra_dirs = sorted(workspaces | monorepo)
    directories = list(
        dict.fromkeys((stack.backend_dir, stack.frontend_dir, *PROCFILE_DIRS, *extra_dirs))
    )
    for directory in directories:
        if directory in served:
            continue
        found = package_script_commands(root, directory)
        if directory == ROOT_DIR:
            found = _without_delegations(root, found, {c.directory for c in by_label.values()})
        # The root of a repo whose servers are already known holds tools (`make run`, a `ruff`
        # project), and a Procfile says how its folder runs: no guess in either.
        is_known = (directory == ROOT_DIR and by_label) or procfile_commands(
            root, directory, with_production=False
        )
        if not found and not is_known:
            # A dev task the repo declares wins over its `Procfile`, which is production's; a
            # guess from the framework does not.
            found = task_runner_commands(root, directory) or devcontainer_commands(root, directory)
            if not found and not procfile_commands(root, directory):
                found = provider_commands(root, directory, allow_static=not by_label)
        for command in found:
            by_label.setdefault(command.label, command)
    by_label = _with_laravel(root, directories, by_label)
    for directory in directories:
        # A `Procfile` is production's (`gunicorn`): only where nothing else runs the folder,
        # its `Procfile.dev` included.
        runs = any(command.directory == directory for command in by_label.values())
        runs = runs or (root / directory / PROCFILE).is_file()
        for command in procfile_commands(root, directory, with_production=not runs):
            by_label[command.label] = command
    return list(by_label.values())


def _server(root: Path, stack: Stack, command: Command) -> Command:
    """A stack's server as this repo runs it: a Python backend through the poe task that serves it
    (`uvicorn` where `manage.py` suggests `runserver`; a watcher or a worker replaces nothing), a
    front through the manager of its lock."""
    python_server = command.label == stack.backend and command.label in ("django", "fastapi")
    if python_server and (task := poe_task(root / command.directory, APP_SERVER)):
        return Command(command.label, command.directory, task[1])
    return through_lock_manager(root, command)


def _without_delegations(root: Path, commands: list[Command], served: set[str]) -> list[Command]:
    """The root's scripts but those that only run a folder with its own server (`--filter web`)."""
    folders = {directory: _package_name(root / directory) for directory in served - {ROOT_DIR}}
    scripts = package_scripts(root)
    return [
        command
        for command in commands
        if not delegates_to(str(scripts.get(command.argv[-1])), folders)
    ]


def _package_name(folder: Path) -> str:
    try:
        return str(json.loads((folder / PACKAGE_FILE).read_text(encoding="utf-8")).get("name"))
    except OSError, json.JSONDecodeError, AttributeError:
        return ""


def _with_laravel(
    root: Path, directories: list[str], by_label: dict[str, Command]
) -> dict[str, Command]:
    """A Laravel app's asset scripts alone serve no page: its PHP server runs too. Composer's
    `dev` script, when there is one, runs the server and those scripts itself."""
    for directory in directories:
        server = laravel_server(root / directory, directory)
        if server is None or procfile_commands(root, directory, with_production=False):
            continue
        if server.argv[0] == "composer":
            by_label = {
                label: command
                for label, command in by_label.items()
                if command.directory != directory or command.argv[1:2] != ("run",)
            }
        others = {label: command for label, command in by_label.items() if label != server.label}
        by_label = {server.label: server, **others}
    return by_label


def through_lock_manager(root: Path, command: Command) -> Command:
    """A stack server run by pnpm, in a folder whose lock another package manager wrote (an
    adopted npm repo), runs through that one: pnpm 11+ would first install over that lock, and
    stop on a dependency's build script (ERR_PNPM_IGNORED_BUILDS)."""
    folder = root / lock_directory(root, command.directory)
    if command.argv[0] != "pnpm" or not _has_lock(folder):
        return command
    manager = package_manager(folder)
    if manager == "pnpm":
        return command
    return Command(command.label, command.directory, (manager, "run", *command.argv[1:]))


def runs_beyond_front(commands: list[Command], front_dir: str = FRONTEND_DIR) -> bool:
    """Whether a process outside the front runs: the local stack, databases and `.env.dev`."""
    return any(command.directory != front_dir for command in commands)


def procfile_commands(root: Path, directory: str, *, with_production: bool = True) -> list[Command]:
    """The processes of a folder's `Procfile.dev`, after those of its `Procfile` (Heroku's,
    `release:` aside) when asked for, a same name replaced."""
    by_label: dict[str, Command] = {}
    files = ((HEROKU_PROCFILE, True), (PROCFILE, False))
    for filename, skip_release in files if with_production else files[1:]:
        path = root / directory / filename
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if line_match := _PROCFILE_LINE.match(line.strip()):
                label, shell_command = line_match.groups()
                if skip_release and label == "release":
                    continue
                by_label[label] = Command(label, directory, ("sh", "-c", shell_command))
    return list(by_label.values())


def package_script_commands(root: Path, directory: str) -> list[Command]:
    """The scripts of a folder's `package.json` that keep running, run by its package manager."""
    scripts = package_scripts(root / directory)
    names = [
        name for name in scripts if name in DEV_SCRIPTS or name.startswith(DEV_SCRIPT_PREFIXES)
    ] or [name for name in scripts if name == FALLBACK_SCRIPT]
    lines = [
        command.argv[-1] for command in procfile_commands(root, directory, with_production=False)
    ]
    names = [name for name in without_variants(names, scripts) if not run_by_lines(name, lines)]
    manager = package_manager(root / lock_directory(root, directory))
    prefix = dir_prefix(directory)
    return [
        Command(prefix + name.replace(":", "-"), directory, (manager, "run", name))
        for name in names
    ]


def root_workspaces(root: Path) -> set[str]:
    """The folders the root `package.json` or `pnpm-workspace.yaml` names as its workspaces."""
    matched, ignored = _workspace_sets(root)
    return matched - ignored


def excluded_workspaces(root: Path) -> set[str]:
    """Workspace folders explicitly excluded (`!apps/docs`) in `pnpm-workspace.yaml`."""
    _, ignored = _workspace_sets(root)
    return ignored


def _workspace_sets(root: Path) -> tuple[set[str], set[str]]:
    patterns: list[str] = []
    try:
        package = json.loads((root / PACKAGE_FILE).read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        package = None
    if isinstance(package, dict):
        workspaces = package.get("workspaces")
        if isinstance(workspaces, dict):
            workspaces = workspaces.get("packages")
        if isinstance(workspaces, list):
            patterns.extend(item for item in workspaces if isinstance(item, str))
    excluded: list[str] = []
    pnpm_ws = root / "pnpm-workspace.yaml"
    if pnpm_ws.is_file():
        with contextlib.suppress(OSError, yaml.YAMLError):
            loaded = yaml.safe_load(pnpm_ws.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("packages"), list):
                for item in loaded["packages"]:
                    if not isinstance(item, str):
                        continue
                    if item.startswith("!"):
                        excluded.append(item[1:])
                    else:
                        patterns.append(item)
    return _folders(root, patterns), _folders(root, excluded)


def _folders(root: Path, patterns: list[str]) -> set[str]:
    """The folders under the root the patterns match. `.`, which names the root itself
    (Mastodon), and paths leading outside are not globbed: `glob` raises on them."""
    cleaned = (pattern.removeprefix("./").rstrip("/") for pattern in patterns)
    return {
        str(folder.relative_to(root))
        for pattern in cleaned
        if pattern not in ("", ".") and not pattern.startswith(("/", ".."))
        for folder in root.glob(pattern)
        if folder.is_dir() and folder != root
    }


def monorepo_subdirs(root: Path) -> set[str]:
    """Conventional monorepo and service folders (`apps/*`, `services/*`, `api/`, `web/`, ...)."""
    found: set[str] = set()
    for container in MONOREPO_CONTAINERS:
        parent = root / container
        if not parent.is_dir():
            continue
        for child in parent.iterdir():
            if child.is_dir() and not child.name.startswith(".") and child.name != "node_modules":
                found.add(f"{container}/{child.name}")
    for name in SERVICE_DIRS:
        if (root / name).is_dir():
            found.add(name)
    return found


def package_scripts(folder: Path) -> dict[str, object]:
    """The `scripts` of a folder's `package.json`; none when it is missing or unreadable."""
    try:
        scripts = json.loads((folder / PACKAGE_FILE).read_text(encoding="utf-8")).get("scripts")
    except OSError, json.JSONDecodeError, AttributeError:
        return {}
    return scripts if isinstance(scripts, dict) else {}


def node_installs(root: Path, commands: list[Command]) -> list[Command]:
    """The installs the commands' folders need: a `package.json` whose `node_modules/` is
    missing or older than its lock."""
    installs = []
    folders = (lock_directory(root, command.directory) for command in commands)
    for directory in dict.fromkeys(folders):
        folder = root / directory
        if not (folder / PACKAGE_FILE).is_file():
            continue
        lock = next((folder / name for name, _ in LOCK_MANAGERS if (folder / name).is_file()), None)
        argv, marker = NODE_INSTALLS[package_manager(folder)]
        installed = folder / "node_modules" / marker
        if installed.exists() and (
            lock is None or lock.stat().st_mtime <= installed.stat().st_mtime
        ):
            continue
        installs.append(Command("dependencies", directory, argv if lock else NPM_WITHOUT_LOCK))
    return installs


def lock_directory(root: Path, directory: str) -> str:
    """Where the folder's lock is: its own, else the root's when it is one of its workspaces."""
    if directory == ROOT_DIR or _has_lock(root / directory) or not _has_lock(root):
        return directory
    return ROOT_DIR if directory in root_workspaces(root) else directory


def _has_lock(folder: Path) -> bool:
    return any((folder / lock).is_file() for lock, _ in LOCK_MANAGERS)


def package_manager(directory: Path) -> str:
    return next((manager for lock, manager in LOCK_MANAGERS if (directory / lock).is_file()), "npm")


def node_manager(directory: Path) -> str:
    """The manager of the folder's lock; pnpm, ion-repo's own, when there is none yet."""
    return package_manager(directory) if _has_lock(directory) else "pnpm"


def pnpm_install_command(directory: Path) -> list[str]:
    """Frozen to the lockfile when there is one, by the package manager that wrote it: an
    adopted npm repo keeps its package-lock.json, where pnpm would add a pnpm-lock.yaml and
    leave the tree dirty. Without any lock (a repo that never committed one), `--frozen-lockfile`
    fails with ERR_PNPM_NO_LOCKFILE: a plain pnpm install creates it."""
    if (directory / PNPM_LOCKFILE).is_file():
        return ["pnpm", "install", "--frozen-lockfile", PNPM_LENIENT_BUILDS]
    if _has_lock(directory):
        return list(NODE_INSTALLS[package_manager(directory)][0])
    return ["pnpm", "install", PNPM_LENIENT_BUILDS]


def read_env_file(path: Path) -> dict[str, str]:
    """`KEY=value` lines of a `.env`: comments, blanks and `export` ignored, quotes removed."""
    if not path.is_file():
        return {}
    variables = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip().removeprefix("export ").strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        variables[key.strip()] = value
    return variables


def _is_runserver(command: Command) -> bool:
    return bool(_RUNSERVER.search(" ".join(command.argv)))


def spawn(
    root: Path,
    command: Command,
    env: dict[str, str],
    output: IO[str] | int,
    *,
    full_stack: bool,
    ports: Ports | None = None,
) -> subprocess.Popen[str]:
    """Starts a process in its folder; on the port chosen for it, when it was moved (`ports`)."""
    ports = ports or Ports()
    directory = root / command.directory
    dev_env = read_env_file(directory / DEV_ENV_FILE) if full_stack else {}
    merged = {**read_env_file(directory / ENV_FILE), **dev_env, **env}
    extra = {**STAY_ATTACHED_ENV, **(RUNSERVER_ENV if _is_runserver(command) else {})}
    return subprocess.Popen(
        list(ports.argv(command)),
        cwd=directory,
        env={**merged, **ports.env(command, merged, directory), **extra},
        stdin=subprocess.DEVNULL,
        stdout=output,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,
    )


def signal_group(pid: int, signal_number: int = signal.SIGTERM) -> None:
    """Sends a signal to the process group a process leads; nothing if it is gone."""
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, signal_number)
