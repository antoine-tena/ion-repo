"""Shared per-repo ion-repo score cache for session_start, statusline, and check_file."""

from __future__ import annotations

import hashlib
import os
import shlex
import shutil
import subprocess
import time

DEFAULT_TTL = 300.0
LOCK_TTL = 60.0


def cache_dir() -> str:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "ion-repo", "score")


def cache_path(root: str) -> str:
    key = hashlib.sha1(os.path.realpath(root).encode()).hexdigest()[:12]
    return os.path.join(cache_dir(), key)


def read(root: str) -> tuple[int | None, float]:
    """Return `(score, age_seconds)` from cache, or `(None, inf)` if missing or invalid."""
    path = cache_path(root)
    try:
        age = time.time() - os.path.getmtime(path)
        with open(path, encoding="utf-8") as file:
            value = int(file.read().strip())
    except (OSError, ValueError):
        return None, 1e9
    return (value, age) if 0 <= value <= 100 else (None, 1e9)


def refresh_async(root: str, *, force: bool = False, ttl: float = DEFAULT_TTL) -> None:
    """Spawn a detached background refresh of `ion repo score --json` if stale or forced."""
    if not os.path.isdir(root) or not shutil.which("ion"):
        return
    path = cache_path(root)
    if not force:
        _, age = read(root)
        if age <= ttl:
            return
    lock = path + ".lock"
    try:
        if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < LOCK_TTL:
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(lock, "w", encoding="utf-8"):
            pass
    except OSError:
        return
    q = shlex.quote
    tmp = q(path + ".tmp")
    cmd = (
        f"cd {q(root)} && "
        f"(ion repo score --json 2>/dev/null"
        f" | python3 -c 'import json,sys; print(json.load(sys.stdin)[\"score\"])') > {tmp}"
        f" && mv {tmp} {q(path)}; rm -f {tmp} {q(lock)}"
    )
    subprocess.Popen(
        ["bash", "-c", cmd],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
