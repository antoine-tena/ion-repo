"""Parallel steps of `ion repo ci`: which run side by side, how many, how they are logged."""

import threading
import time
from pathlib import Path

from ion_repo.ci.execution import Workspace, run_job
from ion_repo.ci.jobs import Plan, Step, plan_job
from ion_repo.ci.parallel import Budget, batches, run_side_by_side, step_slots, step_workers
from ion_repo.ci.verdict import JobOutcome
from ion_repo.ci.workflow import INLINE_KIND, Job


def test_a_pnpm_job_marks_only_the_read_only_scripts_as_parallel() -> None:
    scripts = "lint\ntypecheck\ntest\n--if-present test\ntest:nuxt\nbuild\nlighthouse\n"
    job = Job("front", "pnpm", inputs={"scripts": scripts})
    steps = plan_job(job).steps
    assert [step.is_parallel for step in steps] == [True, True, True, True, True, False, False]


def test_a_test_script_with_flags_is_still_parallel_and_holds_its_cores(tmp_path: Path) -> None:
    scripts = "test --coverage\ntest --project unit\nbuild\n"
    steps = plan_job(Job("front", "pnpm", inputs={"scripts": scripts})).steps
    assert [step.is_parallel for step in steps] == [True, True, False]
    assert [step_slots(step, tmp_path, 8) for step in steps] == [4, 4, 0]


def test_consecutive_parallel_steps_form_one_batch_and_the_rest_stay_in_series() -> None:
    job = Job("front", "pnpm", inputs={"scripts": "lint\ntest\nbuild\nlighthouse\n"})
    labels = [[step.label for step in batch] for batch in batches(plan_job(job).steps)]
    assert labels == [["pnpm lint", "pnpm test"], ["pnpm build"], ["pnpm lighthouse"]]


def test_a_pytest_step_reads_its_workers_from_the_settings(tmp_path: Path) -> None:
    (tmp_path / "backend").mkdir()
    settings = "[pytest]\naddopts = -n auto --maxprocesses=6\n"
    (tmp_path / "backend" / "pytest.ini").write_text(settings)
    pytest_step = Step("pytest", "uv run pytest", "backend")
    assert step_workers(pytest_step, tmp_path, cpus=16) == 6
    assert step_workers(pytest_step, tmp_path, cpus=4) == 4
    assert step_workers(Step("pytest", "pytest -n 3", "."), tmp_path, cpus=16) == 3
    assert step_workers(Step("pytest", "pytest", "."), tmp_path, cpus=16) == 0


def test_the_budget_never_goes_over_its_total() -> None:
    budget = Budget(4)
    assert budget.take(3) == 3
    assert budget.take(3) == 1
    assert budget.take(1) == 0
    budget.give(10)
    assert budget.free == 4


def test_front_steps_start_together_once_the_back_slots_are_freed() -> None:
    budget = Budget(4)
    budget.take(4)  # the back's pytest holds every core
    started = threading.Barrier(3, timeout=10)
    steps = [Step(f"s{index}", "x", is_parallel=True) for index in range(3)]

    def run(step: Step) -> bool:
        started.wait()  # passes only if the three overlap
        return True

    timer = threading.Timer(0.3, budget.give, args=(4,))
    timer.start()
    assert run_side_by_side(steps, run, budget) == [True, True, True]
    assert budget.free == 4


def test_with_an_empty_budget_a_lane_still_progresses_one_step_at_a_time() -> None:
    budget = Budget(2)
    budget.take(2)
    running = 0
    peak = 0
    lock = threading.Lock()
    steps = [Step(f"s{index}", "x", is_parallel=True) for index in range(3)]

    def run(step: Step) -> bool:
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        time.sleep(0.05)
        with lock:
            running -= 1
        return True

    assert run_side_by_side(steps, run, budget) == [True, True, True]
    assert peak == 1
    assert budget.free == 0  # the floor took nothing from the budget


def _marker_job(tmp_path: Path, commands: tuple[str, ...]) -> Plan:
    steps = tuple(
        Step(f"s{index}", command, is_parallel=True) for index, command in enumerate(commands)
    )
    return Plan(Job("demo", INLINE_KIND), steps)


def test_parallel_steps_overlap_but_keep_one_ordered_log(tmp_path: Path) -> None:
    # Each step waits for the other's marker: only a real overlap lets both finish.
    first = "touch a; for i in $(seq 100); do [ -e b ] && exit 0; sleep 0.05; done; exit 1"
    second = "touch b; for i in $(seq 100); do [ -e a ] && exit 0; sleep 0.05; done; exit 1"
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test", budget=Budget(2))
    outcome = run_job(_marker_job(tmp_path, (first, second)), workspace)
    assert outcome.is_success
    log = (tmp_path / "demo.log").read_text()
    assert log.index("==> s0") < log.index("==> s1")
    assert not list(tmp_path.glob("demo.*.log"))


def test_one_slot_runs_the_steps_in_series(tmp_path: Path) -> None:
    waits = "touch a; sleep 0.3; [ ! -e b ]"
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test", budget=None)
    outcome = run_job(_marker_job(tmp_path, (waits, "touch b")), workspace)
    assert outcome.is_success


def test_a_failed_parallel_step_names_the_first_in_plan_order(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test", budget=Budget(3))
    outcome = run_job(_marker_job(tmp_path, ("true", "false", "false")), workspace)
    assert outcome == JobOutcome("demo", is_success=False, failed_step="s1")


def test_build_runs_only_after_the_parallel_steps_and_not_after_a_failure(tmp_path: Path) -> None:
    lint = Step("lint", "sleep 0.3; touch lint-done", is_parallel=True)
    typecheck = Step("typecheck", "false", is_parallel=True)
    build = Step("build", "touch built")
    workspace = Workspace(tmp_path, tmp_path, "ion-repo-ci-test", budget=Budget(2))
    outcome = run_job(Plan(Job("demo", INLINE_KIND), (lint, typecheck, build)), workspace)
    assert outcome.failed_step == "typecheck"
    assert (tmp_path / "lint-done").exists()  # the sibling finished
    assert not (tmp_path / "built").exists()


def test_a_heavy_runner_holds_half_the_machine_and_a_lint_nothing(tmp_path: Path) -> None:
    assert step_slots(Step("e2e", "pnpm test:e2e", "frontend"), tmp_path, 16) == 8
    assert step_slots(Step("unit", "pnpm test --coverage", "frontend"), tmp_path, 16) == 8
    assert step_slots(Step("lint", "pnpm lint", "frontend"), tmp_path, 16) == 0
    assert step_slots(Step("py", "uv run pytest -n 4", "backend"), tmp_path, 16) == 4


def test_hold_waits_for_the_slots_another_lane_gives_back() -> None:
    budget = Budget(4)
    budget.take(4)
    got: list[int] = []
    waiter = threading.Thread(target=lambda: got.append(budget.hold(3)))
    waiter.start()
    waiter.join(timeout=0.2)
    assert waiter.is_alive() and not got
    budget.give(4)
    waiter.join(timeout=3)
    assert got == [3]
    assert budget.free == 1


def test_hold_never_asks_more_than_the_whole_budget() -> None:
    assert Budget(2).hold(8) == 2
