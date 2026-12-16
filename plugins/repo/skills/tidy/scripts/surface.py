#!/usr/bin/env python3
"""Print what a repo shows to the outside, one line each, to compare before and after moves."""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

DJANGO_ROUTE = re.compile(r"""\b(?:re_)?path\(\s*["']([^"']*)["']""")
ARGPARSE_OPTION = re.compile(r"""add_argument\(\s*["'](-[^"']+)["']""")
ARGPARSE_COMMAND = re.compile(r"""add_parser\(\s*["']([^"']+)["']""")
ENV_NAME = re.compile(r"^#?\s*([A-Z][A-Z0-9_]+)=", re.MULTILINE)


def lines_of(root: Path, name: str) -> list[str]:
    path = Path(name)
    if "pages" in path.parts and path.suffix in {".vue", ".astro", ".tsx"}:
        route = path.parts[path.parts.index("pages") + 1 :]
        return [f"page /{Path(*route).with_suffix('').as_posix()}"]
    if "migrations" in path.parts and path.stem != "__init__" and path.suffix == ".py":
        return [f"migration {path.parent.parent.name} {path.stem}"]
    if "management/commands/" in name and path.stem != "__init__":
        return [f"command {path.stem}"]
    text = (root / path).read_text(errors="replace") if (root / path).is_file() else ""
    if path.name.endswith("urls.py"):
        return [f"route {path.parent.name} /{route}" for route in DJANGO_ROUTE.findall(text)]
    if path.name == ".env.example":
        return [f"env {variable}" for variable in ENV_NAME.findall(text)]
    if path.name == "pyproject.toml":
        scripts = tomllib.loads(text).get("project", {}).get("scripts", {})
        return [f"entry point {name} = {target}" for name, target in scripts.items()]
    if path.suffix == ".py":
        return [f"option {option}" for option in ARGPARSE_OPTION.findall(text)] + [
            f"subcommand {name}" for name in ARGPARSE_COMMAND.findall(text)
        ]
    if path.name == "package.json":
        return [f"script {script}" for script in json.loads(text or "{}").get("scripts", {})]
    return []


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"], check=True, capture_output=True, text=True
    )
    names = [name for name in listed.stdout.split("\0") if name and "tests/" not in name]
    lines = sorted(line for name in names for line in lines_of(root, name))
    print("\n".join(lines))
    if not lines:
        print("surface.py: empty, so a comparison proves nothing here", file=sys.stderr)


if __name__ == "__main__":
    main()
