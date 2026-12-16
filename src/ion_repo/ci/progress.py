"""Progress of a running `ion repo ci`, for the terminal, `ion repo ci status` and status line.

One JSON file per replayed commit, `<cache>/<repo>-<sha>.progress` (`pid`, `sha`, `done`,
`total`, plus live estimate fields), rewritten atomically after each step and every minute, and
removed at the end; the status line and `ion repo ci status` read it and ignore it once its PID
is dead. Per-job durations are kept per repo beside `logs/` (`<cache>/durations/<repo>.json`).
"""

import json
import os
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

PREPARATION_JOB = "setup"
HEARTBEAT_SECONDS = 60.0
SECONDS_PER_MINUTE = 60.0


def durations_file(cache_dir: Path, repo_name: str) -> Path:
    """Path of the per-repo job durations file, beside `logs/`."""
    return cache_dir / "durations" / f"{repo_name}.json"


def load_durations(path: Path) -> dict[str, float]:
    """Reads stored job durations in seconds; empty if absent or unreadable."""
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text())
    except OSError, ValueError:
        return {}
    if not isinstance(raw, Mapping):
        return {}
    result: dict[str, float] = {}
    for key, value in raw.items():
        if isinstance(key, str) and isinstance(value, (int, float)) and not isinstance(value, bool):
            result[key] = max(0.0, float(value))
    return result


