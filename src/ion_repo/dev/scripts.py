"""Which scripts of a `package.json` would start a server a second time: a variant of `dev`, a
script `dev` or a `Procfile.dev` line already runs, a root script that only runs a folder served
on its own."""

import re
from collections.abc import Iterable, Mapping
from pathlib import PurePosixPath

# `env`, `cross-env` and `NAME=value` before a command.
_ENV = r"(?:(?:env|cross-env)\s+)?(?:[A-Za-z_]\w*=\S*\s+)*"
_ENV_PREFIX = re.compile(rf"^{_ENV}")
_WORKSPACE_RUNNER = re.compile(r"(?:^|[\s&;|])(?:turbo|nx|lerna)\s")
_MANAGER = r"(?:npm|pnpm|yarn|bun)"
_SERVER_SCRIPT = r"(?:dev|start|serve)"
# `dev` of another folder, and nothing else: `--filter web`, `--dir web`, `--workspace=web`, `cd`.
_DELEGATIONS = tuple(
    re.compile(rf"^{pattern}$")
    for pattern in (
        rf"{_MANAGER} (?:run )?(?:--filter|-F)[= ](?P<to>\S+) (?:run )?{_SERVER_SCRIPT}",
        rf"{_MANAGER} (?:--dir|--prefix|--cwd|-C)[= ](?P<to>\S+) (?:run )?{_SERVER_SCRIPT}",
        rf"{_MANAGER} run {_SERVER_SCRIPT} (?:--workspace|--prefix|-w)[= ](?P<to>\S+)",
        rf"yarn workspace (?P<to>\S+) (?:run )?{_SERVER_SCRIPT}",
        rf"cd (?P<to>\S+) && {_MANAGER} (?:run )?{_SERVER_SCRIPT}",
    )
)


def without_variants(names: list[str], scripts: Mapping[str, object]) -> list[str]:
    """`names` without what `dev` covers: the same command under another name or environment, a
    script it runs itself (`concurrently npm:dev:*`), a narrower run of its workspace runner
    (`turbo dev -F web`). A watcher beside it (`dev:css`) stays."""
    dev = scripts.get("dev")
    if not isinstance(dev, str):
        return names
    return [name for name in names if name == "dev" or not _covered(dev, name, str(scripts[name]))]


def _covered(dev: str, name: str, script: str) -> bool:
    if _ENV_PREFIX.sub("", script) == _ENV_PREFIX.sub("", dev):
        return True
    if _WORKSPACE_RUNNER.search(dev) and _WORKSPACE_RUNNER.search(script):
        return True
    group, colon, _ = name.partition(":")
    named = rf"(?<![\w-]){re.escape(name)}(?![\w:*-])"
    return bool(colon) and (f"{group}:*" in dev or bool(re.search(named, dev)))


def run_by_lines(name: str, lines: Iterable[str]) -> bool:
    """Whether a `Procfile.dev` line runs the script (`vite: yarn dev`)."""
    runs = re.compile(rf"{_ENV}{_MANAGER} (?:run )?{re.escape(name)}(?:\s|$)")
    return any(runs.match(line) for line in lines)


def delegates_to(script: str, folders: Mapping[str, str]) -> bool:
    """Whether the script only runs the dev server of one of `folders` (path: package name)."""
    for pattern in _DELEGATIONS:
        if found := pattern.match(script.strip()):
            target = str(PurePosixPath(found["to"].strip("\"'")))
            return target in folders or target in folders.values()
    return False
