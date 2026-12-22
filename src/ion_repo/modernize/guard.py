"""The scope guard: a modernize commit keeps to its rule's places and their tests (ion-repo#T-204,
O11), flagged before it merges otherwise.

Judged commit by commit, against the places the rule had just before it (those of the branch's
start for a commit that follows the fix). A modernize commit cites
a rule of the Ion standard in its message (a hyphenated ID), or sits on a `chore/modernize-<rule>`
branch. Besides its places
it may touch their tests, add files next to them (a helper taken out, a new test), refresh the
lockfile of a manifest, close its backlog ticket and record a waiver. A flag is not a fault: a
caller may have to change with the fix, the person or Claude says why, or takes it out.
"""

import ast
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from ion_score import detectors, ui
from ion_score.score import Finding

from ion_repo import palette
from ion_repo.check import branch_base
from ion_repo.modernize import standard
from ion_repo.renames import rule_id

BRANCH_PREFIX = "chore/modernize-"
# Hyphenated IDs only: "README" in a message is a file, not the rule (the branch names those).
RULE_TOKEN = re.compile(r"\b[A-Z][A-Z0-9]*(?:[-+][A-Z0-9]+)+\b")
WAIVER_FILES = frozenset({"waivers.toml", "kiln-waivers.toml"})
TICKETS = "docs/backlog/"
LOCKFILES = {
    "pyproject.toml": {"uv.lock"},
    "package.json": {"pnpm-lock.yaml", "package-lock.json", "yarn.lock", "bun.lock"},
}
TEST_DIRS = frozenset({"tests", "test", "__tests__"})
JS_TEST = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")
JS_IMPORT = re.compile(r"""(?:from|import\s*\(?)\s*['"]([^'"]+)['"]""")


@dataclass(frozen=True)
class CommitScope:
    commit: str
    subject: str
    rules: tuple[str, ...]
    flagged: tuple[str, ...] = ()
    unjudged: str = ""  # why its scope could not be judged


def rule_of_branch(branch: str) -> str | None:
    if not branch.startswith(BRANCH_PREFIX):
        return None
    name = rule_id(branch.removeprefix(BRANCH_PREFIX).upper())
    return name if name in standard.rules_by_id() else None


def review(
    root: Path, base: str | None = None, rule: str | None = None, ref: str = "HEAD"
) -> list[CommitScope]:
    """The modernize commits of `base..ref`, each with what it touched out of scope."""
    base = base or branch_base(root)
    rules = standard.rules_by_id()
    forced = standard.known_rule(rule).id if rule else None
    branch_rule = rule_of_branch(standard.git(root, "branch", "--show-current"))
    scopes = []
    for commit in standard.git(
        root, "rev-list", "--reverse", "--no-merges", f"{base}..{ref}"
    ).split():
        message = standard.git(root, "log", "-1", "--format=%B", commit)
        cited = tuple(
            dict.fromkeys(
                name for token in RULE_TOKEN.findall(message) if (name := rule_id(token)) in rules
            )
        )
        names = (forced,) if forced else cited or ((branch_rule,) if branch_rule else ())
        if not names:
            continue
        subject = message.splitlines()[0]
        scopes.append(_scope(root, base, commit, subject, names))
    return scopes


def _findings(root: Path, ref: str, names: tuple[str, ...]) -> list[Finding]:
    """Those of `names` that named a place at `ref`."""
    report = standard.score_at(root, ref, [standard.rules_by_id()[name] for name in names])
    found = (standard.finding_of(report, name) for name in names)
    return [finding for finding in found if finding and finding.locations]


def _scope(root: Path, base: str, commit: str, subject: str, names: tuple[str, ...]) -> CommitScope:
    listing = standard.git(
        root, "diff-tree", "--no-commit-id", "--name-status", "--no-renames", "-r", "-z", commit
    ).split("\0")
    changes = dict(zip(listing[1::2], listing[::2], strict=False))
    # A commit after the fix (a clean-up) finds no gap before it: the branch's places still hold.
    findings = _findings(root, f"{commit}^", names) or _findings(root, base, names)
    places = {place for found in findings for location in found.locations
              if (place := place_path(location))}  # fmt: skip
    if not places:
        return CommitScope(commit, subject, names, unjudged="the rule named no place before it")
    if any(len(found.locations) >= detectors.MAX_LOCATIONS for found in findings):
        return CommitScope(
            commit, subject, names, unjudged="more places than the standard lists: read it whole"
        )
    with standard.checked_out(root, commit) as after:
        flagged = tuple(
            path
            for path, status in changes.items()
            if not _in_scope(path, status == "A", places, after)
        )
    return CommitScope(commit, subject, names, flagged)


