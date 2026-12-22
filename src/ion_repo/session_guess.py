"""Which repo a Claude Code session worked in, read from its transcript (ion-repo#T-385)."""

import json
import re
from collections.abc import Mapping
from pathlib import Path

SKIPPED_DIRS = frozenset({"node_modules", ".venv", "venv", "__pycache__", "target", "dist"})
PATH_KEYS = ("file_path", "path", "notebook_path")
MAX_SCAN_DEPTH = 4


def iter_entries(transcript: Path) -> list[dict[str, object]]:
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


def repos_below(root: Path) -> list[Path]:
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
    for match in re.finditer(
        r"(?:^|[;&|]\s*)(?:cd|git\s+-C)\s+([^\s;&|\"']+|\"[^\"]+\"|'[^']+')", command
    ):
        raw = match.group(1).strip("\"'")
        paths.append(_normalize_path(raw, cwd))
    # A whole absolute or `~/` path only: not the tail of a relative one, nor of a URL.
    for token in re.findall(r"(?<![\w.~/:-])(?:~/|/)[A-Za-z0-9._/-]+", command):
        paths.append(_normalize_path(token, cwd))
    return paths


def _normalize_path(raw: str, cwd: Path) -> Path:
    expanded = Path(raw).expanduser()
    if not expanded.is_absolute():
        expanded = cwd / expanded
    return expanded.resolve()


def _remap_path(path: Path, path_map: Mapping[Path, Path], repos: list[Path], root: Path) -> Path:
    """`path`, or where it is now when the code folder was reorganised since the session."""
    for old, new in path_map.items():
        if path == old or path.is_relative_to(old):
            return new / path.relative_to(old)
    if path.exists() or _enclosing_repo(path, repos) or not path.is_relative_to(root):
        return path
    parts = path.relative_to(root).parts
    matches = [repo for repo in repos if repo.name in parts]
    if len(matches) != 1:
        return path
    return matches[0].joinpath(*parts[parts.index(matches[0].name) + 1 :])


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
    root = launch_dir.resolve()
    touched: set[Path] = set()
    for entry in iter_entries(transcript):
        entry_cwd = Path(str(entry.get("cwd") or launch_dir))
        if (
            repo := _enclosing_repo(_remap_path(entry_cwd, mapping, repos, root), repos)
        ) is not None:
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
                mapped = _remap_path(cand, mapping, repos, root)
                if (repo := _enclosing_repo(mapped, repos)) is not None:
                    touched.add(repo)
    return next(iter(touched)) if len(touched) == 1 else None
