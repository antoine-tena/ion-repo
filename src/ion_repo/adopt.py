"""`ion repo adopt`: brings under ion-repo a repo it did not generate, to the level of `ion repo
new`.

The template is rendered with the answers ion-repo infers from the repo (its stack, from the marker
files of `backend/` and `frontend/`, or of the root, where `backend_dir` or `frontend_dir`
records it; its size; its owner, from the `origin` remote), and every
file the repo does not have yet is laid: `CLAUDE.md`, `.claude/rules/ion-repo/`, the size's
`charter.toml`, the pre-commit hooks, the CI calling ion-repo's workflows, `docs/backlog/`… Nothing
the repo already has is overwritten: those files, and the stack's code folders (`backend/`,
`frontend/`, the repo's own code), are recorded under `kept` in `.copier-answers.yml`, which
`ion repo update` never writes either. The `.gitignore` gets the template's missing lines.

From then on the repo is served like a generated one: `ion repo update` replays the template on it.
A repo adopted before kiln 0.4.6 (a charter, no answers) is completed by `ion repo adopt` again. The
debt the charter finds at adoption is shown: to pay off, or its rule to remove.
"""

import re
import shutil
import tempfile
from collections.abc import Sequence
from pathlib import Path

from ion_score import ui

from ion_repo import adopted, engine
from ion_repo.agents import CLAUDE_ALONE, agents_found, parse_agents
from ion_repo.charter.config import LEGACY_CHARTER_FILE
from ion_repo.config import load_config
from ion_repo.dev.processes import node_manager
from ion_repo.instructions import AGENTS_FILE
from ion_repo.migrations import ci_runner_for
from ion_repo.new import user_defaults
from ion_repo.rules import write_unverified_rules
from ion_repo.shell import KilnError, capture, require_clean_tree, require_tools, run_status, step
from ion_repo.stack import (
    ANSWERS_FILE,
    BACKEND_DIR,
    BACKEND_MARKERS,
    FRONTEND_DIR,
    FRONTEND_MARKERS,
    NO_FRAMEWORK,
    PODMAN_MARKERS,
    PYTHON_BACKENDS,
    ROOT_DIR,
    VITE_REACT,
    Stack,
    detect_stack,
    uses_react,
)
from ion_repo.statusline import apply_statusline_settings
from ion_repo.template import template_revision, template_source
from ion_repo.update import leave_protected_branch
from ion_repo.versions import follows_candidates

BACKLOG_DIR = Path("docs") / "backlog"
DEFAULT_SIZE = "small"
GITIGNORE = ".gitignore"
COMPOSE_FILE = "compose.yaml"
# The project type only preselects the stack: the one that fits what was found.
PROJECT_TYPES = {"django": "app", "fastapi": "api", "data": "analysis", "cli": "cli"}
FRONT_PROJECT_TYPES = {
    "astro": "site",
    "streamlit": "dashboard",
    "dash": "dashboard",
    "tauri": "desktop",
}
_GITHUB_REMOTE = re.compile(r"github\.com[:/]([^/]+)/")


def adopt_project(
    root: Path,
    *,
    size: str = DEFAULT_SIZE,
    template: str | None = None,
    agents: Sequence[str] | None = None,
) -> None:
    """`agents`: those said on the command line, otherwise the machine's and those the repo is
    already set up for."""
    require_tools("git", "uv")
    check_adoptable(root)
    # The repo's own workflows only: the template's quote the release they come from.
    _quote_released_workflows(root)
    stack = detect_stack(root)
    _say_stack(root, stack)
    step("Template: what ion repo new would have written")
    source = template_source(template)
    answers = adoption_answers(root, size, stack)
    laid_for = adopted_agents(root) if agents is None else parse_agents(agents)
    if laid_for != CLAUDE_ALONE:
        answers["agents"] = list(laid_for)
    with tempfile.TemporaryDirectory() as tmp:
        rendered = Path(tmp) / "rendered"
        _render(source, rendered, answers)
        kept = kept_paths(root, rendered, stack)
        if kept:
            # Rendered again, so that the answers file records what the repo keeps.
            shutil.rmtree(rendered)
            _render(source, rendered, {**answers, "kept": kept})
        added = _lay(root, rendered, kept)
        if GITIGNORE in kept and (rendered / GITIGNORE).is_file():
            _merge_gitignore(root, (rendered / GITIGNORE).read_text(encoding="utf-8"))
    write_unverified_rules(root, stack)
    apply_statusline_settings(root)
    _report(added, kept)
    if AGENTS_FILE in kept:
        ui.note(
            f"{AGENTS_FILE} is yours: add to it that the rules are in .claude/rules/, "
            "project.md and charter.md first, the others by the paths at their head"
        )
    if _remote_owner(root):
        ui.note("already on GitHub: ion repo publish makes develop and protects main and develop")
    step("Debt found by the charter")
    if shutil.which("charter") is None or run_status(["charter"], root, live=True) == 0:
        ui.note("No deviation.")
    else:
        ui.note("Deviations above: fix them, or remove their rule from charter.toml.")
    ui.note("Review, commit, then merge (skill /repo:merge); ion repo update keeps it current.")


