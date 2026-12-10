"""The ban of a repo that is a Claude Code plugin without code: what Claude Code would not load.

File by file, so that `charter file` (edit hook, pre-commit, `ion repo check` on a branch) judges
the changed ones; the full check judges them all.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ion_repo.charter.repo import Params, Repo, failure

CATALOG_PATH = ".claude-plugin/marketplace.json"
MANIFEST_PATH = ".claude-plugin/plugin.json"
SKILL_FILE = "SKILL.md"
PLUGIN_FILE_PATTERNS = (
    CATALOG_PATH,
    f"plugins/*/{MANIFEST_PATH}",
    f"plugins/*/{SKILL_FILE}",
    # A repo that is its own plugin holds them at its root.
    MANIFEST_PATH,
    f"skills/*/{SKILL_FILE}",
)
FRONT_MATTER_PATTERN = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
# A key and its value, on its line or on the indented lines below (YAML's block scalars).
FIELD_PATTERN = re.compile(r"^([\w-]+):(.*(?:\n[ \t]+.*)*)", re.MULTILINE)


def claude_plugin(repo: Repo, params: Params) -> list[str]:
    """The catalog, the manifests it lists and each skill's front matter load in Claude Code."""
    culprits = []
    for path in repo.tracked(list(PLUGIN_FILE_PATTERNS)):
        if path.name == SKILL_FILE:
            problems = _skill_problems(path)
        else:
            problems = _json_problems(repo.root, path)
        culprits += [f"{repo.rel(path)}  {problem}" for problem in problems]
    message = params.get("message", "Claude Code would not load the plugin")
    return [failure(params.get("id", "PLUGIN-LOADS"), message, culprits)] if culprits else []


def _read_object(path: Path) -> dict[str, object] | None:
    try:
        content = json.loads(path.read_text("utf-8"))
    except OSError, ValueError:
        return None
    return content if isinstance(content, dict) else None


def _json_problems(root: Path, path: Path) -> list[str]:
    content = _read_object(path)
    if content is None:
        return ["not a JSON object"]
    if not content.get("name"):
        return ["no name"]
    if path.relative_to(root).as_posix() != CATALOG_PATH:
        return []
    plugins = content.get("plugins")
    if not isinstance(plugins, list) or not all(isinstance(entry, dict) for entry in plugins):
        return ["no list of plugins"]
    return [problem for entry in plugins if (problem := _listed_problem(root, entry))]


def _listed_problem(root: Path, entry: dict[str, object]) -> str | None:
    """A plugin the catalog takes from this repo has its manifest, under the same name."""
    source = entry.get("source")
    # Another source (GitHub, a URL) is not this repo's to check.
    if not isinstance(source, str):
        return None
    manifest = _read_object(root / source / MANIFEST_PATH)
    if manifest is None or manifest.get("name") != entry.get("name"):
        return f"{entry.get('name')}: no manifest of that name in {source}"
    return None


def _skill_problems(path: Path) -> list[str]:
    # A SKILL.md outside `skills/<name>/` is an asset, not a skill.
    if path.parent.parent.name != "skills":
        return []
    front_matter = FRONT_MATTER_PATTERN.match(path.read_text("utf-8"))
    if front_matter is None:
        return ["no front matter"]
    fields = {key: value.strip() for key, value in FIELD_PATTERN.findall(front_matter[1])}
    problems = []
    if fields.get("name", "").strip("\"'") != path.parent.name:
        problems.append(f"its name is not its folder's, {path.parent.name}")
    if not fields.get("description"):
        problems.append("no description")
    return problems
