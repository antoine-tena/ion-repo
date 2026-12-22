#!/usr/bin/env python3
"""Shift local dev ports in copied `.env*` files by the worktree's deterministic port offset."""

import hashlib
import re
import sys
from pathlib import Path

# Tauri's 1420 aside: `tauri.conf.json` fixes it.
DEV_PORTS = frozenset((8000, 2718, 3000, 4321, 5173, 8501, 8050))
PORT_OFFSET_MIN = 10
PORT_OFFSET_SPAN = 990
# Same offset as `ion repo dev` (src/ion_repo/dev/ports.py; test_worktree_hooks.py compares them).
PORTS_AVOIDED = frozenset((3659, 5060, 5061, 5432, 5433, 5672, 5900, 6000))
_LOCAL_PORT = re.compile(r"\b(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]):(\d+)\b")
_ENV_PORT_LINE = re.compile(
    r"^(\s*(?:export\s+)?(?:[A-Z0-9_]*_)?PORT\s*=\s*)(['\"]?)(\d+)(\2\s*(?:#.*)?)$"
)


def port_offset(name: str) -> int:
    digest = hashlib.sha256(name.encode("utf-8")).digest()
    step = int.from_bytes(digest[:2], "big") % PORT_OFFSET_SPAN
    while any(port + PORT_OFFSET_MIN + step in PORTS_AVOIDED for port in DEV_PORTS):
        step = (step + 1) % PORT_OFFSET_SPAN
    return PORT_OFFSET_MIN + step


def rewrite_env_ports(text: str, offset: int) -> str:
    if offset <= 0:
        return text
    moves = {port: port + offset for port in DEV_PORTS}
    lines: list[str] = []
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        if not stripped or stripped.startswith("#"):
            lines.append(line)
            continue
        ending = "\n" if line.endswith("\n") else ""
        body = line[:-1] if ending else line
        match = _ENV_PORT_LINE.match(body)
        if match and (port := int(match[3])) in moves:
            body = f"{match[1]}{match[2]}{moves[port]}{match[4]}"
        else:
            body = _LOCAL_PORT.sub(
                lambda m: f"{m[1]}:{moves.get(int(m[2]), int(m[2]))}",
                body,
            )
        lines.append(f"{body}{ending}")
    return "".join(lines)


def main(argv: list[str]) -> None:
    if len(argv) < 3:
        return
    offset = port_offset(argv[1])
    for raw_path in argv[2:]:
        path = Path(raw_path)
        if not path.is_file():
            continue
        original = path.read_text(encoding="utf-8")
        updated = rewrite_env_ports(original, offset)
        if updated != original:
            path.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv)
