"""`ion repo set`: shows or changes a repo's settings (team, frameworks, podman…).

The repo is rendered again with the new answers, without overwriting local changes: a removed
framework takes its files away, an added framework brings its own, then the lock files, the
dependencies and the list of unverified rules follow.
"""

import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path

import yaml  # fourni par copier
from ion_score import ui

from ion_repo import migrations, pieces, renames
from ion_repo.agents import parse_agents
from ion_repo.check import check_project
from ion_repo.deps import lock_dependencies, sync_dependencies
from ion_repo.frozen import frozen_files
from ion_repo.moved_dirs import default_plugin_name
from ion_repo.rules import write_unverified_rules
from ion_repo.shell import KilnError, require_tools, step
from ion_repo.stack import (
    BACKEND_DIR,
    BUILD_ARTIFACTS,
    FRONTEND_DIR,
    Stack,
    kept_of,
    load_stack,
    read_answers,
)
from ion_repo.statusline import apply_statusline_settings
from ion_repo.tickets import rename_prefix
from ion_repo.update import (
    _template_source,
    apply_template,
    check_working_branch,
    conflicted_files,
    report_changes,
)

SETTABLE_KEYS = (
    "size",
    "name",
    "title",
    "description",
    "language",
    "language_comments",
    "language_commits",
    "language_docs",
    "language_tickets",
    "language_ui",
    "owner",
    "team",
    "project_type",
    "backend",
    "frontend",
    "backend_dir",
    "frontend_dir",
    "podman",
    "claude_plugin",
    "plugin_name",
    "plugin_root",
    "pypi_name",
    "pypi_publish",
    "license",
    "java_package",
    "timezone",
    "worker",
    "agents",
    "payments",
    "booking",
    "serena",
    "compact_window",
    "stop_check",
    "deploy",
    "vps_host",
    "api_domain",
    "vps_port",
    "vps_db_port",
    "site_url",
    "deploy_branch",
    "production",
    "frontend_deploy",
    "north_star",
    "statusline_ci",
    "ci_runner",
    "linux_sidecar_bin",
    "desktop_macos",
    "update_bot",
    "prod_health_url",
    "large_files",
    "protected_branches",
)
FLEET_FIXED_KEYS = frozenset({"backend", "frontend", "frontend_dir", "deploy"})
LIST_KEYS = frozenset({"team", "agents", "large_files", "protected_branches"})
# The demo of a new project's front (a backend health badge, its typed client): it leans on the
# template's constants and generated API types, which a front already built has replaced.
STARTER_FILES = (
    "app/components/HealthStatus.vue",
    "app/composables/useHealth.ts",
    "app/composables/useApi.ts",
    "components/HealthStatus.tsx",
)
# A language set per use turns the per-use questions on (`language_custom`).
PER_USE_LANGUAGES = frozenset(key for key in SETTABLE_KEYS if key.startswith("language_"))


def show_settings(root: Path) -> None:
    answers = read_answers(root)
    width = max(len(key) for key in SETTABLE_KEYS)
    for key in SETTABLE_KEYS:
        if key in answers:
            print(f"{ui.paint(f'{key:<{width}}', ui.STONE)}  {answers[key]}")
    for key, value in pieces.piece_answers(root, _template_source(root)):
        print(f"{ui.paint(f'{key:<{width}}', ui.STONE)}  {value}")
    print()
    ui.note("Change: ion repo set key=value [<tool>.<question>=value…], on a branch, clean tree.")


def split_assignments(assignments: list[str]) -> tuple[list[str], list[str]]:
    """Separate ion-repo's own `key=value` from `<tool>.<question>=value`."""
    template: list[str] = []
    piece: list[str] = []
    for assignment in assignments:
        key, _, _ = assignment.partition("=")
        (piece if "." in key else template).append(assignment)
    return template, piece


def parse_piece_assignments(assignments: list[str]) -> dict[str, dict[str, object]]:
    """`<tool>.<question>=<value>` grouped by tool, values read as YAML."""
    parsed: dict[str, dict[str, object]] = {}
    for assignment in assignments:
        key, separator, raw_value = assignment.partition("=")
        tool, dot, question = key.partition(".")
        if not separator or not dot or not tool or not question:
            raise KilnError(f'"{assignment}": expected <tool>.<question>=value')
        parsed.setdefault(tool, {})[question] = _scalar(raw_value)
    return parsed


def parse_assignments(assignments: list[str]) -> dict[str, object]:
    """`key=value` read as YAML (`true`, `[a, b]`); a list (team, large files) can be written
    `a,b`."""
    parsed: dict[str, object] = {}
    for assignment in assignments:
        old_key, separator, raw_value = assignment.partition("=")
        key = renames.ANSWER_KEYS.get(old_key, old_key)  # names before kiln 0.4.0 still work
        if not separator or key not in SETTABLE_KEYS:
            raise KilnError(f'"{assignment}": expected key=value, keys: {", ".join(SETTABLE_KEYS)}')
        if key in LIST_KEYS and not raw_value.startswith("["):
            parsed[key] = [entry.strip() for entry in raw_value.split(",") if entry.strip()]
        else:
            parsed[key] = _scalar(raw_value)
        if key == "agents":
            listed = parsed[key]
            parsed[key] = list(
                parse_agents([str(name) for name in listed] if isinstance(listed, list) else [])
            )
        if key in PER_USE_LANGUAGES:
            parsed["language_custom"] = True
    return renames.answers(parsed)


