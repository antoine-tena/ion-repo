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
from collections.abc import Mapping
from pathlib import Path

from ion_score import ui

from ion_repo import config
from ion_repo.shell import KilnError

CLAUDE_DIR = Path.home() / ".claude"
RECENT_SECONDS = 5 * 60
JOURNAL_NAME = "session-moves.jsonl"
SESSION_VARIABLE = "CLAUDE_CODE_SESSION_ID"
SKIPPED_DIRS = frozenset({"node_modules", ".venv", "venv", "__pycache__", "target", "dist"})
PATH_KEYS = ("file_path", "path", "notebook_path")
MAX_SCAN_DEPTH = 4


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
    return shlex.quote(text) if " " in text else text


def _running_sessions(claude_dir: Path) -> set[str]:
    running: set[str] = set()
    for record in (claude_dir / "sessions").glob("*.json"):
        try:
            session_id = json.loads(record.read_text(encoding="utf-8"))["sessionId"]
            os.kill(int(record.stem), 0)
        except PermissionError:
            running.add(session_id)
        except (OSError, ValueError, KeyError, TypeError):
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
    under_code = config.load().code_dir / repo_arg
    if under_code.is_dir():
        return under_code.resolve()
    raise KilnError(f"Repository folder not found: {repo_arg}")


def _find_sources(
    launch_dir: Path, session_id: str, dst_project: Path, claude_dir: Path
) -> list[Path]:
    projects_dir = claude_dir / "projects"
    launch_project = projects_dir / encode_project_path(launch_dir)
    primary = launch_project / f"{session_id}.jsonl"
    found: list[Path] = [primary] if primary.is_file() else []
    for candidate in sorted(projects_dir.glob(f"*/{session_id}.jsonl")):
        if candidate.parent == dst_project or candidate in found:
            continue
        if not found or _project_origin_missing(candidate):
            found.append(candidate)
    if not found:
        raise KilnError(f"Session {session_id} not found under {launch_project}.")
    return found


def _project_origin_missing(transcript: Path) -> bool:
    """True when the transcript's `cwd` matches its project folder and no longer exists on disk."""
    for entry in _iter_entries(transcript):
        cwd_value = entry.get("cwd")
        if isinstance(cwd_value, str) and cwd_value:
            origin = Path(cwd_value)
            if encode_project_path(origin) == transcript.parent.name:
                return not origin.exists()
    return False


def _iter_entries(transcript: Path) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for line in transcript.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if isinstance(data, dict):
            entries.append(data)
    return entries


def _merge_jsonl(sources: list[Path], dst_jsonl: Path) -> tuple[bool, int, bytes]:
    """Order parts chronologically (head first, tail appended). Returns `(appended, offset, tail)`."""
    dst_existed = dst_jsonl.is_file()
    offset = dst_jsonl.stat().st_size if dst_existed else 0
    if not dst_existed and len(sources) == 1:
        shutil.move(str(sources[0]), str(dst_jsonl))
        return False, 0, b""
    ordered = sorted(
        [*([dst_jsonl] if dst_existed else []), *sources],
        key=lambda p: p.stat().st_mtime,
    )
    if dst_existed and ordered[0] == dst_jsonl:
        tail_bytes = _concat_parts(ordered[1:])
        _append_bytes(dst_jsonl, tail_bytes)
        for src in sources:
            src.unlink()
        return True, offset, tail_bytes
    merged = _concat_parts(ordered)
    dst_jsonl.write_bytes(merged)
    for src in sources:
        src.unlink()
    return dst_existed, offset, merged


def _concat_parts(parts: list[Path]) -> bytes:
    chunks: list[bytes] = []
    for part in parts:
        data = part.read_bytes()
        if data and not data.endswith(b"\n"):
            data += b"\n"
        chunks.append(data)
    return b"".join(chunks)


def _append_bytes(dst: Path, data: bytes) -> None:
    if not data:
        return
    existing = dst.read_bytes()
    prefix = b"\n" if existing and not existing.endswith(b"\n") else b""
    with dst.open("ab") as handle:
        handle.write(prefix + data)


