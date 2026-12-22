"""`ion repo session move`: file a Claude Code session under its repo afterwards (ion-repo#T-385).

A session started outside any repo (e.g. `~/code`) keeps its transcript under the launch folder's
project directory (`~/.claude/projects/<encoded>/`), so `claude --resume` inside the repo does
not list it. Moving `<id>.jsonl` (and `<id>/`) to the repo's project directory files it there
without touching the `cwd` recorded inside the transcript or creating symlinks.
"""

import json
import os
import re
import shlex
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from ion_score import ui

from ion_repo import config
from ion_repo.session_guess import guess_repo, iter_entries, repos_below
from ion_repo.shell import KilnError

CLAUDE_DIR = Path.home() / ".claude"
RECENT_SECONDS = 5 * 60
JOURNAL_NAME = "session-moves.jsonl"
SESSION_VARIABLE = "CLAUDE_CODE_SESSION_ID"


def encode_project_path(path: Path) -> str:
    """Claude Code's project folder name for `path`: non-alphanumeric (except `-`) becomes `-`."""
    return re.sub(r"[^A-Za-z0-9-]", "-", str(path.resolve()))


def _home_relative(folder: Path) -> str:
    home = Path.home()
    return (
        f"~/{folder.relative_to(home).as_posix()}" if folder.is_relative_to(home) else str(folder)
    )


def _format_cd(folder: Path) -> str:
    text = _home_relative(folder)
    if text.startswith("~/"):  # the `~` stays outside the quotes, or the shell keeps it as is
        return "~/" + shlex.quote(text[2:])
    return shlex.quote(text)


def _claude_dir() -> Path:
    """The account in use: `CLAUDE_CONFIG_DIR` when set, else `~/.claude`."""
    chosen = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(chosen) if chosen else CLAUDE_DIR


def _running_sessions(claude_dir: Path) -> set[str]:
    running: set[str] = set()
    for record in (claude_dir / "sessions").glob("*.json"):
        try:
            session_id = json.loads(record.read_text(encoding="utf-8"))["sessionId"]
            os.kill(int(record.stem), 0)
        except PermissionError:
            running.add(session_id)
        except OSError, ValueError, KeyError, TypeError:
            continue
        else:
            running.add(session_id)
    return running


def _is_active(session_id: str, transcripts: list[Path], claude_dir: Path, now: float) -> bool:
    if session_id == os.environ.get(SESSION_VARIABLE):
        return True
    if session_id in _running_sessions(claude_dir):
        return True
    return any(now - path.stat().st_mtime < RECENT_SECONDS for path in transcripts if path.exists())


def _resolve_repo(cwd: Path, repo_arg: str) -> Path:
    candidate = Path(repo_arg).expanduser()
    if not candidate.is_absolute():
        candidate = cwd / candidate
    if candidate.is_dir():
        return candidate.resolve()
    under_code = config.load_config().code_dir / repo_arg
    if under_code.is_dir():
        return under_code.resolve()
    raise KilnError(f"Repository folder not found: {repo_arg}")


def _find_sources(
    launch_dir: Path, session_id: str, dst_project: Path, claude_dir: Path
) -> list[Path]:
    projects_dir = claude_dir / "projects"
    launch_project = projects_dir / encode_project_path(launch_dir)
    primary = launch_project / f"{session_id}.jsonl"
    found = [primary] if primary.is_file() and launch_project != dst_project else []
    for candidate in sorted(projects_dir.glob(f"*/{session_id}.jsonl")):
        if candidate.parent == dst_project or candidate in found:
            continue
        if not found or _project_origin_missing(candidate):
            found.append(candidate)
    if found:
        return found
    if (dst_project / f"{session_id}.jsonl").is_file():
        raise KilnError(f"Session {session_id} is already filed there.")
    raise KilnError(f"Session {session_id} not found under {launch_project}.")


def _project_origin_missing(transcript: Path) -> bool:
    """True when the transcript's `cwd` matches its project folder and no longer exists on disk."""
    for entry in iter_entries(transcript):
        cwd_value = entry.get("cwd")
        if isinstance(cwd_value, str) and cwd_value:
            origin = Path(cwd_value)
            if encode_project_path(origin) == transcript.parent.name:
                return not origin.exists()
    return False


def _merge_jsonl(sources: list[Path], dst_jsonl: Path) -> list[tuple[str, int, int]]:
    """Join the parts into `dst_jsonl`, oldest first; returns `(path, size, size joined)` of
    each part, what `--undo` cuts the file back with."""
    if not dst_jsonl.is_file() and len(sources) == 1:
        shutil.move(str(sources[0]), str(dst_jsonl))
        return [(str(sources[0]), 0, 0)]
    present = [dst_jsonl] if dst_jsonl.is_file() else []
    parts: list[tuple[str, int, int]] = []
    chunks: list[bytes] = []
    for part in sorted([*present, *sources], key=lambda p: p.stat().st_mtime):
        data = part.read_bytes()
        joined = data + b"\n" if data and not data.endswith(b"\n") else data
        parts.append((str(part), len(data), len(joined)))
        chunks.append(joined)
    partial = dst_jsonl.with_name(f"{dst_jsonl.name}.tmp")
    partial.write_bytes(b"".join(chunks))
    os.replace(partial, dst_jsonl)
    for src in sources:
        src.unlink()
    return parts


