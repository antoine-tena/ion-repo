"""`ion repo test`: the test suites alone; `--changed`, only the tests an edit touches.

For the loop after each edit; `ion repo check --all --tests` and the release run everything.

- Python: pytest-testmon, added for the run (`uv run --with`), reruns the tests whose executed
  code changed since its last run (the first run is the whole suite). Its data sits in the
  worktree's git folder, seeded from the main tree's: nothing to ignore, and a new worktree does
  not start over. Where testmon cannot load (offline, not yet downloaded), the tests of the
  packages the branch changed (`check_scope`, as `ion repo check --tests`).
- Vitest: `vitest related` on the files the branch changed, the whole suite when its
  configuration, dependencies or a deleted file say a related list would miss some.
- Maven and Cargo: not narrowed, run when the branch touches their folder.

A Django backend's tests get the databases of its CI job, as in `ion repo check --tests`.
"""

import json
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path, PurePosixPath

from ion_score import ui

from ion_repo.check import (
    _needs_compose_databases,
    _run_check,
    _touches,
    branch_base,
    changed_files,
)
from ion_repo.check_scope import scope_of
from ion_repo.dev.backing import start_backing_services
from ion_repo.dev.processes import (
    LOCK_MANAGERS,
    PACKAGE_FILE,
    node_manager,
    package_scripts,
    pnpm_install_command,
    through_lock_manager,
)
from ion_repo.install import ensure_env_file, pnpm_behind
from ion_repo.shell import KilnError, capture, run, step
from ion_repo.stack import CARGO_TESTS, MAVEN_CHECK, PYTHON_TESTS, Command, Stack, load_stack, named

TESTMON_PACKAGE = "pytest-testmon"
TESTMON_DATA_VARIABLE = "TESTMON_DATAFILE"
# pytest's "no test collected": with testmon or a scope, nothing was left to run.
NO_TESTS_EXIT = 5
FULL_SUITES = "ion repo check --all --tests"
# How a package manager runs a binary of the project, never downloading one.
NODE_EXEC = {
    "pnpm": ("pnpm", "exec"),
    "npm": ("npm", "exec", "--no", "--"),
    "yarn": ("yarn", "exec"),
    "bun": ("bun", "run"),
}
# A change there reaches tests no import graph tells: the whole suite.
VITEST_WIDE_NAMES = frozenset({PACKAGE_FILE, *(lock for lock, _ in LOCK_MANAGERS)})
VITEST_WIDE_PREFIXES = ("vite.config.", "vitest.", "nuxt.config.", "astro.config.", "tsconfig")


def run_tests(root: Path, *, changed_only: bool = False) -> None:
    """Runs the test suites, only what the edits touch with `changed_only`."""
    stack = load_stack(root)
    edited = edited_files(root) if changed_only else None
    commands = _python_tests(root, stack, edited)
    if commands:
        _prepare_backend(root, stack)
    commands += _other_tests(root, stack, edited)
    if not commands:
        ui.note(f"No test to run. Every suite: {FULL_SUITES}")
        return
    failed = []
    for command in commands:
        step(f"Tests: {command.label}")
        code = _run_check(root, command)
        if code and not (changed_only and _is_pytest(command) and code == NO_TESTS_EXIT):
            failed.append(command.label)
    if failed:
        raise KilnError(f"failed tests: {', '.join(failed)}")
    ui.success(
        f"The tests the edits touch pass (every suite: {FULL_SUITES})."
        if changed_only
        else "All tests pass."
    )


def edited_files(root: Path) -> list[str]:
    """Files the branch changed since the integration branch, new ones included; without one,
    since the last commit."""
    try:
        branch_base(root)
        changed = changed_files(root)
    except KilnError:
        changed = capture(["git", "diff", "--name-only", "HEAD"], root).splitlines()
    new = capture(["git", "ls-files", "--others", "--exclude-standard"], root).splitlines()
    return sorted({path for path in (*changed, *new) if path})


def _is_pytest(command: Command) -> bool:
    return command.label == f"{named(command.directory)} {PYTHON_TESTS[0]}"


def _python_tests(root: Path, stack: Stack, edited: list[str] | None) -> list[Command]:
    commands = []
    for directory in stack.python_dirs:
        label = f"{named(directory)} {PYTHON_TESTS[0]}"
        argv: tuple[str, ...] = PYTHON_TESTS[1]
        if edited is not None:
            if not _touches(edited, directory):
                ui.note(f"{label}: nothing changed there")
                continue
            narrowed = _testmon_argv(root, directory) or _scoped_argv(root, directory, edited)
            if narrowed is None:
                continue
            argv = narrowed
        commands.append(Command(label, directory, argv))
    return commands


def _testmon_argv(root: Path, directory: str) -> tuple[str, ...] | None:
    """pytest with testmon, its data set; None where testmon cannot load."""
    project = root / directory
    with_testmon = ("uv", "run", "--with", TESTMON_PACKAGE)
    probe = subprocess.run(
        [*with_testmon, "python", "-c", "import testmon"],
        cwd=project,
        capture_output=True,
        check=False,
    )
    if probe.returncode != 0:
        return None
    data = _testmon_data(root, directory)
    argv: tuple[str, ...] = ("env", f"{TESTMON_DATA_VARIABLE}={data}", *with_testmon)
    argv = (*argv, "pytest", "-q", "--testmon")
    pyproject = project / "pyproject.toml"
    # testmon and a coverage run cannot measure at once, and a subset never meets the floor.
    if pyproject.is_file() and "pytest-cov" in pyproject.read_text(encoding="utf-8"):
        argv = (*argv, "--no-cov")
    return argv