def _move_session_dir(src_dir: Path, dst_dir: Path) -> list[tuple[str, str]]:
    """Move `<id>/` or merge its files into `dst_dir`. Returns moved `(src, dst)` pairs."""
    if not src_dir.is_dir():
        return []
    if not dst_dir.exists():
        shutil.move(str(src_dir), str(dst_dir))
        return [(str(src_dir), str(dst_dir))]
    moved: list[tuple[str, str]] = []
    for item in sorted(src_dir.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(src_dir)
        target = dst_dir / rel
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(item), str(target))
            moved.append((str(item), str(target)))
    shutil.rmtree(src_dir, ignore_errors=True)
    return moved


def _move_missing_memory(src_project: Path, dst_project: Path, transcripts: list[Path]) -> bool:
    """Move `memory/` from `src_project` when its original folder no longer exists on disk."""
    src_mem = src_project / "memory"
    if not src_mem.is_dir() or not any(_project_origin_missing(t) for t in transcripts):
        return False
    dst_mem = dst_project / "memory"
    dst_mem.mkdir(parents=True, exist_ok=True)
    for item in sorted(src_mem.iterdir()):
        if item.name == "MEMORY.md" and item.is_file():
            _merge_memory_md(item, dst_mem / "MEMORY.md")
            item.unlink()
        elif item.is_file() and not (dst_mem / item.name).exists():
            shutil.move(str(item), str(dst_mem / item.name))
    if not any(src_mem.iterdir()):
        src_mem.rmdir()
    return True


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
    base = claude_dir or CLAUDE_DIR
    repo_path = _resolve_repo(launch_dir, repo_arg)
    dst_project = base / "projects" / encode_project_path(repo_path)
    sources = _find_sources(launch_dir, session_id, dst_project, base)
    if _is_active(session_id, sources, base, time.time() if now is None else now):
        raise KilnError(
            f"Session {session_id} is still active. Close it first, then run:\n"
            f"  ion repo session move {session_id} {_format_cd(repo_path)}"
        )
    dst_project.mkdir(parents=True, exist_ok=True)
    src_snapshots = [(str(s), s.read_bytes()) for s in sources]
    memory_moved = any(
        _move_missing_memory(src.parent, dst_project, [src]) for src in sources
    )
    appended, offset, _ = _merge_jsonl(sources, dst_project / f"{session_id}.jsonl")
    moved_dirs: list[tuple[str, str]] = []
    for src in sources:
        moved_dirs.extend(
            _move_session_dir(src.parent / session_id, dst_project / session_id)
        )
    _record_journal(
        {
            "session_id": session_id,
            "dst_jsonl": str(dst_project / f"{session_id}.jsonl"),
            "sources": [path for path, _ in src_snapshots],
            "appended": appended,
            "offset": offset,
            "moved_dirs": moved_dirs,
            "memory_moved": memory_moved,
        }
    )
    print(f"cd {_format_cd(repo_path)} && claude --resume {session_id}")
    return dst_project / f"{session_id}.jsonl"


def undo_last_move() -> None:
    """Undo the last recorded move from the session-moves journal."""
    path = _journal_path()
    if not path.is_file():
        raise KilnError("No session moves to undo.")
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        raise KilnError("No session moves to undo.")
    record = json.loads(lines.pop())
    dst_jsonl = Path(record["dst_jsonl"])
    sources = [Path(s) for s in record["sources"]]
    if record.get("appended"):
        if dst_jsonl.is_file():
            data = dst_jsonl.read_bytes()
            offset = int(record.get("offset", 0))
            dst_jsonl.write_bytes(data[:offset])
            if sources:
                sources[0].parent.mkdir(parents=True, exist_ok=True)
                sources[0].write_bytes(data[offset:].lstrip(b"\n"))
    elif dst_jsonl.is_file() and sources:
        sources[0].parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dst_jsonl), str(sources[0]))
    for src_str, dst_str in reversed(record.get("moved_dirs", [])):
        dst_p, src_p = Path(dst_str), Path(src_str)
        if dst_p.exists() and not src_p.exists():
            src_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dst_p), str(src_p))
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    ui.success(f"Undid move of session {record['session_id']}.")


