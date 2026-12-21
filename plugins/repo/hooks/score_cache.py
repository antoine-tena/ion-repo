"""The ion-repo score of a repo, kept in a file that the session start, the status line and the edit
hook read and refresh in the background (`ion repo score` takes seconds: nobody waits for it)."""

from __future__ import annotations

import hashlib
import os
import shlex
import shutil
import subprocess
import time

DEFAULT_TTL = 900.0  # the edit hook refreshes sooner
RETRY_SECONDS = 60.0  # at most one try a minute, a burst of edits or a failing score included
# A repo ion-repo looks after (generated, adopted, ion-repo itself): no other one is scored.
FOLLOWED_BY = (".copier-answers.yml", "charter.toml", "src/ion_repo/versions.py")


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
    """Start `ion repo score --json` detached when the cache is stale or `force` says so."""
    if not any(os.path.isfile(os.path.join(root, name)) for name in FOLLOWED_BY):
        return
    path = cache_path(root)
    if not force:
        _, age = read(root)
        if age <= ttl:
            return
    tried = path + ".tried"
    try:
        if os.path.exists(tried) and time.time() - os.path.getmtime(tried) < RETRY_SECONDS:
            return
        if not shutil.which("ion"):
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tried, "w", encoding="utf-8"):
            pass
    except OSError:
        return
    q = shlex.quote
    tmp = q(f"{path}.{os.getpid()}.tmp")
    cmd = (
        f"cd {q(root)} && "
        f"(ion repo score --json 2>/dev/null"
        f" | python3 -c 'import json,sys; print(json.load(sys.stdin)[\"score\"])') > {tmp}"
        f" && mv {tmp} {q(path)}; rm -f {tmp}"
    )
    subprocess.Popen(
        ["bash", "-c", f"set -o pipefail; {cmd}"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