def _move_session_dir(src_dir: Path, dst_dir: Path) -> list[tuple[str, str]]:
    """Move `<id>/` or merge its files into `dst_dir`, returning the moved `(src, dst)` pairs. A
    file the destination already has stays where it was: nothing is overwritten or deleted."""
    if not src_dir.is_dir():
        return []
    if not dst_dir.exists():
        shutil.move(str(src_dir), str(dst_dir))
        return [(str(src_dir), str(dst_dir))]
    moved: list[tuple[str, str]] = []
    for item in sorted(src_dir.rglob("*")):
        target = dst_dir / item.relative_to(src_dir)
        if item.is_file() and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(item), str(target))
            moved.append((str(item), str(target)))
    _remove_empty_folders(src_dir)
    return moved


def _remove_empty_folders(root: Path) -> None:
    for folder in [*sorted(root.rglob("*"), reverse=True), root]:
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def _read_text(path: Path) -> str | None:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None


def _move_missing_memory(
    src_project: Path, dst_project: Path, transcripts: list[Path]
) -> dict[str, object]:
    """Move `memory/` from `src_project` when its original folder no longer exists on disk;
    returns what `--undo` needs: the files moved, and both indexes as they were."""
    src_mem = src_project / "memory"
    if not src_mem.is_dir() or not any(_project_origin_missing(t) for t in transcripts):
        return {}
    dst_mem = dst_project / "memory"
    dst_mem.mkdir(parents=True, exist_ok=True)
    done: dict[str, object] = {}
    moved: list[tuple[str, str]] = []
    for item in sorted(src_mem.iterdir()):
        if item.name == "MEMORY.md" and item.is_file():
            index = dst_mem / item.name
            done["index"] = [str(item), _read_text(item), str(index), _read_text(index)]
            _merge_memory_md(item, index)
            item.unlink()
        elif item.is_file() and not (dst_mem / item.name).exists():
            shutil.move(str(item), str(dst_mem / item.name))
            moved.append((str(item), str(dst_mem / item.name)))
    _remove_empty_folders(src_mem)
    return {**done, "files": moved}


def _merge_memory_md(src_md: Path, dst_md: Path) -> None:
    src_lines = src_md.read_text(encoding="utf-8", errors="replace").splitlines()
    if not dst_md.is_file():
        dst_md.write_text("\n".join(src_lines) + "\n", encoding="utf-8")
        return
    dst_lines = dst_md.read_text(encoding="utf-8", errors="replace").splitlines()
    seen = set(dst_lines)
    added = [line for line in src_lines if line not in seen]
    if added:
        combined = [*dst_lines, *added]
        dst_md.write_text("\n".join(combined) + "\n", encoding="utf-8")


def _journal_path() -> Path:
    return config.state_dir() / JOURNAL_NAME


def _record_journal(entry: dict[str, object]) -> None:
    path = _journal_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def move_session(
    launch_dir: Path,
    session_id: str,
    repo_arg: str,
    *,
    claude_dir: Path | None = None,
    now: float | None = None,
) -> Path:
    """Move `session_id` from `launch_dir`'s project folder to `repo_arg`'s project folder."""
    base = claude_dir or _claude_dir()
    repo_path = _resolve_repo(launch_dir, repo_arg)
    dst_project = base / "projects" / encode_project_path(repo_path)
    sources = _find_sources(launch_dir, session_id, dst_project, base)
    if _is_active(session_id, sources, base, time.time() if now is None else now):
        raise KilnError(
            f"Session {session_id} is still active. Close it first, then run:\n"
            f"  ion repo session move {session_id} {_format_cd(repo_path)}"
        )
    dst_project.mkdir(parents=True, exist_ok=True)
    dst_jsonl = dst_project / f"{session_id}.jsonl"
    memories = [_move_missing_memory(src.parent, dst_project, [src]) for src in sources]
    parts = _merge_jsonl(sources, dst_jsonl)
    moved_dirs: list[tuple[str, str]] = []
    for src in sources:
        moved_dirs.extend(_move_session_dir(src.parent / session_id, dst_project / session_id))
    _record_journal(
        {
            "session_id": session_id,
            "claude_dir": str(base),
            "dst_jsonl": str(dst_jsonl),
            "parts": parts,
            "moved_dirs": moved_dirs,
            "memory": [memory for memory in memories if memory],
        }
    )
    print(f"cd {_format_cd(repo_path)} && claude --resume {session_id}")
    return dst_jsonl


