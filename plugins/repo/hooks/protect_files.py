#!/usr/bin/env python3
"""PreToolUse (Edit/Write/NotebookEdit): protects secrets, tokens, lockfiles and archives.

These files are not edited by hand.
"""

import json
import os
import re
import sys

path = json.load(sys.stdin).get("tool_input", {}).get("file_path") or ""
name = os.path.basename(path)
LOCKFILES = {
    "uv.lock",
    "poetry.lock",
    "pnpm-lock.yaml",
    "package-lock.json",
    "yarn.lock",
    "bun.lockb",
    "Cargo.lock",
}

# A template of an example file (`.env.example.jinja`) holds no secret either.
EXAMPLE = re.compile(r"\.(example|sample)(\.jinja)?$")

if path.endswith("/docs/_archive/README.md"):
    # The archive's own index is the one file kept up to date; the reports stay closed.
    sys.exit(0)
if "/docs/_archive/" in path:
    reason = "docs/_archive/ is closed"
elif re.fullmatch(r"\.env(\..*)?", name) and not EXAMPLE.search(name):
    reason = "secrets file"
elif re.search(r"/\.[\w-]+/token$", path):
    reason = "service token: the user pastes it themselves"
elif name in LOCKFILES:
    reason = "lockfile: go through the package manager"
else:
    sys.exit(0)
print(f"Edit refused ({reason}): {path}", file=sys.stderr)
sys.exit(2)
