#!/usr/bin/env python3
"""PreToolUse (Edit, Write, NotebookEdit, apply_patch): protects secrets, lockfiles and archives.

These files are not edited by hand.
"""

import os
import re

import agent_io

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


def refusal(path: str) -> str | None:
    """Why `path` is not edited by hand, None when it may be."""
    name = os.path.basename(path)
    if path.endswith("/docs/_archive/README.md"):
        # The archive's own index is the one file kept up to date; the reports stay closed.
        return None
    if "/docs/_archive/" in path:
        return "docs/_archive/ is closed"
    if re.fullmatch(r"\.env(\..*)?", name) and not EXAMPLE.search(name):
        return "secrets file"
    if re.search(r"/\.[\w-]+/token$", path):
        return "service token: the user pastes it themselves"
    if name in LOCKFILES:
        return "lockfile: go through the package manager"
    return None


call = agent_io.read()
for path in call.paths:
    if reason := refusal(path):
        agent_io.refuse(call, f"Edit refused ({reason}): {path}")