def check_adoptable(root: Path) -> None:
    if (root / ANSWERS_FILE).exists():
        raise KilnError(
            "repo generated by ion-repo: nothing to adopt (ion repo update keeps it current)"
        )
    if (root / LEGACY_CHARTER_FILE).exists():
        raise KilnError(
            f"{LEGACY_CHARTER_FILE}: adopted under kiln 0.3, ion repo update first moves its names"
        )
    require_clean_tree(root)
    leave_protected_branch(root, "chore/ion-repo-adopt")


def adoption_answers(root: Path, size: str, stack: Stack) -> dict[str, object]:
    """What `ion repo new` would have been told for this repo."""
    project_type = PROJECT_TYPES.get(stack.backend) or FRONT_PROJECT_TYPES.get(stack.frontend)
    answers: dict[str, object] = {
        "name": project_name(root),
        "size": size,
        "backend": stack.backend,
        "frontend": stack.frontend,
        "project_type": project_type or "app",
        "podman": stack.has_podman,
        "ci_runner": ci_runner_for(root),
        # Not empty, so that a repo without a stack is accepted; the real list comes after.
        "kept": [ANSWERS_FILE],
    }
    # Code at the root (a Vite app, a `manage.py` there): the template's paths follow it.
    if stack.backend_dir != BACKEND_DIR:
        answers["backend_dir"] = stack.backend_dir
    if stack.frontend_dir != FRONTEND_DIR:
        answers["frontend_dir"] = stack.frontend_dir
    if owner := _remote_owner(root):
        answers["owner"] = owner
    if stack.frontend != NO_FRAMEWORK and node_manager(root / stack.frontend_dir) == "npm":
        answers["node_manager"] = "npm"
    return answers


def adopted_agents(root: Path) -> tuple[str, ...]:
    """The person's agents and those the repo already has files for: an `AGENTS.md` beside a full
    `CLAUDE.md` would no longer be read by Claude Code."""
    chosen = load_config().agents
    found = agents_found(root)
    return parse_agents([*(CLAUDE_ALONE if chosen is None else chosen), *found])


def kept_paths(root: Path, rendered: Path, stack: Stack) -> list[str]:
    """What the repo keeps as its own: the files of the template it already has, its code
    folders (the template's `backend/` or `frontend/` too when its code lives at the root: the
    template's sample code is never laid beside the repo's), and the template's compose file
    when it has its own."""
    folders = [
        directory
        for directory, name in ((BACKEND_DIR, stack.backend), (FRONTEND_DIR, stack.frontend))
        if name != NO_FRAMEWORK or (root / directory).exists()
    ]
    files = [
        path.relative_to(rendered).as_posix()
        for path in sorted(rendered.rglob("*"))
        if path.is_file() and (root / path.relative_to(rendered)).exists()
    ]
    files = [name for name in files if not name.startswith(tuple(f"{d}/" for d in folders))]
    own_compose = any((root / marker).exists() for marker in PODMAN_MARKERS)
    compose = [COMPOSE_FILE] if own_compose and (rendered / COMPOSE_FILE).exists() else []
    return sorted({*folders, *files, *compose} - {ANSWERS_FILE})


