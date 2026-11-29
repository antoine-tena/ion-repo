"""Parallel steps of `ion repo ci`: which run side by side, how many, how they are logged."""

from pathlib import Path

from ion_repo.ci.execution import Workspace, run_job
from ion_repo.ci.jobs import Plan, Step, plan_job
from ion_repo.ci.parallel import batches, step_parallelism
from ion_repo.ci.verdict import JobOutcome
from ion_repo.ci.workflow import INLINE_KIND, Job


def test_a_pnpm_job_marks_only_the_read_only_scripts_as_parallel() -> None:
    scripts = "lint\ntypecheck\ntest\ntest:nuxt\nbuild\nlighthouse\n"
    job = Job("front", "pnpm", inputs={"scripts": scripts})
    steps = plan_job(job).steps
    assert [step.is_parallel for step in steps] == [True, True, True, True, False, False]


def test_consecutive_parallel_steps_form_one_batch_and_the_rest_stay_in_series() -> None:
    job = Job("front", "pnpm", inputs={"scripts": "lint\ntest\nbuild\nlighthouse\n"})
    labels = [[step.label for step in batch] for batch in batches(plan_job(job).steps)]
    assert labels == [["pnpm lint", "pnpm test"], ["pnpm build"], ["pnpm lighthouse"]]


def test_parallelism_leaves_the_cores_pytest_workers_use(tmp_path: Path) -> None:
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "pytest.ini").write_text(
        "[pytest]\naddopts = -n auto --maxprocesses=6\n"
    )
    back = plan_job(Job("back", "python", inputs={"directory": "backend"}))
    front = plan_job(Job("front", "pnpm"))
    assert step_parallelism([back, front], tmp_path, cpus=16) == 10
    assert step_parallelism([back, front], tmp_path, cpus=4) == 1  # never below one
    assert step_parallelism([front], tmp_path, cpus=16) == 16  # no pytest beside it


def _marker_job(tmp_path: Path, commands: tuple[str, ...]) -> Plan:
    steps = tuple(
        Step(f"s{index}", command, is_parallel=True) for index, command in enumerate(commands)
    )
    return Plan(Job("demo", INLINE_KIND), steps)


def test_parallel_steps_overlap_but_keep_one_ordered_log(tmp_path: Path) -> None:
    # Each step waits for the other's marker: only a real overlap lets both finish.
    first = "touch a; for i in $(seq 100); do [ -e b ] && exit 0; sleep 0.05; done; exit 1"
    second = "touch b; for i in $(seq 100); do [ -e a ] && exit 0; sleep 0.05; done; exit 1"
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test", step_slots=2)
    outcome = run_job(_marker_job(tmp_path, (first, second)), workspace)
    assert outcome.is_success
    log = (tmp_path / "demo.log").read_text()
    assert log.index("==> s0") < log.index("==> s1")
    assert not list(tmp_path.glob("demo.*.log"))


def test_one_slot_runs_the_steps_in_series(tmp_path: Path) -> None:
    waits = "touch a; sleep 0.3; [ ! -e b ]"
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test", step_slots=1)
    outcome = run_job(_marker_job(tmp_path, (waits, "touch b")), workspace)
    assert outcome.is_success


def test_a_failed_parallel_step_names_the_first_in_plan_order(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test", step_slots=3)
    outcome = run_job(_marker_job(tmp_path, ("true", "false", "false")), workspace)
    assert outcome == JobOutcome("demo", is_success=False, failed_step="s1")


def test_build_runs_only_after_the_parallel_steps_and_not_after_a_failure(tmp_path: Path) -> None:
    lint = Step("lint", "sleep 0.3; touch lint-done", is_parallel=True)
    typecheck = Step("typecheck", "false", is_parallel=True)
    build = Step("build", "touch built")
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test", step_slots=2)
    outcome = run_job(Plan(Job("demo", INLINE_KIND), (lint, typecheck, build)), workspace)
    assert outcome.failed_step == "typecheck"
    assert (tmp_path / "lint-done").exists()  # the sibling finished
    assert not (tmp_path / "built").exists()
