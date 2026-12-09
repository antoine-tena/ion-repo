"""The sites of a fleet repo (`core/` shared, `sites/<slug>/` for each site): which ones a branch's
changes reach, and the command that checks one.

The checks themselves, and the values they hold the sites to, belong to the fleet
(`core/tooling/check.mjs`, `core/fleet.toml`): ion-repo only chooses the sites. A change of a
site's folder reaches that site; one of the shared code or of the lock, the sites built against
today's core. A site pinned to an older core (its `core` is not the version of `core/package.json`)
is built apart from that core's tag, so the shared code does not reach it; the checks, which stay
today's, do (`core/tooling/`, `core/fleet.toml`).
"""

import json
import sys
import tomllib
from pathlib import Path, PurePosixPath

from ion_repo.dev.processes import pnpm_install_command
from ion_repo.install import pnpm_behind
from ion_repo.shell import KilnError, capture, run, run_status
from ion_repo.stack import Command

SITES_DIR = "sites"
CORE_DIR = "core"
CHECK_SCRIPT = "core/tooling/check.mjs"
CORE_PACKAGE = "core/package.json"
# The checks and their budgets are today's for every site, a pinned one included.
CHECK_PATHS = (f"{CORE_DIR}/tooling/", f"{CORE_DIR}/fleet.toml")
# The starting site is a copy source: changing it changes no site.
SKELETON_PREFIX = f"{CORE_DIR}/templates/"
SHARED_FILES = frozenset(
    {"package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml", "tsconfig.json", ".nvmrc"}
)
SITE_PATH_PARTS = 3  # sites/<slug>/<file>


def list_sites(root: Path) -> list[str]:
    folder = root / SITES_DIR
    if not folder.is_dir():
        return []
    return sorted(
        entry.name for entry in folder.iterdir() if entry.is_dir() and entry.name[0] != "."
    )


def affected_sites(root: Path, changed: list[str] | None) -> list[str]:
    """The sites to check for the changed files of the repo; None, all of them."""
    sites = list_sites(root)
    if changed is None or any(_reaches_every_site(path) for path in changed):
        return sites
    touched = {
        parts[1]
        for parts in (PurePosixPath(path).parts for path in changed)
        if len(parts) >= SITE_PATH_PARTS and parts[0] == SITES_DIR
    }
    if any(_reaches_current_sites(path) for path in changed):
        touched |= {slug for slug in sites if not is_pinned(root, slug)}
    return [slug for slug in sites if slug in touched]


def core_version(root: Path) -> str | None:
    """The version of today's `core/`."""
    try:
        version = json.loads((root / CORE_PACKAGE).read_text())["version"]
    except OSError, ValueError, KeyError, TypeError:
        return None
    return version if isinstance(version, str) else None


def is_pinned(root: Path, slug: str) -> bool:
    """Whether the site is built against an older core than today's (its tag)."""
    current = core_version(root)
    try:
        pinned = tomllib.loads((root / SITES_DIR / slug / "site.toml").read_text()).get("core")
    except OSError, tomllib.TOMLDecodeError:
        return False
    return current is not None and isinstance(pinned, str) and pinned != current


def _reaches_every_site(path: str) -> bool:
    return path.startswith(CHECK_PATHS)


def _reaches_current_sites(path: str) -> bool:
    if path in SHARED_FILES:
        return True
    return path.startswith(f"{CORE_DIR}/") and not path.startswith(SKELETON_PREFIX)


def site_command(slug: str) -> Command:
    return Command(f"site {slug}", ".", ("node", CHECK_SCRIPT, slug))


def check_site(root: Path, slug: str, *, as_json: bool = False) -> None:
    """The checks of one site alone, as `ion maintain check` calls them; with `as_json`, the
    standard output carries the report and nothing else, and the exit code is the script's."""
    if not (root / CHECK_SCRIPT).is_file():
        raise KilnError("--site checks a site of a fleet repo: no core/tooling/check.mjs here")
    if slug not in list_sites(root):
        raise KilnError(f"no site {slug}: sites/ holds {', '.join(list_sites(root)) or 'none'}")
    if pnpm_behind(root):
        install = capture if as_json else run
        install(pnpm_install_command(root), root)
    argv = ["node", CHECK_SCRIPT, *(["--json"] if as_json else []), slug]
    sys.stdout.flush()
    if code := run_status(argv, root, live=as_json):
        raise SystemExit(code)
