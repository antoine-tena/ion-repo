"""`ion repo ci` : lecture du ci.yml, plans des jobs, exécution et verdict en note git."""

import json
import os
import shutil
import subprocess
import threading
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
import yaml

from ion_repo.ci import cache, execution, runner
from ion_repo.ci.execution import Workspace, run_job
from ion_repo.ci.jobs import BACK_LANE, DEFAULTS, PLANNERS, Plan, Services, Step, plan_job
from ion_repo.ci.progress import (
    Estimator,
    Progress,
    durations_file,
    format_progress_line,
    load_durations,
    read_progress_line,
    save_durations,
)
from ion_repo.ci.runner import (
    SHORT_SHA,
    _own_gaps,
    _remove_orphan_workspaces,
    show_running_status,
    show_verdict,
)
from ion_repo.ci.verdict import (
    FAILURE_LINE,
    SUCCESS_LINE,
    JobOutcome,
    Verdict,
    read_verdict,
    record_verdict,
)
from ion_repo.ci.workflow import INLINE_KIND, Job, load_jobs, parse_job

WORKFLOWS = Path(__file__).parent.parent / ".github" / "workflows"
PYTHON_WORKFLOW = ".github/workflows/python.yml@9c8373b"
PROJECT_CI = """
on: push
jobs:
  backend-quality:
    uses: antoine-tena/ion-repo/.github/workflows/django.yml@v0.3.0
    with:
      base: demo
      postgres: docker.io/library/postgres:18-alpine
      mypy: false
      env: |
        DEBUG=True
        IDEMPOTENCY_REQUIRED=True
  infra:
    uses: antoine-tena/ion-repo/.github/workflows/infra.yml@v0.3.0
  end-to-end:
    runs-on: ubuntu-latest
    services:
      mailpit:
        image: axllent/mailpit
    steps:
      - run: pnpm test:e2e
  versions:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - run: python3 scripts/ci/check_versions.py
"""


@pytest.fixture(autouse=True)
def git_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    """`git notes` exige une identité, absente des runners de CI."""
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "kiln")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "ion-repo@example.invalid")


def _git(directory: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=directory, capture_output=True, text=True, check=True
    ).stdout.strip()


def _project(tmp_path: Path) -> Path:
    workflow = tmp_path / ".github" / "workflows" / "ci.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(PROJECT_CI)
    return tmp_path


@pytest.mark.parametrize("kind", sorted(DEFAULTS))
def test_defaults_match_the_reusable_workflow(kind: str) -> None:
    workflow = yaml.safe_load((WORKFLOWS / f"{kind}.yml").read_text())
    trigger = workflow.get("on", workflow.get(True))  # PyYAML lit la clé `on` comme un booléen
    declared = (trigger["workflow_call"] or {}).get("inputs") or {}
    defaults = {name: str(spec.get("default", "")) for name, spec in declared.items()}
    defaults = {name: value.lower() if value in {"True", "False"} else value
                for name, value in defaults.items()}  # fmt: skip
    assert DEFAULTS[kind] == defaults


def test_jobs_are_sorted_into_replayed_and_skipped(tmp_path: Path) -> None:
    jobs = {job.name: job for job in load_jobs(_project(tmp_path))}
    assert jobs["backend-quality"].is_replayable
    assert jobs["backend-quality"].inputs["mypy"] == "false"
    assert jobs["infra"].is_replayable
    assert jobs["end-to-end"].reason == "services of its own"
    assert jobs["versions"].kind == INLINE_KIND
    assert jobs["versions"].commands == ("python3 scripts/ci/check_versions.py",)


def test_django_plan_keeps_the_project_inputs(tmp_path: Path) -> None:
    job = next(job for job in load_jobs(_project(tmp_path)) if job.name == "backend-quality")
    plan = plan_job(job)
    labels = [step.label for step in plan.steps]
    assert labels == [
        "ruff",
        "no missing migration",
        "migrate the empty database",
        "pytest",
        "coverage floors",
    ]
    assert plan.lane == BACK_LANE
    assert plan.env == {"DEBUG": "True", "IDEMPOTENCY_REQUIRED": "True"}
    assert plan.services is not None
    assert plan.services.postgres == "docker.io/library/postgres:18-alpine"
    assert plan.services.redis == DEFAULTS["django"]["redis"]
    # `base`, its name before kiln 0.4.0, still names the database.
    assert plan.services.database == "demo"


def test_a_python_job_is_replayed_step_for_step() -> None:
    job = parse_job("backend", {"uses": f"antoine-tena/ion-repo/{PYTHON_WORKFLOW}"})
    assert job.is_replayable
    plan = plan_job(job)
    assert [(step.label, step.directory) for step in plan.steps] == [
        ("ruff", "backend"),
        ("mypy", "backend"),
        ("pytest", "backend"),
    ]
    assert "--cov-fail-under=80" in plan.steps[-1].command
    assert plan.python_dirs == ("backend",)
    assert plan.services is None


def test_a_python_job_keeps_the_project_inputs() -> None:
    inputs = {
        "directory": "api",
        "postgres": "docker.io/library/postgres:18-alpine",
        "mypy": "false",
        "coverage-floor": "0",
        "env": "MODE=test",
    }
    plan = plan_job(Job("api", "python", inputs))
    assert [step.label for step in plan.steps] == ["ruff", "pytest"]
    assert "--cov-fail-under=0" in plan.steps[-1].command
    assert plan.env == {"MODE": "test"}
    assert plan.services is not None
    assert plan.services.postgres == inputs["postgres"]
    assert plan.services.database == "app"


