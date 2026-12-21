"""Throwaway PostgreSQL and Redis for `ion repo ci`, like ion-repo's `actions/services` action.

Free ports picked at launch and containers named after the commit: two `ion repo ci` runs (or the
machine's test database) never collide. Containers are removed on exit, failure included; those
of a killed `ion repo ci` (SIGKILL, closed window) carry its PID and the next run removes them.
"""

import os
import socket
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager

from ion_repo.ci.jobs import Services
from ion_repo.shell import KilnError, container_engine, require_container_engine

READY_ATTEMPTS = 30
READY_PAUSE_SECONDS = 2
LOOPBACK = "127.0.0.1"
OWNER_LABEL = "ion_repo.ci.pid"


@contextmanager
def running_services(services: Services | None, prefix: str) -> Iterator[dict[str, str]]:
    """Starts the job's databases and returns DATABASE_URL / REDIS_URL; removes them on exit."""
    containers: list[str] = []
    service_env: dict[str, str] = {}
    needs_engine = bool(services and (services.postgres or services.redis))
    engine = require_container_engine() if needs_engine else ""
    try:
        if services is not None and services.postgres:
            service_env["DATABASE_URL"] = _start_postgres(
                services, f"{prefix}-postgres", engine=engine
            )
            containers.append(f"{prefix}-postgres")
        if services is not None and services.redis:
            service_env["REDIS_URL"] = _start_redis(
                services.redis, f"{prefix}-redis", engine=engine
            )
            containers.append(f"{prefix}-redis")
        yield service_env
    finally:
        for container in containers:
            subprocess.run([engine, "rm", "-f", container], capture_output=True, check=False)


def remove_orphan_containers() -> int:
    """Removes the containers whose launching `ion repo ci` or `ion repo check` is dead; returns
    their number."""
    engine = container_engine()
    if engine is None:
        return 0
    # `.Labels` is a map for podman, one string for Docker, which reads a label by `.Label`.
    owner_field = (
        f'index .Labels "{OWNER_LABEL}"' if engine == "podman" else f'.Label "{OWNER_LABEL}"'
    )
    listing = subprocess.run(
        [engine, "ps", "-a", "--filter", f"label={OWNER_LABEL}",
         "--format", f"{{{{.Names}}}} {{{{{owner_field}}}}}"],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    orphans = [
        name
        for name, _, owner in (line.partition(" ") for line in listing.stdout.splitlines())
        if owner.isdigit() and not is_alive(int(owner))
    ]
    for container in orphans:
        subprocess.run([engine, "rm", "-f", container], capture_output=True, check=False)
    return len(orphans)


def is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


# A throwaway database lives in memory and never waits for the disk. The data directory is set
# explicitly because the image's own path differs by major (18 moved it under a versioned folder).
POSTGRES_DATA_DIR = "/pgdata"
# Its limits fit a parallel suite: each pytest-xdist worker creating every table in one transaction
# (`--nomigrations`) overflows the default lock table (64 x 100 slots), and an end-to-end server
# with its workers runs out of the default 100 connections.
POSTGRES_NON_DURABLE_ARGS = [
    "-c", "fsync=off", "-c", "synchronous_commit=off", "-c", "full_page_writes=off",
    "-c", "max_connections=300", "-c", "max_locks_per_transaction=512",
]  # fmt: skip


def _start_postgres(services: Services, container: str, *, engine: str | None = None) -> str:
    active = engine or require_container_engine()
    port = free_port()
    base = services.database
    _start(
        active,
        container,
        port,
        5432,
        [
            "-e",
            f"POSTGRES_USER={base}",
            "-e",
            f"POSTGRES_PASSWORD={base}_password",
            "-e",
            f"PGDATA={POSTGRES_DATA_DIR}",
            "--tmpfs",
            POSTGRES_DATA_DIR,
        ],
        ["-e", f"POSTGRES_DB={base}", services.postgres, *POSTGRES_NON_DURABLE_ARGS],
    )
    _wait_until_ready(active, container, ["pg_isready", "-U", base])
    return f"postgres://{base}:{base}_password@localhost:{port}/{base}"


def _start_redis(image: str, container: str, *, engine: str | None = None) -> str:
    active = engine or require_container_engine()
    port = free_port()
    _start(active, container, port, 6379, [], [image])
    _wait_until_ready(active, container, ["redis-cli", "ping"])
    return f"redis://localhost:{port}/1"


def _start(
    engine: str,
    container: str,
    host_port: int,
    container_port: int,
    env: list[str],
    tail: list[str],
) -> None:
    subprocess.run([engine, "rm", "-f", container], capture_output=True, check=False)
    command = [
        engine, "run", "-d", "--name", container, "--label", f"{OWNER_LABEL}={os.getpid()}",
        "-p", f"{LOOPBACK}:{host_port}:{container_port}", *env, *tail,
    ]  # fmt: skip
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise KilnError(f"{engine} did not start {container}: {completed.stderr.strip()}")


def _wait_until_ready(engine: str, container: str, probe: list[str]) -> None:
    for _ in range(READY_ATTEMPTS):
        probe_run = subprocess.run([engine, "exec", container, *probe], capture_output=True)
        if probe_run.returncode == 0:
            return
        time.sleep(READY_PAUSE_SECONDS)
    raise KilnError(f"{container} does not answer after {READY_ATTEMPTS * READY_PAUSE_SECONDS} s")


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe_socket:
        probe_socket.bind((LOOPBACK, 0))
        return int(probe_socket.getsockname()[1])
