"""Tool caches kept between `ion repo ci` runs, content-keyed so they never change a verdict.

Each run checks the commit out in a fresh worktree, so mypy, ruff, ESLint and the type checker's
build info would start cold. They live instead under `<cache dir>/<repo>/`: a job works on a
copy (mypy and ruff through `MYPY_CACHE_DIR` and `RUFF_CACHE_DIR`; the front's
`node_modules/.cache`, restored after the install) and a copy goes back to the store only after
the job is green, so a red run never writes. The job's own copy is removed once it is over.
These tools compare file content (mypy and ESLint with `--cache-strategy content`, tsc build
info) or a fresh checkout's mtimes, never trust a stale entry.
"""

import shutil
import threading
from collections.abc import Iterable
from pathlib import Path

MYPY_FOLDER = "mypy"
RUFF_FOLDER = "ruff"
NODE_FOLDER = "node"
NODE_CACHE = Path("node_modules") / ".cache"
_save_lock = threading.Lock()


def python_cache_env(store: Path, scratch: Path) -> dict[str, str]:
    """Copies the stored mypy and ruff caches into `scratch`; the variables pointing at them."""
    folders = {"MYPY_CACHE_DIR": MYPY_FOLDER, "RUFF_CACHE_DIR": RUFF_FOLDER}
    for folder in folders.values():
        _copy(store / folder, scratch / folder)
        (scratch / folder).mkdir(parents=True, exist_ok=True)
    return {variable: str(scratch / folder) for variable, folder in folders.items()}


def save_python_caches(store: Path, scratch: Path) -> None:
    """Stores a green job's mypy and ruff caches."""
    for folder in (MYPY_FOLDER, RUFF_FOLDER):
        _store(scratch / folder, store / folder)


def restore_node_caches(store: Path, worktree: Path, directories: Iterable[str]) -> None:
    """Puts the stored `node_modules/.cache` of each front folder into the worktree."""
    for directory in directories:
        _copy(store / NODE_FOLDER / _slug(directory), worktree / directory / NODE_CACHE)


def save_node_caches(store: Path, worktree: Path, directories: Iterable[str]) -> None:
    """Stores the `node_modules/.cache` of each front folder of a green job."""
    for directory in directories:
        _store(worktree / directory / NODE_CACHE, store / NODE_FOLDER / _slug(directory))


def _slug(directory: str) -> str:
    return directory.strip("/").replace("/", "__") or "root"


def _copy(source: Path, destination: Path) -> None:
    if source.is_dir():
        shutil.copytree(source, destination, symlinks=True, dirs_exist_ok=True)


def _store(source: Path, destination: Path) -> None:
    """Replaces `destination` by a copy of `source`, so a reader never sees half of it."""
    if not source.is_dir():
        return
    with _save_lock:
        partial = destination.with_name(f"{destination.name}.partial")
        shutil.rmtree(partial, ignore_errors=True)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, partial, symlinks=True)
        shutil.rmtree(destination, ignore_errors=True)
        partial.rename(destination)
