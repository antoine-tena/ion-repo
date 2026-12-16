"""The sites of a fleet repo (`core/` shared, `sites/<slug>/` for each site): which ones a branch's
changes reach, and the command that checks one.

The checks themselves, and the values they hold the sites to, belong to the fleet
(`core/tooling/check.mjs`, `core/fleet.toml`): ion-repo only chooses the sites. A change of a
site's folder reaches that site; one of the shared code or of the lock, the sites built against
today's core. A site pinned to an older core (its `core` is not the version of `core/package.json`)
is built apart from that core's tag, so the shared code does not reach it; the checks, which stay
today's, do (`core/tooling/`, `core/fleet.toml`).
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path, PurePosixPath

from ion_score import ui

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
BUILD_SCRIPT = "core/tooling/build.mjs"
WRANGLER = "node_modules/.bin/wrangler"
EXIT_UNKNOWN_SITE = 2
# A preview's host is `<alias>-<worker>.<subdomain>.workers.dev`: one DNS label for both names.
DNS_LABEL_MAX_LENGTH = 63
ALIAS_HASH_LENGTH = 6
# The studio refuses a longer address.
PREVIEW_ADDRESS_MAX_LENGTH = 300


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


def preview_site(root: Path, slug: str, *, as_json: bool = False) -> None:
    """Builds one site and uploads it as a preview version of its Worker, never to production.

    Wrangler authenticates by itself (`wrangler login` or `CLOUDFLARE_API_TOKEN`): no token is
    read here. The build's and wrangler's output go to stderr, stdout only carries the answer.
    """
    if not (root / BUILD_SCRIPT).is_file():
        raise KilnError("preview builds a site of a fleet repo: no core/tooling/build.mjs here")
    if slug not in list_sites(root):
        ui.error(f"no site {slug}: sites/ holds {', '.join(list_sites(root)) or 'none'}")
        raise SystemExit(EXIT_UNKNOWN_SITE)
    alias = preview_alias(_branch(root), slug)
    if pnpm_behind(root):
        _to_stderr(pnpm_install_command(root), root, "pnpm install")
    _to_stderr(["node", BUILD_SCRIPT, slug], root, f"the build of {slug}")
    address = _upload_preview(root, slug, alias)
    print(json.dumps({"slug": slug, "address": address}) if as_json else address)


def preview_alias(branch: str, slug: str) -> str:
    """The branch's preview alias: the same at each run, and its own (the hash tells apart
    `feat/a` and `feat-a`, or two long names cut alike)."""
    digest = hashlib.sha256(branch.encode()).hexdigest()[:ALIAS_HASH_LENGTH]
    room = DNS_LABEL_MAX_LENGTH - len(slug) - len("-") - len("-") - len(digest)
    if room < 1:
        raise KilnError(f"site {slug}: its name leaves no room for a preview alias")
    words = re.sub(r"[^a-z0-9]+", "-", branch.lower()).strip("-")
    # Cloudflare wants a letter first.
    if not words[:1].isalpha():
        words = f"b-{words}"
    return f"{words[:room].rstrip('-')}-{digest}"


def _branch(root: Path) -> str:
    try:
        return capture(["git", "symbolic-ref", "--short", "HEAD"], root)
    except KilnError:
        raise KilnError("the preview is named after the branch: HEAD is on none") from None


def _to_stderr(
    argv: list[str], root: Path, what: str, env: dict[str, str] | None = None, hint: str = ""
) -> None:
    sys.stderr.flush()
    try:
        # No input: wrangler without a login then fails instead of asking.
        code = subprocess.run(
            argv, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=2, check=False
        ).returncode
    except OSError as error:
        raise KilnError(f"{what} did not start: {error}") from error
    if code:
        raise KilnError(f"{what} failed (code {code}), see above{hint}")


def _upload_preview(root: Path, slug: str, alias: str) -> str:
    wrangler = root / WRANGLER
    if not wrangler.is_file():
        raise KilnError("no wrangler in this fleet: run ion repo update, then pnpm install")
    argv = [
        str(wrangler),
        "versions",
        "upload",
        "--config",
        f"{SITES_DIR}/{slug}/wrangler.jsonc",
        "--name",
        slug,
        "--preview-alias",
        alias,
    ]
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "wrangler.ndjson"
        _to_stderr(
            argv,
            root,
            "wrangler versions upload",
            {**os.environ, "WRANGLER_OUTPUT_FILE_PATH": str(report)},
            f" (the Worker {slug} must exist already, with a wrangler login or token)",
        )
        address = _alias_address(report)
    if address is None:
        raise KilnError(
            f"uploaded, but wrangler gave no preview address: enable Preview URLs of Worker {slug}"
        )
    return address


def _alias_address(report: Path) -> str | None:
    """The alias's address in wrangler's structured output (one JSON object per line)."""
    if not report.is_file():
        return None
    for line in report.read_text().splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("type") == "version-upload":
            address = entry.get("preview_alias_url")
            if (
                isinstance(address, str)
                and address.startswith("https://")
                and len(address) <= PREVIEW_ADDRESS_MAX_LENGTH
            ):
                return address
    return None