def test_a_maven_project_is_audited_by_osv_scanner() -> None:
    job = Job("security", "security", {"uv": "", "pnpm": "", "maven": "backend"})
    steps = plan_job(job).steps
    assert ("OSV-Scanner (Maven)", "backend") in [(step.label, step.directory) for step in steps]
    assert "osv-scanner --recursive ." in steps[0].command


def _run_cargo_audit(tmp_path: Path, step: Step, bin_dir: Path) -> subprocess.CompletedProcess[str]:
    path = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"
    return subprocess.run(
        ["bash", "-c", step.command],
        cwd=tmp_path,
        env={**os.environ, "PATH": path},
        capture_output=True,
        text=True,
        check=False,
    )


def test_every_cargo_lock_of_the_repo_is_audited(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "Cargo.lock").write_text("")
    _git(tmp_path, "add", "-A")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    scanner = bin_dir / "osv-scanner"
    scanner.write_text('#!/bin/sh\necho "$@"\n')
    scanner.chmod(0o755)
    [step] = [
        step
        for step in plan_job(Job("security", "security", {"uv": "", "pnpm": ""})).steps
        if step.label == "OSV-Scanner (Cargo)"
    ]

    completed = _run_cargo_audit(tmp_path, step, bin_dir)

    assert completed.returncode == 0
    assert "--lockfile=backend/Cargo.lock" in completed.stdout


