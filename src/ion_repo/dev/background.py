"""`ion repo dev`: the processes left in the background, then `status`, `logs` and `stop`.

Each process writes its output to `<label>.log` and its record (pid, port) to `<label>.json`, in
`ion-repo-dev/` of the git folder of the worktree: never committed, one set per worktree. `ion repo
dev` returns once each server answers on its port (a process without a known port: once it has
lasted a moment), and stops everything if one of them dies on the way, showing the end of its
log. A server whose port is taken runs on the next free one (`ports`), kept in its record.
"""

import contextlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ion_score import ui

from ion_repo.dev.foreground import PREFIX_COLORS, service_prefix, stop_all
from ion_repo.dev.ports import (
    DEV_PORTS,
    PORT_TRIES,
    PROC,
    Ports,
    declared_port,
    group_and_session,
    listener,
    listens,
    serves,
    with_port,
    worktree_port_offset,
)
from ion_repo.dev.processes import runs_beyond_front, signal_group, spawn
from ion_repo.shell import KilnError, capture, spinner_line
from ion_repo.stack import Command, load_stack

STATE_DIR = "ion-repo-dev"
READY_SECONDS = 120
# A process without a known port is taken as started once it has lasted this long.
SETTLE_SECONDS = 3
POLL_SECONDS = 0.25
STOP_SECONDS = 10
TAIL_LINES = 40


def state_dir(root: Path) -> Path:
    return Path(capture(["git", "rev-parse", "--absolute-git-dir"], root)) / STATE_DIR


def records(root: Path) -> dict[str, dict[str, Any]]:
    return _records_in(state_dir(root))


def others_running(root: Path) -> bool:
    """Whether another worktree of the repo still runs processes, on the same databases."""
    return any(is_alive(record["pid"]) for _, record in _others_records(root))


def _worktree_folders(root: Path) -> list[Path]:
    common = Path(capture(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], root))
    return [common / STATE_DIR, *(common / "worktrees").glob(f"*/{STATE_DIR}")]


def _all_records(root: Path) -> list[tuple[Path, str, dict[str, Any]]]:
    """Every record of the repo's worktrees, with the git folder and label of each."""
    return [
        (folder.parent, label, record)
        for folder in _worktree_folders(root)
        for label, record in _records_in(folder).items()
    ]


def _others_records(root: Path) -> list[tuple[Path, dict[str, Any]]]:
    """The records of the repo's other worktrees, with the git folder each one lives in."""
    own = state_dir(root).parent.resolve()
    return [
        (git_dir, record) for git_dir, _, record in _all_records(root) if git_dir.resolve() != own
    ]


def choose_ports(
    root: Path, commands: list[Command], requested: Mapping[str, int] | None = None
) -> Ports:
    """The port of each server: its `--port`, else its stack's own, else the next free one. A
    server that cannot be told another port is refused while its own is taken: its readiness would
    be answered by the process holding it, and the URL shown would serve someone else's code
    (#60)."""
    reserved = {
        record["port"]
        for _, record in _others_records(root)
        if record.get("port") and is_alive(record["pid"])
    }
    offset = worktree_port_offset(root)
    chosen: dict[str, int] = {}
    refused = []
    for command in commands:
        own = declared_port(command) or DEV_PORTS.get(command.label)
        req = (requested or {}).get(command.label)
        if req is not None:
            if own is None or (req != own and with_port(command, req) is None):
                refused.append(f"{command.label} cannot be told port {req}")
                continue
            if _is_taken(req, reserved | set(chosen.values())):
                holder = _holder(root, req)
                refused.append(f"port {req} ({command.label}) is taken by {holder}{_hint(holder)}")
                continue
            chosen[command.label] = req
            continue
        if own is None:
            continue
        if with_port(command, own) is not None:
            own += offset
        if not _is_taken(own, reserved | set(chosen.values())):
            chosen[command.label] = own
            continue
        holder = _holder(root, own)
        if with_port(command, own) is None:
            refused.append(f"port {own} ({command.label}) is taken by {holder}{_hint(holder)}")
            continue
        port = next(
            (
                port
                for port in range(own + 1, own + 1 + PORT_TRIES)
                if not _is_taken(port, reserved | set(chosen.values()))
            ),
            None,
        )
        if port is None:
            raise KilnError(f"no free port from {own} to {own + PORT_TRIES} for {command.label}")
        chosen[command.label] = port
        ui.note(f"port {own} is taken by {holder}: {command.label} on http://localhost:{port}")
    if refused:
        raise KilnError("\n".join(refused))
    return Ports(chosen)


def _is_taken(port: int, reserved: set[int]) -> bool:
    return port in reserved or listens(port)


def _holder(root: Path, port: int) -> str:
    for git_dir, record in _others_records(root):
        if record.get("port") == port and is_alive(record["pid"]):
            return f"ion repo dev of {_worktree_of(git_dir)}"
    return listener(port) or "another process"