def _scalar(raw_value: str) -> object:
    """`true`, `12` or a word read as YAML; a sentence such as `a : b` stays the text typed."""
    if not raw_value:
        return ""
    value = yaml.safe_load(raw_value)
    return value if isinstance(value, (str, bool, int, float, list)) else raw_value


def apply_settings(root: Path, assignments: list[str]) -> None:
    template_assignments, piece_assignments = split_assignments(assignments)
    changes = parse_assignments(template_assignments) if template_assignments else {}
    piece_changes = parse_piece_assignments(piece_assignments) if piece_assignments else {}
    require_tools("git", "uv") if changes else require_tools("git")
    check_working_branch(root, "chore/ion-repo-set")
    if changes:
        step("Settings: " + ", ".join(f"{key}={value}" for key, value in changes.items()))
        previous_stack = load_stack(root)
        if previous_stack.is_fleet and (fixed := sorted(FLEET_FIXED_KEYS & changes.keys())):
            raise KilnError(f"a fleet's stack does not change: {', '.join(fixed)}")
        require_plugin_moved(root, changes)
        if "agents" in changes and migrations.is_legacy(migrations.raw_answers(root)):
            raise KilnError("a repo of kiln 0.3: ion repo update first, then its agents")
        previous_name = str(read_answers(root).get("name", ""))
        apply_template(root, follow_plugin_name(read_answers(root), changes))
        new_name = changes.get("name")
        if isinstance(new_name, str) and previous_name and new_name != previous_name:
            moved = rename_prefix(root, previous_name, new_name)
            ui.note(f"{moved} ticket IDs moved from {previous_name}#T-NN to {new_name}#T-NN.")
        stack = load_stack(root)
        remove_replaced_artifacts(root, previous_stack, stack)
        remove_starter_files(root, previous_stack, stack, tracked=_tracked_files(root))
        stop_on_conflicts(root)
        apply_statusline_settings(root)
        if stack.pnpm_dir is not None:
            require_tools("pnpm")
        lock_dependencies(root, stack)
        sync_dependencies(root, stack)
        write_unverified_rules(root, stack)
    if piece_changes:
        step(
            "Piece settings: "
            + ", ".join(
                f"{tool}.{key}={value}"
                for tool, values in piece_changes.items()
                for key, value in values.items()
            )
        )
        pieces.set_piece_answers(
            root,
            _template_source(root),
            piece_changes,
            spared=[*frozen_files(root), *kept_of(root)],
        )
    report_changes(root)
    check_project(root)


def require_plugin_moved(root: Path, changes: Mapping[str, object]) -> None:
    """`plugin_root=true` points the catalog at the root: the plugin's files must be there first,
    or Claude Code would install an empty plugin."""
    if changes.get("plugin_root") is not True:
        return
    folder = Path("plugins") / str(read_answers(root).get("plugin_name", ""))
    moved = (".claude-plugin/plugin.json", "skills")
    left = [name for name in moved if (root / folder / name).exists()]
    if left:
        raise KilnError(
            f"move the plugin to the root first (git mv, then commit): "
            f"{', '.join(f'{folder}/{name}' for name in left)}"
        )


def follow_plugin_name(
    answers: Mapping[str, object], changes: dict[str, object]
) -> dict[str, object]:
    """A new `name` brings its plugin along, unless the plugin was named apart from the project."""
    new_name = changes.get("name")
    plugin = answers.get("plugin_name")
    if not isinstance(new_name, str) or "plugin_name" in changes or not plugin:
        return changes
    if plugin != default_plugin_name(str(answers.get("name", ""))):
        return changes
    return {**changes, "plugin_name": default_plugin_name(new_name)}


def _tracked_files(root: Path) -> set[str]:
    listed = subprocess.run(
        ["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True
    )
    return set(listed.stdout.splitlines())


def remove_starter_files(root: Path, previous: Stack, current: Stack, *, tracked: set[str]) -> None:
    """The front's demo brought by a new backend, removed when the front already existed: it
    would not type-check against the project's own constants and API types."""
    if current.backend == previous.backend or previous.frontend in ("", "none"):
        return
    if current.frontend != previous.frontend:
        return
    for name in STARTER_FILES:
        relative = f"{FRONTEND_DIR}/{name}"
        path = root / relative
        if path.is_file() and relative not in tracked:
            path.unlink()
            print(f"Removed: {relative} (demo of a new front; this one already has its pages)")


def stop_on_conflicts(root: Path) -> None:
    """Locks and installs read package.json and pyproject.toml: never with conflict markers."""
    conflicted = conflicted_files(root)
    if conflicted:
        raise KilnError(
            "settings applied, conflicts left to resolve by hand: "
            + ", ".join(conflicted)
            + ". Resolve them, commit, then run the same `ion repo set` again"
            " to lock, install and check."
        )


def remove_replaced_artifacts(root: Path, previous: Stack, current: Stack) -> None:
    """Build outputs of a replaced framework (`.nuxt`, `node_modules`, `.venv`…), which would
    get in the way of the new one's tools; never data nor `.env`."""
    replaced = [
        (BACKEND_DIR, previous.backend) if previous.backend != current.backend else None,
        (FRONTEND_DIR, previous.frontend) if previous.frontend != current.frontend else None,
    ]
    for directory, framework in filter(None, replaced):
        for artifact in BUILD_ARTIFACTS.get(framework, ()):
            path = root / directory / artifact
            if path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()
            else:
                continue
            print(f"Removed: {directory}/{artifact} ({framework})")