def _testmon_data(root: Path, directory: str) -> Path:
    """testmon's data file for `directory` in this worktree, a copy of the main tree's at first."""
    git_dir, common_dir = (
        Path(capture(["git", "rev-parse", "--path-format=absolute", option], root))
        for option in ("--git-dir", "--git-common-dir")
    )
    name = Path("ion-repo") / "testmon" / directory.replace("/", "-").replace(".", "root")
    data, seed = git_dir / name, common_dir / name
    data.parent.mkdir(parents=True, exist_ok=True)
    if not data.exists() and seed.exists():
        # SQLite's own copy: what still sits in the write-ahead log comes with it.
        with closing(sqlite3.connect(seed)) as source, closing(sqlite3.connect(data)) as target:
            source.backup(target)
    return data


def _scoped_argv(root: Path, directory: str, edited: list[str]) -> tuple[str, ...] | None:
    """Without testmon: the tests of the changed packages; None when none is reached."""
    scope = scope_of(root / directory, edited, directory)
    ui.note(f"{named(directory)} {PYTHON_TESTS[0]} without testmon: {scope.describe()}")
    if scope.is_empty:
        return None
    return (*PYTHON_TESTS[1], *scope.paths)


def _prepare_backend(root: Path, stack: Stack) -> None:
    """What a Django test run needs outside a throwaway CI job: `.env` and databases."""
    if stack.has_api and not (root / stack.backend_dir / ".env").exists():
        ensure_env_file(root / stack.backend_dir)
    if _needs_compose_databases(root):
        start_backing_services(root)


def _other_tests(root: Path, stack: Stack, edited: list[str] | None) -> list[Command]:
    commands = []
    if stack.maven_dir is not None and _touches(edited, stack.maven_dir):
        commands.append(_whole(stack.maven_dir, MAVEN_CHECK, edited))
    if stack.pnpm_dir is not None:
        commands += _front_tests(root, stack.pnpm_dir, edited)
    if stack.cargo_dir is not None and _touches(edited, stack.cargo_dir):
        commands.append(_whole(stack.cargo_dir, CARGO_TESTS, edited))
    return commands


def _whole(directory: str, check: tuple[str, tuple[str, ...]], edited: list[str] | None) -> Command:
    label = f"{named(directory)} {check[0]}"
    if edited is not None:
        ui.note(f"{label}: not narrowed, the whole suite")
    return Command(label, directory, check[1])


def _front_tests(root: Path, directory: str, edited: list[str] | None) -> list[Command]:
    folder = root / directory
    label = f"{named(directory)} test"
    if edited is not None and not _touches(edited, directory):
        ui.note(f"{label}: nothing changed there")
        return []
    is_vitest = _depends_on_vitest(folder)
    has_script = "test" in package_scripts(folder)
    if not is_vitest and not has_script:
        ui.note(f"{label}: no vitest and no `test` script, skipped")
        return []
    if pnpm_behind(folder):
        step(f"{directory}: pnpm dependencies, as the lockfile says")
        run(pnpm_install_command(folder), folder)
    if edited is not None and is_vitest:
        return [Command(label, directory, _vitest_changed(root, directory, edited))]
    if edited is not None:
        ui.note(f"{label}: not narrowed without vitest, the whole suite")
    if has_script:
        return [through_lock_manager(root, Command(label, directory, ("pnpm", "test")))]
    return [Command(label, directory, _vitest(folder, "run"))]


def _vitest_changed(root: Path, directory: str, edited: list[str]) -> tuple[str, ...]:
    prefix = "" if directory == "." else f"{directory}/"
    files = [path.removeprefix(prefix) for path in edited if path.startswith(prefix)]
    folder = root / directory
    wide = next((path for path in files if _reaches_every_spec(folder, path)), None)
    if wide is not None:
        ui.note(f"{named(directory)} test: {wide} can reach any test, the whole suite")
        return _vitest(folder, "run", "--passWithNoTests")
    return _vitest(folder, "related", "--run", "--passWithNoTests", *files)


def _reaches_every_spec(folder: Path, path: str) -> bool:
    name = PurePosixPath(path).name
    is_config = name in VITEST_WIDE_NAMES or name.startswith(VITEST_WIDE_PREFIXES)
    return is_config or not (folder / path).is_file()


def _vitest(folder: Path, *arguments: str) -> tuple[str, ...]:
    return (*NODE_EXEC[node_manager(folder)], "vitest", *arguments)


def _depends_on_vitest(folder: Path) -> bool:
    try:
        package = json.loads((folder / PACKAGE_FILE).read_text(encoding="utf-8"))
    except OSError, ValueError:
        return False
    return any("vitest" in (package.get(key) or {}) for key in ("dependencies", "devDependencies"))
