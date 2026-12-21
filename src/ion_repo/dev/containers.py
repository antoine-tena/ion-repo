"""`ion repo dev --containers`: the whole stack in podman, as in production, from its compose file.

The image of production rather than a place to code: what changes needs a new build. Podman
keeps it in the background (`--foreground`: in the terminal); a marker in the state folder
tells `status`, `logs` and `stop` to ask podman.
"""

import contextlib
from pathlib import Path

from ion_repo.dev.background import state_dir
from ion_repo.dev.backing import compose_file
from ion_repo.shell import (
    KilnError,
    compose_command,
    require_container_engine,
    require_tools,
    run,
    step,
)

DETACHED_MARKER = "containers"


def is_detached(root: Path) -> bool:
    return (state_dir(root) / DETACHED_MARKER).exists()


def up(root: Path, *, detached: bool) -> None:
    engine, compose = _compose(root)
    step(f"{engine} stack ({compose.relative_to(root)})")
    command = compose_command(engine, compose, "up", "--build")
    if detached:
        run([*command, "-d"], root, live=True)
        state_dir(root).mkdir(parents=True, exist_ok=True)
        (state_dir(root) / DETACHED_MARKER).touch()
        return
    try:
        run(command, root, live=True)
    except KeyboardInterrupt:
        run(compose_command(engine, compose, "down"), root, live=True)


def show_status(root: Path) -> None:
    engine, compose = _compose(root)
    run(compose_command(engine, compose, "ps"), root, live=True)


def show_logs(root: Path, service: str | None, *, follow: bool) -> None:
    engine, compose = _compose(root)
    options = ["--tail", "40", *(["-f"] if follow else [])]
    command = compose_command(engine, compose, "logs", *options, *([service] if service else []))
    with contextlib.suppress(KeyboardInterrupt):
        run(command, root, live=True)


def stop(root: Path) -> None:
    engine, compose = _compose(root)
    run(compose_command(engine, compose, "down"), root, live=True)
    (state_dir(root) / DETACHED_MARKER).unlink(missing_ok=True)


def _compose(root: Path) -> tuple[str, Path]:
    compose = compose_file(root)
    if compose is None:
        raise KilnError("no podman in this project: ion repo set podman=true, on a branch")
    engine = require_container_engine()
    if engine == "podman":
        require_tools("podman-compose")
    return engine, compose