def place_path(location: str) -> str:
    """The file of a roadmap location, `path`, `path:line` or followed by a remark."""
    head = location.split(" (", 1)[0].strip()
    return re.sub(r"(:\d+)+$", "", head).rstrip("/")


def _in_scope(path: str, added: bool, places: set[str], tree: Path) -> bool:
    file = PurePosixPath(path)
    if path in places or file.name in WAIVER_FILES or path.startswith(TICKETS):
        return True
    for place in map(PurePosixPath, places):
        if path.startswith(f"{place}/"):
            return True
        if file.parent == place.parent and file.name in LOCKFILES.get(place.name, ()):
            return True
        # At the root, "next to" stops at the root: everything else is below it.
        below = place.parent != PurePosixPath(".") and place.parent in file.parents
        if added and (file.parent == place.parent or below):
            return True
    return _is_test_of(path, places, tree)


def _is_test_of(path: str, places: set[str], tree: Path) -> bool:
    file = PurePosixPath(path)
    name = file.name
    in_tests = bool(TEST_DIRS.intersection(file.parts[:-1]))
    python = file.suffix == ".py" and (name.startswith("test_") or name.endswith("_test.py"))
    if not (python or JS_TEST.search(name) or in_tests):
        return False
    if name == "conftest.py":
        return True
    stem = JS_TEST.sub("", name).removesuffix(".py").removeprefix("test_").removesuffix("_test")
    stems = {PurePosixPath(place).stem for place in places}
    if stem in stems:
        return True
    try:
        source = (tree / path).read_text(encoding="utf-8")
    except OSError, UnicodeDecodeError:
        return False
    if file.suffix == ".py":
        return _imports_a_place(source, places)
    return any(PurePosixPath(target).stem in stems for target in JS_IMPORT.findall(source))


def _imports_a_place(source: str, places: set[str]) -> bool:
    modules: set[str] = set()
    for place in map(PurePosixPath, places):
        if place.suffix != ".py":
            continue
        parts = [part for part in place.with_suffix("").parts if part != "__init__"]
        # However the sources are laid out (`src/`, `backend/`): every dotted tail of 2 or more.
        modules.update(".".join(parts[start:]) for start in range(max(len(parts) - 1, 1)))
    try:
        tree = ast.parse(source)
    except SyntaxError, ValueError:
        return False
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
            imported.update(f"{node.module}.{alias.name}" for alias in node.names)
    return bool(imported & modules)


def flagged_lines(scopes: list[CommitScope]) -> list[str]:
    return [
        f"{scope.commit[:8]} {', '.join(scope.rules)}: {path}"
        for scope in scopes
        for path in scope.flagged
    ]


def show(root: Path, base: str | None = None, rule: str | None = None) -> int:
    """Prints the verdict; returns how many files are flagged."""
    scopes = review(root, base, rule)
    if not scopes:
        ui.note("No modernize commit on this branch: nothing to guard.")
        return 0
    for scope in scopes:
        if scope.unjudged:
            ui.note(f"{scope.commit[:8]} {', '.join(scope.rules)}: not judged, {scope.unjudged}.")
    flagged = flagged_lines(scopes)
    if not flagged:
        ui.success(f"{len(scopes)} modernize commit(s), each within its places and their tests.")
        return 0
    title = f"{len(flagged)} file(s) beyond the places of their rule and their tests:"
    ui.write_line(ui.paint(title, palette.TITLE, bold=True))
    for line in flagged:
        print(f"  {line}")
    ui.note("For each: say why the fix needs it, or take it out, before merging.")
    return len(flagged)