def project_name(root: Path) -> str:
    """Short name in the template's format (lowercase, digits, dashes), from the folder of the
    main tree: a worktree's folder is named after its branch."""
    try:
        common = capture(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], root)
        folder = Path(common).parent.name
    except KilnError, OSError:  # not a git repo, or no such folder yet
        folder = root.name
    name = re.sub(r"[^a-z0-9]+", "-", folder.lower()).strip("-")
    return name if re.match(r"[a-z]", name) else f"projet-{name}".rstrip("-")


def _remote_owner(root: Path) -> str | None:
    try:
        url = capture(["git", "remote", "get-url", "origin"], root)
    except KilnError:
        return None
    found = _GITHUB_REMOTE.search(url)
    return found[1] if found else None


def _say_stack(root: Path, stack: Stack) -> None:
    found = [name for name in (stack.backend, stack.frontend) if name != NO_FRAMEWORK]
    elsewhere = [
        name
        for marker, name in (*BACKEND_MARKERS, *FRONTEND_MARKERS)
        if name not in found
        and (root / marker).exists()
        and (name != VITE_REACT or uses_react(root))
        and not (name == "cli" and stack.backend in PYTHON_BACKENDS)
    ]
    if found:
        ui.note(f"stack: {' + '.join(found)}")
    for name, directory in (
        (stack.backend, stack.backend_dir),
        (stack.frontend, stack.frontend_dir),
    ):
        if directory == ROOT_DIR:
            ui.note(f"{name} at the root: ion-repo's files follow it there")
    if elsewhere:
        ui.note(
            f"{', '.join(elsewhere)} at the root too: one framework only at the root, "
            "the common part for the other"
        )
    elif not found:
        ui.note("no stack of ion-repo found: the common part only (CI, hooks, rules, charter)")


def _render(source: str, destination: Path, answers: dict[str, object]) -> None:
    engine.copy(
        source,
        destination,
        data=answers,
        user_defaults=user_defaults(should_publish=False),
        vcs_ref=template_revision(source),
        use_prereleases=follows_candidates(),
        defaults=True,
        quiet=True,
        unsafe=False,
    )


def copy_backlog(root: Path, template: str | None) -> None:
    """The template's `docs/backlog/` alone (a repo adopted under kiln 0.3, `ion repo update`)."""
    source = template_source(template)
    with tempfile.TemporaryDirectory() as tmp:
        rendered = Path(tmp) / "rendered"
        _render(
            source,
            rendered,
            {
                "name": project_name(root),
                "backend": "none",
                "frontend": "none",
                "kept": [ANSWERS_FILE],
            },
        )
        shutil.copytree(rendered / BACKLOG_DIR, root / BACKLOG_DIR)


def _lay(root: Path, rendered: Path, kept: list[str]) -> list[str]:
    """Copies what the repo does not have; returns the paths laid."""
    added = []
    kept_folders = tuple(f"{name}/" for name in kept)
    for path in sorted(rendered.rglob("*")):
        name = path.relative_to(rendered).as_posix()
        if not path.is_file() or name in kept or name.startswith(kept_folders):
            continue
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        added.append(name)
    return added


def _merge_gitignore(root: Path, template_text: str) -> None:
    """The template's `.gitignore` lines the repo's lacks, appended under a heading."""
    own = root / GITIGNORE
    present = set(own.read_text(encoding="utf-8").splitlines())
    missing = [
        line
        for line in template_text.splitlines()
        if line.strip() and not line.startswith("#") and line not in present
    ]
    if missing:
        text = own.read_text(encoding="utf-8").rstrip("\n")
        own.write_text(f"{text}\n\n# ion-repo\n" + "\n".join(missing) + "\n", encoding="utf-8")
        ui.note(f"{GITIGNORE}: {len(missing)} line(s) of the template added")


def _report(added: list[str], kept: list[str]) -> None:
    ui.success(f"{len(added)} file(s) laid")
    if kept:
        ui.note(f"kept as the repo's own (never written by ion-repo): {', '.join(kept)}")


def _quote_released_workflows(root: Path) -> None:
    """kiln's workflows already quoted by the repo move to the last public release, never
    `@develop`; offline, they are left for `ion repo update`."""
    if not adopted.quoted_refs(root):
        return
    step("kiln's workflows at the last public release")
    try:
        changed = adopted.move_to_release(root)
    except KilnError as error:
        ui.note(f"left as they are ({error}); ion repo update moves them later")
        return
    if changed:
        ui.note(f"moved: {', '.join(changed)}")
