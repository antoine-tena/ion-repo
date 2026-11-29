"""How many steps of a job run at once, and which.

Rule: a step runs beside its neighbours only if its plan marks it `is_parallel` (it writes
nothing the others read: lint, typecheck, unit tests). Build and Lighthouse stay in series after
them, as does every step of a job that is not a `pnpm` one. The parallelism never oversubscribes
the machine: it is `os.cpu_count()` minus the workers of the parallel pytest running in the
`back` lane at the same time (`-n N` or `-n auto`, capped by `--maxprocesses`, read from the
pytest settings of that lane's directory), and at least one.
"""

import os
import re
from itertools import groupby
from pathlib import Path

from ion_repo.ci.jobs import BACK_LANE, Plan, Step

PYTEST_SETTINGS_FILES = ("pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg")
WORKERS_OPTION = re.compile(r"(?:^|\s)(?:-n|--numprocesses)[= ]?(auto|logical|\d+)\b")
MAX_PROCESSES_OPTION = re.compile(r"--maxprocesses[= ](\d+)")


def pytest_workers(plans: list[Plan], root: Path, cpus: int) -> int:
    """Processes the `back` lane's pytest starts: 0 when serial or when there is no such lane."""
    workers = 0
    for plan in plans:
        if plan.lane != BACK_LANE:
            continue
        for step in plan.steps:
            if "pytest" in step.command:
                workers = max(workers, _step_workers(step, root, cpus))
    return workers


def _step_workers(step: Step, root: Path, cpus: int) -> int:
    settings = "".join(_read(root / step.directory / name) for name in PYTEST_SETTINGS_FILES)
    text = f"{settings}\n{step.command}"
    match = WORKERS_OPTION.search(step.command) or WORKERS_OPTION.search(settings)
    if not match:
        return 0
    count = cpus if match.group(1) in ("auto", "logical") else int(match.group(1))
    cap = MAX_PROCESSES_OPTION.search(text)
    return min(count, int(cap.group(1))) if cap else count


def _read(path: Path) -> str:
    return path.read_text(errors="replace") if path.is_file() else ""


def step_parallelism(plans: list[Plan], root: Path, cpus: int | None = None) -> int:
    """Steps of one batch that may run at once: the cores left by pytest, at least one."""
    cores = cpus or os.cpu_count() or 1
    return max(1, cores - pytest_workers(plans, root, cores))


def batches(steps: tuple[Step, ...]) -> list[list[Step]]:
    """Consecutive parallel steps form one batch; every other step is a batch of its own."""
    result: list[list[Step]] = []
    for is_parallel, group in groupby(steps, key=lambda step: step.is_parallel):
        members = list(group)
        result.extend([members] if is_parallel else [[step] for step in members])
    return result
