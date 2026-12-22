#!/usr/bin/env python3
"""The host's secrets against what the code reads, for `/repo:release`: names only, no value is
read or printed. A variable never set on the host takes its feature down, and no check sees it.

Usage: host_secrets.py --example backend/.env.example [--example …] [--wrangler wrangler.jsonc]
       [--set "<command that sets {name}>"] -- <command listing the host's secret names>
(Cloudflare Workers: `wrangler secret list`, JSON; VPS: one name per line).
A variable is optional when its line, or the comment above it, says so.
Exit 0: every required name is set. 1: some are missing. 2: a file or the host cannot be read.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
DECLARATION = re.compile(rf"\s*(?:export\s+)?({NAME.pattern})\s*=(.*)")
COMMENTED_DECLARATION = re.compile(r"#\s*[A-Z_][A-Z0-9_]*=")
OPTIONAL = re.compile(r"(?<!not )\b(?:optional|facultatif)\b", re.IGNORECASE)
TRAILING_COMMENT = re.compile(r"(?:^|\s)#(.*)")
# A JSONC string is kept whole: a `//` or a comma inside it is its own.
STRING = r'("(?:\\.|[^"\\])*")'
COMMENT = re.compile(rf"{STRING}|//[^\n]*|/\*.*?\*/", re.DOTALL)
TRAILING_COMMA = re.compile(rf"{STRING}|,(?=\s*[}}\]])")


def declared(text: str) -> dict[str, bool]:
    """Names an env example declares, each with whether it is optional. A comment covers the
    variables below it, up to the next comment, blank line or commented-out variable."""
    names: dict[str, bool] = {}
    is_block_optional = in_comment = False
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or COMMENTED_DECLARATION.match(stripped):
            is_block_optional = in_comment = False
        elif stripped.startswith("#"):
            is_marked = bool(OPTIONAL.search(stripped))
            is_block_optional = is_marked or (in_comment and is_block_optional)
            in_comment = True
        else:
            in_comment = False
            if match := DECLARATION.fullmatch(line):
                comment = TRAILING_COMMENT.search(match[2])
                is_marked = bool(comment and OPTIONAL.search(comment[1]))
                names[match[1]] = is_block_optional or is_marked
    return names


def worker_vars(path: Path) -> set[str]:
    """Plain variables of a Worker's configuration: set on the host, though not secrets."""
    text = COMMENT.sub(lambda found: found[1] or "", path.read_text(encoding="utf-8"))
    text = TRAILING_COMMA.sub(lambda found: found[1] or "", text)
    return set(json.loads(text).get("vars", {}))


def host_names(command: list[str]) -> set[str]:
    """Names listed by `command`. Its output is never echoed: it could hold a value."""
    output = subprocess.run(
        command, capture_output=True, text=True, check=True, timeout=60, stdin=subprocess.DEVNULL
    ).stdout.strip()
    if output.startswith("["):
        return {entry["name"] for entry in json.loads(output)}
    names = {line.strip() for line in output.splitlines() if line.strip()}
    if not all(NAME.fullmatch(name) for name in names):
        raise ValueError("the command must list names only, never `NAME=value` lines")
    return names


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--example", action="append", required=True, type=Path)
    parser.add_argument("--wrangler", action="append", default=[], type=Path)
    parser.add_argument("--set", dest="setter", help="command printed for each missing {name}")
    parser.add_argument("command", nargs="+")
    args = parser.parse_args()
    required: dict[str, list[str]] = {}
    optional: set[str] = set()
    try:
        for example in args.example:
            for name, is_optional in declared(example.read_text(encoding="utf-8")).items():
                if is_optional:
                    optional.add(name)
                else:
                    required.setdefault(name, []).append(str(example))
        present = host_names(args.command)
        for config in args.wrangler:
            present |= worker_vars(config)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as error:
        detail = getattr(error, "stderr", None) or error
        print(f"cannot compare the names, nothing proven: {str(detail).strip()}")
        return 2
    unset_optional = sorted(optional - set(required) - present)
    if unset_optional:
        print(f"optional, not set (warning only): {', '.join(unset_optional)}")
    missing = [name for name in required if name not in present]
    for name in missing:
        print(f"missing on the host: {name} ({', '.join(required[name])})")
        if args.setter:
            print(f"  set it: {args.setter.replace('{name}', name)}")
    if not missing:
        print(f"every required name is set on the host ({len(required)})")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