def _repos_below(root: Path) -> list[Path]:
    found: list[Path] = []
    level = [root]
    for _ in range(MAX_SCAN_DEPTH):
        below: list[Path] = []
        for folder in level:
            if not folder.is_dir():
                continue
            for entry in sorted(folder.iterdir(), key=lambda p: p.name):
                if entry.name.startswith(".") or entry.name in SKIPPED_DIRS or not entry.is_dir():
                    continue
                if (entry / ".git").exists():
                    found.append(entry.resolve())
                else:
                    below.append(entry)
        level = below
    return found


def _bash_paths(command: str, cwd: Path) -> list[Path]:
    paths: list[Path] = []
    for match in re.finditer(r"(?:^|[;&|]\s*)(?:cd|git\s+-C)\s+([^\s;&|\"']+|\"[^\"]+\"|'[^']+')", command):
        raw = match.group(1).strip("\"'")
        paths.append(_normalize_path(raw, cwd))
    for token in re.findall(r"(?:~|/)[A-Za-z0-9._/-]+", command):
        paths.append(_normalize_path(token, cwd))
    return paths


def _normalize_path(raw: str, cwd: Path) -> Path:
    expanded = Path(raw).expanduser()
    if not expanded.is_absolute():
        expanded = cwd / expanded
    return expanded.resolve()


def _remap_path(path: Path, path_map: Mapping[Path, Path], repos: list[Path]) -> Path:
    for old, new in path_map.items():
        if path == old or path.is_relative_to(old):
            return new / path.relative_to(old)
    if not path.exists():
        matches = [repo for repo in repos if repo.name == path.name or path.name in repo.parts]
        if len(matches) == 1:
            return matches[0]
    return path


def _enclosing_repo(path: Path, repos: list[Path]) -> Path | None:
    matching = [repo for repo in repos if path == repo or path.is_relative_to(repo)]
    return max(matching, key=lambda r: len(r.parts)) if matching else None


def guess_repo(
    transcript: Path,
    launch_dir: Path,
    repos: list[Path],
    *,
    path_map: Mapping[Path, Path] | None = None,
) -> Path | None:
    """Return the unique repo in `repos` touched by `transcript`, or None if zero or multiple."""
    mapping = {k.resolve(): v.resolve() for k, v in (path_map or {}).items()}
    touched: set[Path] = set()
    for entry in _iter_entries(transcript):
        entry_cwd = Path(str(entry.get("cwd") or launch_dir))
        if (repo := _enclosing_repo(_remap_path(entry_cwd, mapping, repos), repos)) is not None:
            touched.add(repo)
        msg = entry.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            tool_input = block.get("input") or {}
            if not isinstance(tool_input, dict):
                continue
            candidates: list[Path] = []
            for key in PATH_KEYS:
                if isinstance(val := tool_input.get(key), str) and val:
                    candidates.append(_normalize_path(val, entry_cwd))
            if isinstance(cmd := tool_input.get("command"), str) and cmd:
                candidates.extend(_bash_paths(cmd, entry_cwd))
            for cand in candidates:
                mapped = _remap_path(cand, mapping, repos)
                if (repo := _enclosing_repo(mapped, repos)) is not None:
                    touched.add(repo)
    return next(iter(touched)) if len(touched) == 1 else None


def offer_moves(
    launch_dir: Path,
    *,
    claude_dir: Path | None = None,
    now: float | None = None,
    ask: object | None = None,
) -> list[tuple[str, Path]]:
    """Find sessions in `launch_dir` pointing into a single repo below and offer to move them."""
    base = claude_dir or CLAUDE_DIR
    current_time = time.time() if now is None else now
    launch_project = base / "projects" / encode_project_path(launch_dir)
    if not launch_project.is_dir():
        ui.note(f"No sessions found for {launch_dir}.")
        return []
    repos = _repos_below(launch_dir)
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
        launch_project = CLAUDE_DIR / "projects" / encode_project_path(cwd)
        transcript = launch_project / f"{session_id}.jsonl"
        repos = _repos_below(cwd)
        repo = guess_repo(transcript, cwd, repos) if transcript.is_file() else None
        if repo is None:
            raise KilnError("Usage: ion repo session move <id> <repo>")
        move_session(cwd, session_id, str(repo))
        return
    if len(args) == 2:
        move_session(cwd, args[0], args[1])
        return
    raise KilnError("Usage: ion repo session move [<id> <repo>]")