def _split_back(dst_jsonl: Path, parts: list[list[object]]) -> None:
    """Give each part its bytes back; what was written since the move goes to the last one."""
    if len(parts) == 1:
        source = Path(str(parts[0][0]))
        source.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dst_jsonl), str(source))
        return
    data, start = dst_jsonl.read_bytes(), 0
    restored: dict[Path, bytes] = {}
    for index, (path, size, joined) in enumerate(parts):
        chunk = data[start : start + int(str(joined))]
        start += int(str(joined))
        added = data[start:] if index == len(parts) - 1 else b""
        restored[Path(str(path))] = chunk if added else chunk[: int(str(size))]
        restored[Path(str(path))] += added
    if dst_jsonl not in restored:
        dst_jsonl.unlink()
    for path, content in restored.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def _move_back(pairs: list[list[str]]) -> None:
    for source, moved in reversed(pairs):
        if Path(moved).exists() and not Path(source).exists():
            Path(source).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(moved, source)


def _restore_memory(memory: dict[str, list[Any]]) -> None:
    _move_back(memory.get("files", []))
    if "index" in memory:
        source, source_text, index, index_text = memory["index"]
        Path(source).parent.mkdir(parents=True, exist_ok=True)
        Path(source).write_text(source_text, encoding="utf-8")
        if index_text is None:
            Path(index).unlink(missing_ok=True)
        else:
            Path(index).write_text(index_text, encoding="utf-8")


def undo_last_move() -> None:
    """Undo the last recorded move from the session-moves journal."""
    path = _journal_path()
    if not path.is_file():
        raise KilnError("No session moves to undo.")
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        raise KilnError("No session moves to undo.")
    record = json.loads(lines.pop())
    session_id, dst_jsonl = record["session_id"], Path(record["dst_jsonl"])
    if _is_active(session_id, [], Path(record["claude_dir"]), time.time()):
        raise KilnError(f"Session {session_id} is still active. Close it first, then undo.")
    if dst_jsonl.is_file():
        _split_back(dst_jsonl, record["parts"])
    _move_back(record["moved_dirs"])
    for memory in record["memory"]:
        _restore_memory(memory)
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    ui.success(f"Undid move of session {session_id}.")


def offer_moves(
    launch_dir: Path,
    *,
    claude_dir: Path | None = None,
    now: float | None = None,
    ask: object | None = None,
) -> list[tuple[str, Path]]:
    """Find sessions in `launch_dir` pointing into a single repo below and offer to move them."""
    base = claude_dir or _claude_dir()
    current_time = time.time() if now is None else now
    launch_project = base / "projects" / encode_project_path(launch_dir)
    if not launch_project.is_dir():
        ui.note(f"No sessions found for {launch_dir}.")
        return []
    repos = repos_below(launch_dir)
    if not repos:
        ui.note(f"No repositories found below {launch_dir}.")
        return []
    candidates: list[tuple[str, Path]] = []
    for transcript in sorted(launch_project.glob("*.jsonl")):
        session_id = transcript.stem
        if _is_active(session_id, [transcript], base, current_time):
            continue
        repo = guess_repo(transcript, launch_dir, repos)
        if repo is not None:
            candidates.append((session_id, repo))
    if not candidates:
        ui.note("No sessions to move.")
        return []
    for session_id, repo in candidates:
        ui.note(f"{session_id} -> {_home_relative(repo)}")
    interactive = ask is not None or (sys.stdin.isatty() and sys.stdout.isatty())
    if interactive:
        prompt_fn = ask if callable(ask) else input
        answer = str(prompt_fn(f"Move {len(candidates)} session(s)? [y/N] ")).strip().lower()
        if answer in {"y", "yes", "o", "oui"}:
            for session_id, repo in candidates:
                move_session(launch_dir, session_id, str(repo), claude_dir=base, now=current_time)
    else:
        for session_id, repo in candidates:
            print(f"ion repo session move {session_id} {_format_cd(repo)}")
    return candidates


def run(cwd: Path, args: list[str], *, undo: bool = False) -> None:
    """Entry point for `ion repo session move`."""
    if undo:
        undo_last_move()
        return
    if not args:
        offer_moves(cwd)
        return
    if len(args) == 1:
        session_id = args[0]
        launch_project = _claude_dir() / "projects" / encode_project_path(cwd)
        transcript = launch_project / f"{session_id}.jsonl"
        repos = repos_below(cwd)
        repo = guess_repo(transcript, cwd, repos) if transcript.is_file() else None
        if repo is None:
            raise KilnError("Usage: ion repo session move <id> <repo>")
        move_session(cwd, session_id, str(repo))
        return
    if len(args) == 2:
        move_session(cwd, args[0], args[1])
        return
    raise KilnError("Usage: ion repo session move [<id> <repo>]")
