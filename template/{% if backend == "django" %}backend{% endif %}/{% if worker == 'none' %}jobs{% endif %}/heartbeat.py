"""The scheduler's heartbeat: a file it rewrites every minute, read by the container's probe.

`restart: always` only restarts a process that died. A scheduler that is alive but frozen (a
blocked loop, a thread pool full of stuck jobs) would stop sending mails without anything seeing
it. The beat goes through the same thread pool as the jobs: when it stops, `manage.py
scheduler_health` fails, the container turns unhealthy and the server's heal timer restarts it.

A file, not a cache key: the probe runs in the scheduler's own container, and the project has no
shared cache to ask for one.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone

HEARTBEAT_INTERVAL_SECONDS = 60
# Three beats missed before the scheduler is declared frozen.
HEARTBEAT_TTL = timedelta(seconds=3 * HEARTBEAT_INTERVAL_SECONDS)


def heartbeat_path() -> Path:
    return Path(settings.SCHEDULER_HEARTBEAT_FILE)


def beat(now: datetime | None = None) -> None:
    """Write the instant, replacing the file at once so the probe never reads half of it."""
    path = heartbeat_path()
    staging = path.with_name(path.name + ".tmp")
    staging.write_text((now or timezone.now()).isoformat())
    os.replace(staging, path)


def last_beat() -> datetime | None:
    """The last beat, or None when never written or unreadable."""
    try:
        return datetime.fromisoformat(heartbeat_path().read_text().strip())
    except OSError, ValueError:
        return None


def is_alive(now: datetime | None = None) -> bool:
    beaten = last_beat()
    return beaten is not None and (now or timezone.now()) - beaten <= HEARTBEAT_TTL
