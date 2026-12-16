"""Front packages that must not pass a major, whatever `ion repo update --major` finds."""

import json
import re
import subprocess
from pathlib import Path

# typescript-eslint and vue-tsc need the compiler API, which TypeScript 7 does not ship.
TOOLING_MAJOR_CEILINGS = {"typescript": 6}
NODE_TYPES_PACKAGE = "@types/node"
NODE_VERSION_FILE = ".nvmrc"
STABLE_VERSION_PATTERN = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def major_of(version: str) -> int:
    return int(version.split(".")[0])


def _node_major(project_dir: Path) -> int | None:
    """The Node major the front runs on: its `.nvmrc`, or the repo's."""
    for folder in (project_dir, project_dir.parent):
        version_path = folder / NODE_VERSION_FILE
        if version_path.is_file():
            found = re.match(r"v?(\d+)", version_path.read_text().strip())
            return int(found.group(1)) if found else None
    return None


def _held_major(name: str, project_dir: Path) -> int | None:
    # Node's types follow the Node that runs: newer ones accept APIs it does not have.
    if name == NODE_TYPES_PACKAGE:
        return _node_major(project_dir)
    return TOOLING_MAJOR_CEILINGS.get(name)


def _newest_of_major(project_dir: Path, manager: str, name: str, major: int) -> str | None:
    completed = subprocess.run(
        [manager, "view", name, "versions", "--json"],
        cwd=project_dir,
        capture_output=True,
        text=True,
        check=True,
    )
    published = json.loads(completed.stdout)
    stable = [
        found
        for version in ([published] if isinstance(published, str) else published)
        if (found := STABLE_VERSION_PATTERN.fullmatch(version)) and int(found.group(1)) == major
    ]
    if not stable:
        return None
    return max(stable, key=lambda found: tuple(map(int, found.groups()))).group(0)


def held_latest(project_dir: Path, manager: str, name: str, current: str, latest: str) -> str:
    """The version to move to: `latest`, unless it passes the package's held major, then the
    newest of that major. A project already past it chose so: nothing is held."""
    major = _held_major(name, project_dir)
    if major is None or not major_of(current) <= major < major_of(latest):
        return latest
    print(f"{name} stays on {major}.x ({latest} is out)")
    return _newest_of_major(project_dir, manager, name, major) or current
