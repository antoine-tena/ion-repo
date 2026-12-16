"""Ban `stack-versions`: one version per component of the stack, the same everywhere it is declared.

The reference is a table in `docs/versions.md` (`| Component | Version | … |`). The check reads
the version of each component in the files that declare it (Containerfiles, compose files, CI
workflows, `.nvmrc`, `.python-version`, `engines` of `package.json`), then fails when two sources
disagree or when one disagrees with the table. A component no file declares is not required in
the table; a declared one must be in it. The table keeps the major version (major.minor for
Python): a minor bump of an image passes without touching it, a major one asks for the table.

Parameters: `doc` (path of the table, default `docs/versions.md`).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ion_repo.charter.repo import Params, Repo, failure

DEFAULT_DOC = "docs/versions.md"
# Files that can declare a version (git pathspecs: `*` crosses `/`).
SOURCE_FILES = [
    "*Containerfile*",
    "*Dockerfile*",
    "*compose*.yml",
    "*compose*.yaml",
    ".github/workflows/*.yml",
    ".github/workflows/*.yaml",
    "*package.json",
    "*.nvmrc",
    "*.python-version",
]
DOC_ROW = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", re.MULTILINE)
IMAGE_PREFIX = r"(?:^\s*FROM\s+(?:--\S+\s+)?|\bimage:\s*[\"']?)[^\s\"']*?(?<![\w-])"


@dataclass(frozen=True)
class Source:
    """Where a component's version is written: the files (by name) and the pattern whose groups,
    joined by a dot, are the version."""

    applies_to: Callable[[str], bool]
    pattern: re.Pattern[str]


def _is(*names: str) -> Callable[[str], bool]:
    return lambda name: name in names


def _container_or_ci(name: str) -> bool:
    return bool(re.search(r"containerfile|dockerfile|compose.*\.ya?ml$|\.ya?ml$", name, re.I))


def _image(image: str, *, minor: bool = False, separator: str = ":") -> Source:
    version = r"(\d+)\.(\d+)" if minor else r"(\d+)"
    pattern = re.compile(IMAGE_PREFIX + image + separator + version, re.MULTILINE)
    return Source(_container_or_ci, pattern)


COMPONENTS: dict[str, list[Source]] = {
    "PostgreSQL": [_image("postgres")],
    "Redis": [_image("redis")],
    "Python": [
        _image("python", minor=True, separator=":?"),
        Source(_is(".python-version"), re.compile(r"^(\d+)\.(\d+)", re.MULTILINE)),
        Source(_container_or_ci, re.compile(r"\bpython-version:\s*[\"']?(\d+)\.(\d+)")),
    ],
    "Node.js": [
        _image("node"),
        Source(_is(".nvmrc"), re.compile(r"^v?(\d+)", re.MULTILINE)),
        Source(_is("package.json"), re.compile(r'"node":\s*"[^\d"]*(\d+)')),
        Source(_container_or_ci, re.compile(r"\bnode-version:\s*[\"']?v?(\d+)")),
    ],
}


def documented(repo: Repo, doc: str) -> dict[str, str] | None:
    """Component (lowercase) → version of the table, or None when the file is missing."""
    path = repo.root / doc
    if not path.is_file():
        return None
    rows = DOC_ROW.findall(path.read_text("utf-8"))
    return {name.lower(): version.strip("` ") for name, version in rows}


def declared(repo: Repo, component: str) -> dict[str, set[str]]:
    """Versions of a component by file, for the files that declare it."""
    found: dict[str, set[str]] = {}
    for path in repo.tracked(SOURCE_FILES, excluded=False):
        text = _read(path)
        for source in COMPONENTS[component]:
            if not source.applies_to(path.name):
                continue
            versions = {".".join(match.groups()) for match in source.pattern.finditer(text)}
            if versions:
                found.setdefault(repo.rel(path), set()).update(versions)
    return found


def _read(path: Path) -> str:
    try:
        return path.read_text("utf-8")
    except UnicodeDecodeError, OSError:
        return ""


def _problems(repo: Repo, doc: str) -> list[str]:
    table = documented(repo, doc)
    problems = []
    for component in COMPONENTS:
        found = declared(repo, component)
        if not found:
            continue
        versions = set().union(*found.values())
        if len(versions) > 1:
            detail = " ; ".join(f"{path}: {', '.join(sorted(v))}" for path, v in found.items())
            problems.append(f"{component}: different versions across sources ({detail})")
        elif table is None:
            problems.append(f"{component}: {doc} is missing (it holds the reference table)")
        elif component.lower() not in table:
            problems.append(f"{component}: not in the table of {doc}")
        elif table[component.lower()] not in versions:
            said = table[component.lower()]
            problems.append(f"{component}: {doc} says {said}, sources say {versions.pop()}")
    return problems


def stack_versions(repo: Repo, params: Params) -> list[str]:
    """One version per component, equal in every source and in `docs/versions.md`."""
    problems = _problems(repo, params.get("doc", DEFAULT_DOC))
    if not problems:
        return []
    message = params.get(
        "message",
        "stack versions drift: raise a version in all its sources and in the table, one commit",
    )
    return [failure(params.get("id", "VERSIONS"), message, problems)]
