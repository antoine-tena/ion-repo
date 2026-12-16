"""How many steps of a job run at once, and which.

Rule: a step runs beside its neighbours only if its plan marks it `is_parallel` (it writes
nothing the others read: lint, typecheck, unit tests). Build and Lighthouse stay in series after
them, as does every step of a job that is not a `pnpm` one.

The machine is never oversubscribed: one `Budget` of `os.cpu_count()` slots is shared by the
whole run. A pytest step holds its worker count (`-n N` or `-n auto`, capped by `--maxprocesses`,
read from the step or the pytest settings of its directory) from its start to its end, then gives
the slots back. Each parallel step beyond the first of its batch takes one slot before it starts
and gives it back when it ends. No lane is ever blocked: the first step of a batch always runs,
slot or not, so with an empty budget steps run one at a time, as in a serial run; the others
start as soon as slots are free (the back's tests over, or pytest capped below the cores).
Across lanes, a pytest or a heavy test runner (`step_slots`) waits until its slots are free: two
of them never share the cores, which pushed setups past pytest's timeout and killed its workers.
"""

import os
import re
import threading
from collections.abc import Callable
from itertools import groupby
from pathlib import Path

from ion_repo.ci.jobs import Step

PYTEST_SETTINGS_FILES = ("pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg")
WORKERS_OPTION = re.compile(r"(?:^|\s)(?:-n|--numprocesses)[= ]?(auto|logical|\d+)\b")
MAX_PROCESSES_OPTION = re.compile(r"--maxprocesses[= ](\d+)")
# Test runners that fill the cores on their own (browser suites, coverage runs): they wait their
# turn in the budget instead of starving a pytest of another lane into its timeouts.
HEAVY_RUNNER_PATTERN = re.compile(r"\b(?:playwright|test:e2e|vitest)\b|--(?:coverage|project)\b")


def step_workers(step: Step, root: Path, cpus: int) -> int:
    settings = "".join(_read(root / step.directory / name) for name in PYTEST_SETTINGS_FILES)
    text = f"{settings}\n{step.command}"
    match = WORKERS_OPTION.search(step.command) or WORKERS_OPTION.search(settings)
    if not match:
        return 0
    count = cpus if match.group(1) in ("auto", "logical") else int(match.group(1))
    cap = MAX_PROCESSES_OPTION.search(text)
    return min(count, int(cap.group(1))) if cap else count


def step_slots(step: Step, root: Path, cpus: int) -> int:
    """Cores a step holds across lanes: pytest its workers, a heavy test runner half the machine."""
    if "pytest" in step.command:
        return step_workers(step, root, cpus)
    if HEAVY_RUNNER_PATTERN.search(step.command):
        return max(cpus // 2, 1)
    return 0


def _read(path: Path) -> str:
    return path.read_text(errors="replace") if path.is_file() else ""


class Budget:
    """Counting budget of cores, shared by every lane of one run."""

    def __init__(self, total: int | None = None) -> None:
        self.total = total or os.cpu_count() or 1
        self.free = self.total
        self.changed = threading.Condition()

    def take(self, wanted: int) -> int:
        """Takes up to `wanted` free slots without waiting; returns how many it got."""
        with self.changed:
            return self._take(wanted)

    def _take(self, wanted: int) -> int:
        got = min(max(wanted, 0), self.free)
        self.free -= got
        return got

    def hold(self, wanted: int) -> int:
        """Waits until `wanted` slots are free, or the whole budget is: never blocks forever."""
        wanted = min(max(wanted, 0), self.total)
        with self.changed:
            while self.free < wanted:
                self.changed.wait(timeout=1)
            return self._take(wanted)

    def give(self, count: int) -> None:
        with self.changed:
            self.free = min(self.total, self.free + count)
            self.changed.notify_all()


def run_side_by_side(steps: list[Step], run: Callable[[Step], bool], budget: Budget) -> list[bool]:
    """Runs the steps with `run`, as many at once as the budget allows; outcomes in step order."""
    outcomes = [False] * len(steps)
    pending = list(enumerate(steps))
    running = 0

    def work(index: int, step: Step, held: int) -> None:
        nonlocal running
        try:
            outcomes[index] = run(step)
        finally:
            with budget.changed:
                running -= 1
                budget.free = min(budget.total, budget.free + held)
                budget.changed.notify_all()

    threads: list[threading.Thread] = []
    with budget.changed:
        while pending:
            held = budget._take(1) if running else 0
            if running and not held:
                budget.changed.wait(timeout=1)
                continue
            index, step = pending.pop(0)
            running += 1
            thread = threading.Thread(target=work, args=(index, step, held))
            threads.append(thread)
            thread.start()
    for thread in threads:
        thread.join()
    return outcomes


def batches(steps: tuple[Step, ...]) -> list[list[Step]]:
    """Consecutive parallel steps form one batch; every other step is a batch of its own."""
    result: list[list[Step]] = []
    for is_parallel, group in groupby(steps, key=lambda step: step.is_parallel):
        members = list(group)
        result.extend([members] if is_parallel else [[step] for step in members])
    return result