def test_a_repo_without_cargo_lock_needs_no_scanner(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    job = Job("security", "security", {"uv": "", "pnpm": ""})
    [step] = [step for step in plan_job(job).steps if step.label == "OSV-Scanner (Cargo)"]

    assert _run_cargo_audit(tmp_path, step, tmp_path).returncode == 0


def test_an_npm_front_is_audited_by_npm() -> None:
    job = Job("security", "security", {"uv": "", "pnpm": ".", "manager": "npm"})

    commands = [step.command for step in plan_job(job).steps]

    assert "npm audit --omit=dev --audit-level high" in commands
    assert not any(command.startswith("pnpm audit") for command in commands)


def test_workflow_names_of_before_0_4_are_still_replayed() -> None:
    old = Job("audit", "securite", {"niveau": "critical", "version-pnpm": "10"})
    contract = Job("contract", "contrat-api", {"back": "api", "generation": "pnpm gen"})

    audit_steps = plan_job(old).steps
    contract_steps = plan_job(contract).steps

    assert "pnpm audit --prod --audit-level critical" in [step.command for step in audit_steps]
    assert contract_steps[0].directory == "api"
    assert contract_steps[1].command.startswith("pnpm gen\n")


def test_a_job_stops_at_its_first_failed_step(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test")
    job = Job("demo", INLINE_KIND, commands=("true", "false", "touch reached"))
    outcome = run_job(plan_job(job), workspace)
    assert outcome == JobOutcome("demo", is_success=False, failed_step="step 1")
    assert not (tmp_path / "reached").exists()
    assert "$ false" in (tmp_path / "demo.log").read_text()


@pytest.mark.parametrize("commands", [("false", "true", "true"), ("true", "true", "true")])
def test_progress_counts_every_step_the_skipped_ones_too(
    tmp_path: Path, commands: tuple[str, ...]
) -> None:
    progress = Progress(tmp_path / "repo.progress", "0" * 40, total=4)
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test", progress=progress)
    run_job(plan_job(Job("demo", INLINE_KIND, commands=commands)), workspace)
    assert json.loads((tmp_path / "repo.progress").read_text())["done"] == 3
    progress.close()
    assert not (tmp_path / "repo.progress").exists()


def test_a_gap_in_an_own_workflow_fails_the_verdict() -> None:
    outcomes = (JobOutcome("a", is_success=True),)
    skipped = (("new", "workflow new not replayed locally yet"),)
    started_at = datetime.now().astimezone()
    assert not Verdict("0" * 40, outcomes, skipped, started_at, 1, ("new",)).is_success
    assert Verdict("0" * 40, outcomes, skipped, started_at, 1).is_success


def test_only_own_workflows_count_as_gaps() -> None:
    jobs = [Job("own", "new", reason="not yet"), Job("other", "", reason="third party")]
    jobs += [Job("left", "new", reason="not yet"), Job("fine", "python")]
    assert _own_gaps(jobs, frozenset({"left"})) == ("own",)


def test_an_informative_workflow_is_no_gap() -> None:
    jobs = [Job("sbom", "sbom", reason="not yet")]
    assert _own_gaps(jobs, frozenset()) == ()
    assert "continue-on-error: true" in (WORKFLOWS / "sbom.yml").read_text()


def test_verdict_goes_to_origin_and_comes_back(tmp_path: Path) -> None:
    origin, clone, other = tmp_path / "origin.git", tmp_path / "clone", tmp_path / "other"
    _git(tmp_path, "init", "-q", "--bare", str(origin))
    _git(tmp_path, "clone", "-q", str(origin), str(clone))
    _git(clone, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty",
         "-m", "init")  # fmt: skip
    _git(clone, "push", "-q", "origin", "HEAD")
    sha = _git(clone, "rev-parse", "HEAD")
    outcomes = (JobOutcome("charter", is_success=True),)
    verdict = Verdict(sha, outcomes, (("infra", "pas rejoué"),), datetime.now().astimezone(), 75)
    record_verdict(clone, verdict, should_push=True)
    _git(tmp_path, "clone", "-q", str(origin), str(other))
    note = read_verdict(other, sha)
    assert note is not None
    assert note.splitlines()[0] == SUCCESS_LINE
    assert "duration: 1 min 15 s" in note
    assert "not replayed: infra (pas rejoué)" in note


@pytest.mark.parametrize(
    ("gate", "reads", "first_line"),
    [
        ("green-ci.sh", '"kiln ci: success"', "kiln ci: success"),
        ("ci-verte.sh", '"kiln ci: success"', "kiln ci: success"),
        ("green-ci.sh", '"ion-repo ci: success" "kiln ci: success"', SUCCESS_LINE),
    ],
)
def test_the_note_keeps_the_name_the_repo_s_deploy_gate_reads(
    tmp_path: Path, gate: str, reads: str, first_line: str
) -> None:
    """A gate not yet brought up by `ion repo update` accepts `kiln ci: success` only: the new
    name there would refuse every deployment."""
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty",
         "-m", "init")  # fmt: skip
    script = tmp_path / "scripts" / "ops" / "lib" / gate
    script.parent.mkdir(parents=True)
    script.write_text(f"accepted=({reads})\n")
    sha = _git(tmp_path, "rev-parse", "HEAD")
    outcomes = (JobOutcome("charter", is_success=True),)
    verdict = Verdict(sha, outcomes, (), datetime.now().astimezone(), 1)
    record_verdict(tmp_path, verdict, should_push=False)
    note = read_verdict(tmp_path, sha)
    assert note is not None
    assert note.splitlines()[0] == first_line


def test_a_failed_job_makes_the_verdict_fail() -> None:
    outcomes = (JobOutcome("a", is_success=True), JobOutcome("b", False, "pytest"))
    verdict = Verdict("0" * 40, outcomes, (), datetime.now().astimezone(), 1)
    assert verdict.render().splitlines()[0] == FAILURE_LINE
    assert "b FAILED (pytest)" in verdict.render()


def test_verdict_renders_each_job_duration_when_measured(tmp_path: Path) -> None:
    outcomes = (
        JobOutcome("backend", is_success=True, duration_seconds=75),
        JobOutcome("frontend", is_success=False, failed_step="lint", duration_seconds=12),
    )
    rendered = Verdict("0" * 40, outcomes, (), datetime.now().astimezone(), 87).render()
    assert "jobs replayed: backend ok (1 min 15 s), frontend FAILED (lint) (12 s)" in rendered

    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-duration")
    outcome = run_job(plan_job(Job("demo", INLINE_KIND, commands=("true",))), workspace)
    assert outcome.duration_seconds is not None
    assert outcome.duration_seconds >= 0


def _ci_green(repo: Path, fake_bin: Path, sha: str) -> subprocess.CompletedProcess[str]:
    script = next(Path(__file__).parent.parent.glob("template/*/ops/lib/green-ci.sh"))
    return subprocess.run(
        ["bash", "-c", '. "$1"; ci_is_green "$2"', "green-ci", str(script), sha],
        cwd=repo,
        env={"PATH": f"{fake_bin}:/usr/bin:/bin", "HOME": str(repo)},
        capture_output=True,
        text=True,
        check=False,
    )


def test_deploy_gate_accepts_a_kiln_ci_success_only(tmp_path: Path) -> None:
    origin, clone = tmp_path / "origin.git", tmp_path / "clone"
    _git(tmp_path, "init", "-q", "--bare", str(origin))
    _git(tmp_path, "clone", "-q", str(origin), str(clone))
    _git(clone, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty",
         "-m", "init")  # fmt: skip
    sha = _git(clone, "rev-parse", "HEAD")
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    (fake_bin / "gh").write_text("#!/bin/sh\necho '[]'\n")
    (fake_bin / "gh").chmod(0o755)
    refused = _ci_green(clone, fake_bin, sha)
    assert refused.returncode == 1
    assert 'ion repo ci "never replayed"' in refused.stderr
    failed = Verdict(sha, (JobOutcome("a", False, "pytest"),), (), datetime.now().astimezone(), 1)
    record_verdict(clone, failed, should_push=False)
    assert _ci_green(clone, fake_bin, sha).returncode == 1
    passed = Verdict(sha, (JobOutcome("a", is_success=True),), (), datetime.now().astimezone(), 1)
    record_verdict(clone, passed, should_push=True)
    accepted = _ci_green(clone, fake_bin, sha)
    assert accepted.returncode == 0, accepted.stderr
    assert "CI replayed by ion repo ci, green" in accepted.stdout


def test_deploy_gate_accepts_a_green_verdict_for_the_same_tree(tmp_path: Path) -> None:
    origin, clone = tmp_path / "origin.git", tmp_path / "clone"
    _git(tmp_path, "init", "-q", "--bare", str(origin))
    _git(tmp_path, "clone", "-q", str(origin), str(clone))
    (clone / "app.txt").write_text("v1\n")
    _git(clone, "add", "app.txt")
    _git(clone, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "v1")
    first_sha = _git(clone, "rev-parse", "HEAD")
    _git(
        clone,
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@t",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "same tree",
    )
    second_sha = _git(clone, "rev-parse", "HEAD")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    (fake_bin / "gh").write_text("#!/bin/sh\necho '[]'\n")
    (fake_bin / "gh").chmod(0o755)

    passed = Verdict(
        first_sha, (JobOutcome("a", is_success=True),), (), datetime.now().astimezone(), 1
    )
    record_verdict(clone, passed, should_push=True)

    accepted = _ci_green(clone, fake_bin, second_sha)
    assert accepted.returncode == 0, accepted.stderr
    assert f"Same tree as {first_sha[:8]}" in accepted.stdout

    # The commit's own red verdict is not hidden by the green one of its twin.
    failed = replace(passed, sha=second_sha, outcomes=(JobOutcome("a", False, "pytest"),))
    record_verdict(clone, failed, should_push=True)
    refused = _ci_green(clone, fake_bin, second_sha)
    assert refused.returncode != 0
    assert "CI replayed by ion repo ci, green" in accepted.stdout


@pytest.mark.skipif(shutil.which("wslpath") is None, reason="WSL seulement")
def test_wsl_chrome_launcher_translates_the_windows_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_chrome = tmp_path / "chrome"
    fake_chrome.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$@"\n')
    fake_chrome.chmod(0o755)
    monkeypatch.setattr(execution, "WSL_CHROME", tmp_path / "chrome-wsl")

    launcher = execution.wsl_chrome_launcher(str(fake_chrome))
    printed = subprocess.run(
        [launcher, "--headless", "--user-data-dir=C:\\Users\\a\\AppData\\Local\\lighthouse.1"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()

    assert printed[0] == "--headless"
    assert printed[1].startswith("--user-data-dir=/")


def test_the_api_contract_checks_routes_broken_against_production() -> None:
    job = Job("api-contract", "api-contract", {})
    labels = [step.label for step in PLANNERS["api-contract"](job, DEFAULTS["api-contract"]).steps]
    assert labels[-1] == "no route broken against the base branch"
    without = {**DEFAULTS["api-contract"], "breaking-base": ""}
    assert len(PLANNERS["api-contract"](job, without).steps) == len(labels) - 1


def test_the_broken_route_check_reads_the_project_oasdiff_settings() -> None:
    job = Job("api-contract", "api-contract", {})
    command = PLANNERS["api-contract"](job, DEFAULTS["api-contract"]).steps[-1].command
    assert "oasdiff-levels.txt:--severity-levels" in command
    assert "oasdiff-ignore.txt:--err-ignore" in command
    podman = command.splitlines()[-1]
    assert podman.index("$mounts") < podman.index(" breaking ") < podman.index("$options")


def test_throwaway_postgres_runs_in_memory_without_durability(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ion_repo.ci import services as services_module

    started: list[list[str]] = []

    def fake_run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        started.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(services_module, "_wait_until_ready", lambda *_args: None)
    plan = Services(database="demo", postgres="postgres:18-alpine", redis="")
    services_module._start_postgres(plan, "demo-postgres")
    command = started[-1]
    assert command[command.index("--tmpfs") + 1] == "/pgdata"
    assert "PGDATA=/pgdata" in command
    image_at = command.index("postgres:18-alpine")
    assert command[image_at + 1 :] == [
        "-c",
        "fsync=off",
        "-c",
        "synchronous_commit=off",
        "-c",
        "full_page_writes=off",
        "-c",
        "max_connections=300",
        "-c",
        "max_locks_per_transaction=512",
    ]


def _cached_workspace(tmp_path: Path) -> Workspace:
    store = tmp_path / "store"
    (store / "mypy").mkdir(parents=True)
    (store / "mypy" / "old").write_text("warm")
    root, logs = tmp_path / "tree", tmp_path / "logs"
    root.mkdir()
    logs.mkdir()
    return Workspace(root, logs, "ion-repo-ci-test", store)


def test_a_green_job_runs_on_the_stored_cache_and_saves_it(tmp_path: Path) -> None:
    workspace = _cached_workspace(tmp_path)
    command = 'test "$(cat $MYPY_CACHE_DIR/old)" = warm && echo new > $RUFF_CACHE_DIR/new'
    outcome = run_job(plan_job(Job("demo", INLINE_KIND, commands=(command,))), workspace)
    assert outcome.is_success
    assert (tmp_path / "store" / "ruff" / "new").read_text() == "new\n"
    assert (tmp_path / "store" / "mypy" / "old").read_text() == "warm"


def test_a_red_job_never_writes_the_cache(tmp_path: Path) -> None:
    workspace = _cached_workspace(tmp_path)
    command = "echo bad > $MYPY_CACHE_DIR/bad; rm $MYPY_CACHE_DIR/old; false"
    outcome = run_job(plan_job(Job("demo", INLINE_KIND, commands=(command,))), workspace)
    assert not outcome.is_success
    assert sorted(path.name for path in (tmp_path / "store" / "mypy").iterdir()) == ["old"]
    assert not (tmp_path / "store" / "ruff").exists()


@pytest.mark.parametrize("command", ["true", "false"])
def test_a_job_removes_its_cache_copy_once_over(tmp_path: Path, command: str) -> None:
    workspace = _cached_workspace(tmp_path)
    run_job(plan_job(Job("demo", INLINE_KIND, commands=(command,))), workspace)
    assert not (workspace.log_dir / "cache" / "demo").exists()
    assert (workspace.log_dir / "demo.log").exists()


def test_a_cold_run_sets_no_cache_variable_and_writes_nothing(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test")
    command = 'test -z "$MYPY_CACHE_DIR$RUFF_CACHE_DIR"'
    outcome = run_job(plan_job(Job("demo", INLINE_KIND, commands=(command,))), workspace)
    assert outcome.is_success
    assert not (tmp_path / "cache").exists()


def test_the_front_cache_goes_back_into_the_worktree_and_out_again(tmp_path: Path) -> None:
    store, tree = tmp_path / "store", tmp_path / "tree"
    (store / "node" / "frontend" / "eslint").mkdir(parents=True)
    (store / "node" / "frontend" / "eslint" / "hit").write_text("1")
    (tree / "frontend" / "node_modules").mkdir(parents=True)
    cache.restore_node_caches(store, tree, ["frontend"])
    assert (tree / "frontend" / "node_modules" / ".cache" / "eslint" / "hit").read_text() == "1"
    (tree / "frontend" / "node_modules" / ".cache" / "tsc").mkdir()
    cache.save_node_caches(store, tree, ["frontend"])
    assert (store / "node" / "frontend" / "tsc").is_dir()
    assert not list(store.rglob("*.partial"))


def test_ion_repo_ci_cold_flag_is_known() -> None:
    from ion_repo import cli

    parser = cli.build_parser()
    assert parser.parse_args(["ci", "--cold"]).cold is True
    assert parser.parse_args(["ci"]).cold is False


E2E_CI = """
on: push
jobs:
  frontend-quality:
    uses: antoine-tena/ion-repo/.github/workflows/pnpm.yml@v0.4.0
  end-to-end:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:18-alpine
        env:
          POSTGRES_DB: annski_e2e
      redis:
        image: redis:8-alpine
    env:
      E2E_DATABASE_URL: postgres://annski:annski_password@localhost:5432/annski_e2e
      E2E_REDIS_URL: redis://localhost:6379/3
      E2E_MODE: strict
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
      - uses: pnpm/action-setup@v6
      - uses: actions/setup-node@v7
      - run: pnpm install --frozen-lockfile
        working-directory: ./frontend
      - run: pnpm exec playwright install --with-deps chromium
        working-directory: ./frontend
      - run: pnpm test:e2e
        working-directory: ./frontend
      - if: failure()
        uses: actions/upload-artifact@v7
"""


def _e2e_job(tmp_path: Path) -> Job:
    workflow = tmp_path / ".github" / "workflows" / "ci.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(E2E_CI)
    return next(job for job in load_jobs(tmp_path) if job.name == "end-to-end")


def test_an_inline_job_with_only_postgres_and_redis_is_replayable(tmp_path: Path) -> None:
    job = _e2e_job(tmp_path)
    assert job.is_replayable
    assert job.service_images == {
        "postgres": "docker.io/library/postgres:18-alpine",
        "redis": "docker.io/library/redis:8-alpine",
    }
    assert job.database == "annski_e2e"


def test_its_urls_are_given_through_the_names_of_its_env(tmp_path: Path) -> None:
    plan = plan_job(_e2e_job(tmp_path))
    assert plan.url_names == {"DATABASE_URL": "E2E_DATABASE_URL", "REDIS_URL": "E2E_REDIS_URL"}
    assert plan.env == {"E2E_MODE": "strict"}
    assert plan.services is not None and plan.services.database == "annski_e2e"


def test_github_only_steps_are_not_replayed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ion_repo.ci.jobs.PLAYWRIGHT_BROWSERS", tmp_path / "none")
    commands = [step.command for step in plan_job(_e2e_job(tmp_path)).steps]
    assert commands == [
        "cd ./frontend\npnpm install --frozen-lockfile",
        "cd ./frontend\npnpm exec playwright install chromium",
        "cd ./frontend\npnpm test:e2e",
    ]


def test_the_browser_is_installed_only_when_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    browsers = tmp_path / "ms-playwright"
    monkeypatch.setattr("ion_repo.ci.jobs.PLAYWRIGHT_BROWSERS", browsers)
    job = _e2e_job(tmp_path)
    assert any("playwright install" in step.command for step in plan_job(job).steps)
    (browsers / "chromium-1200").mkdir(parents=True)
    assert not any("playwright install" in step.command for step in plan_job(job).steps)


def test_it_runs_after_the_front_jobs_of_its_lane(tmp_path: Path) -> None:
    order: list[str] = []

    def fake_run_job(plan: object, _workspace: Workspace) -> object:
        order.append(plan.job.name)  # type: ignore[attr-defined]
        return JobOutcome(plan.job.name, True)  # type: ignore[attr-defined]

    jobs = load_jobs(_e2e_project_root(tmp_path))
    plans = [plan_job(job) for job in reversed(jobs) if job.is_replayable]
    assert [plan.job.name for plan in plans] == ["end-to-end", "frontend-quality"]
    original = execution.run_job
    execution.run_job = fake_run_job  # type: ignore[assignment]
    try:
        execution.run_lanes(plans, Workspace(tmp_path, tmp_path, "ion-repo-ci-test"))
    finally:
        execution.run_job = original
    assert order == ["frontend-quality", "end-to-end"]


def _e2e_project_root(tmp_path: Path) -> Path:
    _e2e_job(tmp_path)
    return tmp_path


def test_the_front_build_is_never_reused_by_force(tmp_path: Path) -> None:
    """The front job's build may target production: the project's e2e config decides."""
    plan = plan_job(_e2e_job(tmp_path))
    (tmp_path / "frontend" / ".output").mkdir(parents=True)
    commands = (Step("env", 'test -z "${E2E_SKIP_BUILD:-}"'),)
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test")
    assert run_job(replace(plan, steps=commands, services=None), workspace).is_success


def test_the_job_gets_the_throwaway_urls_under_its_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from contextlib import contextmanager

    @contextmanager
    def fake_services(_services: object, _prefix: str) -> Iterator[dict[str, str]]:
        yield {"DATABASE_URL": "postgres://db", "REDIS_URL": "redis://cache"}

    monkeypatch.setattr(execution, "running_services", fake_services)
    check = 'test "$E2E_DATABASE_URL $E2E_REDIS_URL" = "postgres://db redis://cache"'
    names = {"DATABASE_URL": "E2E_DATABASE_URL", "REDIS_URL": "E2E_REDIS_URL"}
    job = Job("demo", INLINE_KIND, commands=(check,), url_names=names)
    plan = plan_job(replace(job, service_images={"postgres": "p", "redis": "r"}))
    assert run_job(plan, Workspace(tmp_path, tmp_path, "ion-repo-ci-test")).is_success


def test_a_job_with_other_services_stays_skipped() -> None:
    job = parse_job("e2e", {"services": {"postgres": {"image": "p"}, "mailpit": {"image": "m"}},
                            "steps": [{"run": "true"}]})  # fmt: skip
    assert job.reason == "services of its own"


def _infra_steps(**inputs: str) -> list[str]:
    job = parse_job("containers", {"uses": "antoine-tena/ion-repo/.github/workflows/infra.yml@v1",
                                   "with": inputs})  # fmt: skip
    assert job.is_replayable
    return [step.label for step in plan_job(job).steps]


def test_an_infra_job_does_not_fail_the_verdict() -> None:
    job = parse_job("containers", {"uses": "antoine-tena/ion-repo/.github/workflows/infra.yml@v1"})
    assert _own_gaps([job], frozenset()) == ()


def test_an_infra_job_without_input_only_lints_the_workflows() -> None:
    assert _infra_steps() == ["actionlint (GitHub workflows)"]


def test_an_infra_job_builds_each_image_then_removes_it() -> None:
    labels = _infra_steps(image="backend frontend", containerfiles="config/vps/Containerfile")
    assert labels == [
        "podman build backend",
        "podman build frontend",
        "podman build -f config/vps/Containerfile .",
        "actionlint (GitHub workflows)",
        "remove the images built",
    ]


def test_an_infra_job_replays_the_other_inputs() -> None:
    labels = _infra_steps(shellcheck="scripts/*.sh", caddyfile="Caddyfile", compose="compose.yaml")
    assert labels == [
        "actionlint (GitHub workflows)",
        "shellcheck",
        "Caddyfile",
        "compose stack",
    ]


def test_the_caddyfile_step_provides_throwaway_certificates() -> None:
    job = parse_job("c", {"uses": "antoine-tena/ion-repo/.github/workflows/infra.yml@v1",
                          "with": {"caddyfile": "config/Caddyfile"}})  # fmt: skip
    command = plan_job(job).steps[-1].command
    assert "openssl req -x509" in command
    assert ":/etc/caddy/certs:ro" in command
    assert 'rm -rf "$certs"' in command


def test_the_images_of_an_infra_job_carry_the_run_prefix() -> None:
    inputs = {"image": "backend", "containerfiles": "a/b/Containerfile"}
    job = parse_job("c", {"uses": "antoine-tena/ion-repo/.github/workflows/infra.yml@v1",
                          "with": inputs})  # fmt: skip
    commands = [step.command for step in plan_job(job).steps]
    assert 'podman build --pull -t "${ION_REPO_CI_PREFIX,,}-backend" backend' in commands[0]
    assert '-t "${ION_REPO_CI_PREFIX,,}-a-b"' in commands[1]
    cleanup = plan_job(job).steps[-1]
    assert cleanup.should_always_run
    assert "podman rmi -f" in cleanup.command


def test_the_compose_step_runs_setup_and_exports_the_variables(tmp_path: Path) -> None:
    job = parse_job("c", {"uses": "antoine-tena/ion-repo/.github/workflows/infra.yml@v1",
                          "with": {"compose": "compose.yaml", "preparation": "touch made",
                                   "env": "A=1\n\nB=two\n"}})  # fmt: skip
    command = plan_job(job).steps[-1].command
    stub = tmp_path / "bin"
    stub.mkdir()
    (stub / "uvx").write_text('#!/bin/sh\n[ -f made ] && [ "$A$B" = "1two" ] && echo ok\n')
    (stub / "uvx").chmod(0o755)
    env = {**os.environ, "PATH": f"{stub}:{os.environ['PATH']}"}
    done = subprocess.run(["bash", "-e", "-c", command], cwd=tmp_path, env=env, check=False)
    assert done.returncode == 0
    assert (tmp_path / "made").exists()


def test_the_compose_step_never_replays_a_sudo_preparation(tmp_path: Path) -> None:
    job = parse_job("c", {"uses": "antoine-tena/ion-repo/.github/workflows/infra.yml@v1",
                          "with": {"compose": "compose.yaml",
                                   "preparation": "sudo mkdir /opt/app"}})  # fmt: skip
    command = plan_job(job).steps[-1].command
    stub = tmp_path / "bin"
    stub.mkdir()
    for name, script in (("uvx", "exit 0"), ("sudo", "exit 1")):
        (stub / name).write_text(f"#!/bin/sh\n{script}\n")
        (stub / name).chmod(0o755)
    env = {**os.environ, "PATH": f"{stub}:{os.environ['PATH']}"}
    done = subprocess.run(["bash", "-e", "-c", command], cwd=tmp_path, env=env, check=False)
    assert done.returncode == 0


def test_the_job_gets_its_image_prefix(tmp_path: Path) -> None:
    job = Job(
        "demo",
        INLINE_KIND,
        commands=(
            'case "$ION_REPO_CI_PREFIX" in ion-repo-ci-test-demo-[0-9]*) ;; *) exit 1;; esac',
        ),
    )
    assert run_job(plan_job(job), Workspace(tmp_path, tmp_path, "ion-repo-ci-test")).is_success


def test_a_step_that_always_runs_runs_after_a_failed_one(tmp_path: Path) -> None:
    steps = (
        Step("fails", "false"),
        Step("skipped", "touch skipped"),
        Step("cleanup", "touch cleaned", should_always_run=True),
    )
    plan = replace(plan_job(Job("demo", INLINE_KIND, commands=("true",))), steps=steps)
    outcome = run_job(plan, Workspace(tmp_path, tmp_path, "ion-repo-ci-test"))
    assert outcome == JobOutcome("demo", is_success=False, failed_step="fails")
    assert (tmp_path / "cleaned").exists()
    assert not (tmp_path / "skipped").exists()


def _init_repo(path: Path) -> str:
    _git(path.parent, "init", "-q", str(path))
    _git(path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty",
         "-m", "init")  # fmt: skip
    return _git(path, "rev-parse", "HEAD")


def test_show_verdict_reports_an_interrupted_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, ci_cache = tmp_path / "demo", tmp_path / "cache"
    sha = _init_repo(repo)
    name = f"demo-{sha[:SHORT_SHA]}"
    log_dir = ci_cache / "logs" / name
    log_dir.mkdir(parents=True)
    (ci_cache / f"{name}.pid").write_text("999999")
    log = log_dir / "backend-quality.0.log"
    log.write_text("7%\n")
    fixed_time = datetime(2026, 11, 3, 20, 39).astimezone().timestamp()
    os.utime(log, (fixed_time, fixed_time))
    monkeypatch.setattr(runner, "CACHE_DIR", ci_cache)
    monkeypatch.setattr(runner, "LEGACY_CACHE_DIR", tmp_path / "legacy")
    monkeypatch.setattr(runner, "is_alive", lambda _pid: False)

    assert not show_verdict(repo, "HEAD")
    out = capsys.readouterr().out
    assert f"{sha[:SHORT_SHA]} was interrupted at backend-quality, 2026-11-03 20:39" in out


def test_show_verdict_says_never_replayed_when_run_is_still_alive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, ci_cache = tmp_path / "demo", tmp_path / "cache"
    sha = _init_repo(repo)
    name = f"demo-{sha[:SHORT_SHA]}"
    ci_cache.mkdir(parents=True)
    (ci_cache / f"{name}.pid").write_text(str(os.getpid()))
    monkeypatch.setattr(runner, "CACHE_DIR", ci_cache)
    monkeypatch.setattr(runner, "LEGACY_CACHE_DIR", tmp_path / "legacy")

    assert not show_verdict(repo, "HEAD")
    assert "was never replayed" in capsys.readouterr().out


def test_remove_orphan_workspaces_cleans_only_dead_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ci_cache = tmp_path / "demo", tmp_path / "cache"
    sha = _init_repo(repo)
    dead_wt = ci_cache / f"demo-{sha[:SHORT_SHA]}"
    kept_wt = ci_cache / "demo-kept00000000"
    _git(repo, "worktree", "add", "--detach", str(dead_wt), sha)
    kept_wt.mkdir(parents=True)
    (ci_cache / f"{dead_wt.name}.pid").write_text("999999")
    (ci_cache / f"{dead_wt.name}.progress").write_text("{}")
    dead_logs = ci_cache / "logs" / dead_wt.name
    (dead_logs / "cache" / "demo").mkdir(parents=True)
    (dead_logs / "demo.log").write_text("interrupted")
    monkeypatch.setattr(runner, "CACHE_DIR", ci_cache)
    monkeypatch.setattr(runner, "LEGACY_CACHE_DIR", tmp_path / "legacy")
    monkeypatch.setattr(runner, "is_alive", lambda _pid: False)

    assert _remove_orphan_workspaces(repo) == 1
    assert not dead_wt.exists()
    assert not (ci_cache / f"{dead_wt.name}.pid").exists()
    assert not (ci_cache / f"{dead_wt.name}.progress").exists()
    assert not (dead_logs / "cache").exists()
    assert (dead_logs / "demo.log").exists()
    assert kept_wt.exists()


def test_estimator_counts_parallel_lanes_by_their_longest() -> None:
    now = 100.0
    estimator = Estimator(
        {"back": ["backend-quality"], "front": ["frontend-quality"]},
        {"backend-quality": 240.0, "frontend-quality": 60.0},
        clock=lambda: now,
    )
    assert estimator.has_history
    assert estimator.total_expected == 240.0
    estimator.start_job("backend-quality")
    estimator.start_job("frontend-quality")

    now = 160.0  # 60s elapsed: front finishes, back has 180s left
    estimator.finish_job("frontend-quality", is_success=True)
    est = estimator.estimate()
    assert est is not None
    assert format_progress_line(1, 4, est) == "25 % · ~3 min left"


def test_estimator_caps_at_99_percent_when_job_runs_overtime() -> None:
    now = 10.0
    estimator = Estimator(
        {"back": ["backend-quality"]},
        {"backend-quality": 120.0},
        clock=lambda: now,
    )
    estimator.start_job("backend-quality")

    now = 200.0  # 190s elapsed > 120s expected
    est = estimator.estimate()
    assert est is not None
    assert format_progress_line(1, 2, est) == "99 % · ~0 min left"


def test_progress_first_run_without_history_reports_steps(tmp_path: Path) -> None:
    estimator = Estimator({"back": ["backend-quality"]}, {})
    assert not estimator.has_history
    reported: list[str] = []
    progress = Progress(
        tmp_path / "demo.progress",
        "0" * 40,
        total=4,
        estimator=estimator,
        on_report=reported.append,
    )
    progress.advance()
    progress.advance()
    progress.close()
    assert reported == [
        "25 % · 1/4 steps (first run)",
        "50 % · 2/4 steps (first run)",
    ]


def test_durations_are_kept_per_repo_and_merged(tmp_path: Path) -> None:
    path = durations_file(tmp_path, "demo")
    assert path == tmp_path / "durations" / "demo.json"
    save_durations(path, {"back": 120.5, "front": 30.0})
    save_durations(path, {"back": 95.0})
    assert load_durations(path) == {"back": 95.0, "front": 30.0}


def test_show_running_status_prints_live_progress_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, ci_cache = tmp_path / "demo", tmp_path / "cache"
    sha = _init_repo(repo)
    name = f"demo-{sha[:SHORT_SHA]}"
    ci_cache.mkdir(parents=True)
    (ci_cache / f"{name}.pid").write_text(str(os.getpid()))
    (ci_cache / f"{name}.progress").write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "sha": sha,
                "done": 2,
                "total": 4,
                "line": "50 % · ~2 min left",
                "total_expected": 240.0,
                "remaining_at_update": 120.0,
                "updated_at": 1000.0,
            }
        )
    )
    monkeypatch.setattr(runner, "CACHE_DIR", ci_cache)
    monkeypatch.setattr(runner, "LEGACY_CACHE_DIR", tmp_path / "legacy")
    monkeypatch.setattr("ion_repo.ci.progress.time.time", lambda: 1000.0)

    assert show_running_status(repo)
    assert capsys.readouterr().out.strip() == "50 % · ~2 min left"

    assert (
        read_progress_line(
            {
                "done": 2,
                "total": 4,
                "total_expected": 240.0,
                "remaining_at_update": 120.0,
                "updated_at": 1000.0,
            },
            now=1060.0,
        )
        == "75 % · ~1 min left"
    )


def test_show_running_status_when_idle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, ci_cache = tmp_path / "demo", tmp_path / "cache"
    _init_repo(repo)
    ci_cache.mkdir(parents=True)
    monkeypatch.setattr(runner, "CACHE_DIR", ci_cache)
    monkeypatch.setattr(runner, "LEGACY_CACHE_DIR", tmp_path / "legacy")

    assert not show_running_status(repo)
    assert "no ion repo ci running" in capsys.readouterr().out


def test_the_sbom_job_is_replayed_apart_from_the_tested_environment() -> None:
    plan = plan_job(
        parse_job("sbom", {"uses": "antoine-tena/ion-repo/.github/workflows/sbom.yml@v1"})
    )
    assert [(step.label, step.directory) for step in plan.steps] == [
        ("Backend SBOM", "backend"),
        ("Front SBOM", "frontend"),
    ]
    assert "UV_PROJECT_ENVIRONMENT" in plan.steps[0].command
    assert plan.is_informative and not plan.python_dirs and not plan.pnpm_dirs
    back_only = plan_job(Job("sbom", "sbom", {"frontend": ""}))
    assert [step.label for step in back_only.steps] == ["Backend SBOM"]


def test_a_red_informative_job_leaves_the_verdict_green(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test")
    plan = Plan(Job("sbom", "sbom"), (Step("Backend SBOM", "false"),), is_informative=True)
    red = run_job(plan, workspace)
    verdict = Verdict("0" * 40, (red,), (), datetime.now().astimezone(), 1)
    assert not red.is_success and verdict.is_success
    assert "sbom FAILED (Backend SBOM), informative" in verdict.render()


def test_progress_line_is_printed_while_a_step_goes_on(tmp_path: Path) -> None:
    printed = threading.Event()
    lines: list[str] = []

    def report(line: str) -> None:
        lines.append(line)
        printed.set()

    progress = Progress(
        tmp_path / "demo.progress",
        "0" * 40,
        total=4,
        on_report=report,
        heartbeat_seconds=0.05,
    )
    try:
        assert printed.wait(timeout=5)
    finally:
        progress.close()
    assert lines[0] == "0 % · 0/4 steps (first run)"