def _hint(holder: str) -> str:
    if holder.startswith("ion repo dev of "):
        return ": `ion repo dev stop` there"
    return ": stop it, then ion repo dev" if holder != "another process" else ""


def _worktree_of(git_dir: Path) -> str:
    gitdir_file = git_dir / "gitdir"  # a linked worktree points to its `.git` file
    if gitdir_file.is_file():
        return str(Path(gitdir_file.read_text(encoding="utf-8").strip()).parent)
    return str(git_dir.parent)


def _records_in(folder: Path) -> dict[str, dict[str, Any]]:
    found = {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
        with contextlib.suppress(ValueError, OSError):
            found[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return found


def is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return not _is_zombie(pid)


def _is_zombie(pid: int) -> bool:
    """Exited but not yet reaped by its parent (a process started by this very ion-repo)."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    except OSError:
        return False
    return stat.rsplit(")", 1)[-1].split()[:1] == ["Z"]


def running(root: Path) -> list[str]:
    return [label for label, record in records(root).items() if is_alive(record["pid"])]


def start(root: Path, commands: list[Command], ports: Ports | None = None) -> None:
    ports = ports or Ports()
    folder = state_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.json"):
        stale.unlink()
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    full_stack = runs_beyond_front(commands, load_stack(root).frontend_dir)
    processes = []
    for command in commands:
        with (folder / f"{command.label}.log").open("w", encoding="utf-8") as output:
            process = spawn(root, command, env, output, full_stack=full_stack, ports=ports)
        processes.append(process)
        record = {
            "pid": process.pid,
            "port": ports.of(command.label),
            "started_at": time.time(),
        }
        (folder / f"{command.label}.json").write_text(json.dumps(record), encoding="utf-8")
    try:
        _wait_ready(root, commands, processes, ports)
    except KilnError, KeyboardInterrupt:
        stop_all(processes)
        raise


def _wait_ready(
    root: Path, commands: list[Command], processes: list[subprocess.Popen[str]], ports: Ports
) -> None:
    started = time.monotonic()
    waiting = dict(zip([command.label for command in commands], processes, strict=True))
    with spinner_line(f"waiting for {', '.join(waiting)}"):
        while waiting:
            for label, process in list(waiting.items()):
                if process.poll() is not None:
                    raise KilnError(f"{label} stopped at start:\n{_tail(root, label, 15)}")
                if _is_ready(ports.of(label), process.pid, time.monotonic() - started):
                    del waiting[label]
            if time.monotonic() - started > READY_SECONDS:
                raise KilnError(f"{', '.join(waiting)} not ready after {READY_SECONDS} s")
            time.sleep(POLL_SECONDS)


def _is_ready(port: int | None, pid: int, elapsed: float) -> bool:
    """Its own process listens on its port: not another one answering there (#60)."""
    if port is None:
        return elapsed >= SETTLE_SECONDS
    return serves(port, pid)


def _status_badge(alive: bool, port: int | None, pid: int) -> tuple[str, str]:
    if not alive:
        return "stopped", ui.paint("stopped", ui.EMBER, bold=True)
    if port and not serves(port, pid):
        return "starting", ui.paint("starting", ui.GLOW, bold=True)
    return "running", ui.paint("running", ui.MOSS, bold=True)


def _process_rss_kb(pid: int) -> int | None:
    """Total resident memory (kB) of the process group led by `pid`."""
    if not PROC.is_dir():
        return None
    total = 0
    found = False
    for process in PROC.iterdir():
        if not process.name.isdigit():
            continue
        if int(process.name) != pid and pid not in group_and_session(process):
            continue
        with contextlib.suppress(OSError):
            status = (process / "status").read_text(encoding="utf-8")
            if match := re.search(r"^VmRSS:\s*(\d+)\s*kB", status, re.MULTILINE):
                total += int(match[1])
                found = True
    return total if found else None


def _format_ram(rss_kb: int | None) -> str:
    if rss_kb is None:
        return "—"
    if rss_kb < 1024:
        return f"{rss_kb} KB"
    mb = rss_kb / 1024
    return f"{round(mb)} MB" if mb < 1024 else f"{mb / 1024:.1f} GB"


def _format_age(started_at: float | None) -> str:
    if started_at is None:
        return "—"
    seconds = max(0, int(time.time() - started_at))
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h"
    return f"{seconds // 86400}d"


def show_status(root: Path, *, all_worktrees: bool = False) -> None:
    if all_worktrees:
        _show_all_status(root)
        return
    found = records(root)
    if not found:
        ui.note("nothing runs in the background: ion repo dev")
        return
    width = max(len(label) for label in found)
    for label, record in found.items():
        port = record.get("port")
        alive = is_alive(record["pid"])
        plain, painted = _status_badge(alive, port, record["pid"])
        if plain == "stopped":
            state = painted + f"  ion repo dev logs {label}"
        elif plain == "starting":
            state = painted
        else:
            url = f"  http://localhost:{port}" if port else ""
            state = painted + url
        print(f"{label:<{width}}  {state}")


def _show_all_status(root: Path) -> None:
    entries = _all_records(root)
    if not entries:
        ui.note("nothing runs in the background: ion repo dev")
        return
    own_git_dir = state_dir(root).parent.resolve()
    rows = []
    for git_dir, label, record in entries:
        alive = is_alive(record["pid"])
        port = record.get("port")
        plain_state, painted_state = _status_badge(alive, port, record["pid"])
        port_text = f"http://localhost:{port}" if port else "—"
        wt_name = Path(_worktree_of(git_dir)).name
        wt_text = f"{wt_name} (current)" if git_dir.resolve() == own_git_dir else wt_name
        ram_text = _format_ram(_process_rss_kb(record["pid"])) if alive else "—"
        started_at = record.get("started_at")
        if started_at is None:
            with contextlib.suppress(OSError):
                started_at = (git_dir / STATE_DIR / f"{label}.json").stat().st_mtime
        age_text = _format_age(started_at) if alive else "—"
        rows.append((label, plain_state, painted_state, port_text, wt_text, ram_text, age_text))
    w_label = max(len(row[0]) for row in rows)
    w_state = max(len(row[1]) for row in rows)
    w_port = max(len(row[3]) for row in rows)
    w_wt = max(len(row[4]) for row in rows)
    w_ram = max(len(row[5]) for row in rows)
    for label, plain_state, painted_state, port_text, wt_text, ram_text, age_text in rows:
        pad = " " * (w_state - len(plain_state))
        print(
            f"{label:<{w_label}}  {painted_state}{pad}  {port_text:<{w_port}}"
            f"  {wt_text:<{w_wt}}  {ram_text:>{w_ram}}  {age_text}"
        )


def show_logs(root: Path, service: str | None, *, follow: bool) -> None:
    labels = list(records(root))
    if service is not None and service not in labels:
        raise KilnError(f"no {service} in the background (known: {', '.join(labels) or 'none'})")
    shown = [service] if service else labels
    width = max((len(label) for label in shown), default=0)
    prefixes = {
        label: service_prefix(label, width, PREFIX_COLORS[index % len(PREFIX_COLORS)])
        for index, label in enumerate(shown)
    }
    for label in shown:
        for line in _tail(root, label, TAIL_LINES).splitlines():
            sys.stdout.write(f"{prefixes[label]}{line}\n")
    sys.stdout.flush()
    if follow:
        _follow(root, prefixes)


def _follow(root: Path, prefixes: dict[str, str]) -> None:
    folder = state_dir(root)
    streams = {
        label: (folder / f"{label}.log").open(encoding="utf-8", errors="replace")
        for label in prefixes
    }
    for stream in streams.values():
        stream.seek(0, os.SEEK_END)
    try:
        while True:
            for label, stream in streams.items():
                for line in stream.readlines():
                    sys.stdout.write(f"{prefixes[label]}{line.rstrip()}\n")
            sys.stdout.flush()
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        print()
    finally:
        for stream in streams.values():
            stream.close()


def _tail(root: Path, label: str, count: int) -> str:
    log = state_dir(root) / f"{label}.log"
    if not log.is_file():
        return ""
    return "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-count:])


def stop(root: Path) -> list[str]:
    """Stops the background processes; returns those that were running."""
    return _stop_records([state_dir(root)])


def stop_others(root: Path) -> list[str]:
    """Stops the background processes of all other worktrees; returns what was stopped."""
    own = state_dir(root).resolve()
    folders = [
        folder for folder in _worktree_folders(root) if folder.resolve() != own and folder.is_dir()
    ]
    return _stop_records(folders, with_worktree=True)


def _stop_records(folders: list[Path], *, with_worktree: bool = False) -> list[str]:
    alive: list[tuple[int, str]] = []
    for folder in folders:
        wt_name = Path(_worktree_of(folder.parent)).name if with_worktree else ""
        for label, record in _records_in(folder).items():
            if is_alive(record["pid"]):
                name = f"{label} ({wt_name})" if with_worktree else label
                alive.append((record["pid"], name))
    for pid, _ in alive:
        signal_group(pid)
    deadline = time.monotonic() + STOP_SECONDS
    while any(is_alive(pid) for pid, _ in alive) and time.monotonic() < deadline:
        time.sleep(POLL_SECONDS)
    for pid, _ in alive:
        if is_alive(pid):
            signal_group(pid, signal.SIGKILL)
    for folder in folders:
        for stale in folder.glob("*.json") if folder.is_dir() else ():
            stale.unlink(missing_ok=True)
    return [name for _, name in alive]