def save_durations(path: Path, durations: Mapping[str, float]) -> None:
    """Merges `durations` into `path` atomically, keeping durations of jobs skipped this run."""
    if not durations:
        return
    merged = load_durations(path)
    merged.update({name: round(max(0.0, seconds), 2) for name, seconds in durations.items()})
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(merged, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def format_progress_line(
    done: int,
    total: int,
    estimate: tuple[int, float] | None = None,
) -> str:
    """Formats the progress line printed during `ion repo ci` and by `ion repo ci status`."""
    if estimate is not None:
        pct, remaining_seconds = estimate
        minutes = round(max(0.0, remaining_seconds) / SECONDS_PER_MINUTE)
        return f"{pct} % · ~{minutes} min left"
    pct = min(99, round(100 * done / total)) if total > 0 else 0
    return f"{pct} % · {done}/{total} steps (first run)"


def read_progress_line(data: Mapping[str, object], now: float | None = None) -> str:
    """Computes the current progress line from a `.progress` JSON payload."""
    total_expected = data.get("total_expected")
    remaining_at_update = data.get("remaining_at_update")
    updated_at = data.get("updated_at")
    if (
        isinstance(total_expected, (int, float))
        and isinstance(remaining_at_update, (int, float))
        and isinstance(updated_at, (int, float))
        and float(total_expected) > 0
    ):
        t = time.time() if now is None else now
        elapsed = max(0.0, t - float(updated_at))
        remaining = max(0.0, float(remaining_at_update) - elapsed)
        pct = min(
            99, max(0, round(100.0 * (float(total_expected) - remaining) / float(total_expected)))
        )
        return format_progress_line(_count(data, "done"), _count(data, "total"), (pct, remaining))
    if isinstance(line := data.get("line"), str) and line:
        return line
    return format_progress_line(_count(data, "done"), _count(data, "total"), None)


def _count(data: Mapping[str, object], key: str) -> int:
    value = data.get(key, 0)
    return int(value) if isinstance(value, (int, float, str)) else 0


class Estimator:
    """Estimates `ion repo ci` progress and remaining time from stored per-job durations."""

    def __init__(
        self,
        lanes: Mapping[str, Sequence[str]],
        durations: Mapping[str, float],
        *,
        has_setup: bool = False,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._lanes = {lane: tuple(jobs) for lane, jobs in lanes.items()}
        self._durations = {k: max(0.0, float(v)) for k, v in durations.items()}
        self._clock = clock
        self._setup_expected = self._durations.get(PREPARATION_JOB, 0.0) if has_setup else 0.0
        lanes_expected = max(
            (sum(self._durations.get(job, 0.0) for job in jobs) for jobs in self._lanes.values()),
            default=0.0,
        )
        self.total_expected = self._setup_expected + lanes_expected
        self.has_history = self.total_expected > 0.0 and any(
            job in self._durations for jobs in self._lanes.values() for job in jobs
        )
        self._setup_started: float | None = None
        self._setup_finished = not has_setup
        self._started: dict[str, float] = {}
        self._finished: set[str] = set()
        self.recorded_durations: dict[str, float] = {}

    def start_job(self, name: str) -> None:
        now = self._clock()
        if name == PREPARATION_JOB:
            self._setup_started = now
        else:
            self._started[name] = now

    def finish_job(self, name: str, *, is_success: bool) -> None:
        now = self._clock()
        if name == PREPARATION_JOB:
            self._setup_finished = True
            if is_success and self._setup_started is not None:
                self.recorded_durations[PREPARATION_JOB] = max(0.0, now - self._setup_started)
            return
        self._finished.add(name)
        if is_success and name in self._started:
            self.recorded_durations[name] = max(0.0, now - self._started[name])

    def estimate(self, now: float | None = None) -> tuple[int, float] | None:
        if not self.has_history:
            return None
        t = self._clock() if now is None else now
        if self._setup_finished:
            setup_rem = 0.0
        elif self._setup_started is not None:
            setup_rem = max(0.0, self._setup_expected - (t - self._setup_started))
        else:
            setup_rem = self._setup_expected
        lane_rems: list[float] = []
        for jobs in self._lanes.values():
            rem = 0.0
            for job in jobs:
                if job in self._finished:
                    continue
                expected = self._durations.get(job, 0.0)
                if job in self._started:
                    rem += max(0.0, expected - (t - self._started[job]))
                else:
                    rem += expected
            lane_rems.append(rem)
        remaining = setup_rem + max(lane_rems, default=0.0)
        raw_pct = 100.0 * (self.total_expected - remaining) / self.total_expected
        pct = min(99, max(0, round(raw_pct)))
        return pct, remaining


class Progress:
    def __init__(
        self,
        path: Path,
        sha: str,
        total: int,
        *,
        estimator: Estimator | None = None,
        on_report: Callable[[str], None] | None = None,
        heartbeat_seconds: float = 0.0,
    ) -> None:
        self.path, self.sha, self.total, self.done = path, sha, total, 0
        self._estimator = estimator
        self._on_report = on_report
        self._heartbeat_seconds = heartbeat_seconds
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._last_report = time.monotonic()
        with self._lock:
            self._write_unlocked(self._format_unlocked())
        self._thread: threading.Thread | None = None
        if heartbeat_seconds > 0 and on_report is not None:
            self._thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
            self._thread.start()

    def start_job(self, name: str) -> None:
        if self._estimator is None:
            return
        with self._lock:
            self._estimator.start_job(name)
            self._write_unlocked(self._format_unlocked())

    def finish_job(self, name: str, *, is_success: bool) -> None:
        if self._estimator is None:
            return
        with self._lock:
            self._estimator.finish_job(name, is_success=is_success)
            self._write_unlocked(self._format_unlocked())

    def advance(self, count: int = 1) -> None:
        if count <= 0:
            return
        with self._lock:
            self.done = min(self.total, self.done + count)
            line = self._format_unlocked()
            self._write_unlocked(line)
            if self._on_report is not None:
                self._last_report = time.monotonic()
        if self._on_report is not None:
            self._on_report(line)

    def format_line(self) -> str:
        with self._lock:
            return self._format_unlocked()

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self.path.unlink(missing_ok=True)

    def _heartbeat_loop(self) -> None:
        while not self._stop.is_set():
            with self._lock:
                wait = max(0.1, self._heartbeat_seconds - (time.monotonic() - self._last_report))
            if self._stop.wait(timeout=wait):
                break
            line: str | None = None
            with self._lock:
                if time.monotonic() - self._last_report >= self._heartbeat_seconds:
                    line = self._format_unlocked()
                    self._write_unlocked(line)
                    self._last_report = time.monotonic()
            if line is not None and self._on_report is not None:
                self._on_report(line)

    def _format_unlocked(self) -> str:
        estimate = self._estimator.estimate() if self._estimator is not None else None
        return format_progress_line(self.done, self.total, estimate)

    def _write_unlocked(self, line: str) -> None:
        data: dict[str, object] = {
            "pid": os.getpid(),
            "sha": self.sha,
            "done": self.done,
            "total": self.total,
            "line": line,
            "updated_at": time.time(),
        }
        if self._estimator is not None and (est := self._estimator.estimate()) is not None:
            _, remaining = est
            data["total_expected"] = self._estimator.total_expected
            data["remaining_at_update"] = remaining
        temporary = self.path.with_suffix(".progress.tmp")
        temporary.write_text(json.dumps(data))
        temporary.replace(self.path)
