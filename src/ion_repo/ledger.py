"""The release measures itself: each full test run appends to the repo's ledger the duration of
every check, the slowest tests and the tests that failed then passed on retry.

A repo opts in by having the ledger file (`LEDGER_PATH`); without it nothing is written.
"""

import datetime
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

LEDGER_PATH = Path("docs") / "exploitation" / "test-ledger.md"
LEDGER_RUNS_HEADING = "## Runs"
SLOWEST_TESTS_COUNT = 30

_DURATION_LINE = re.compile(r"^\s*(\d+(?:\.\d+)?)s (call|setup|teardown)\s+(\S+)", re.MULTILINE)
# `RERUN path::test` is the short summary line of `-rR` (the only form that holds under xdist, whose
# verbose lines carry a worker prefix); `path::test RERUN` is the plain verbose line.
_RERUN_LINE = re.compile(r"^(?:RERUN (\S+::\S+)|(\S+::\S+) RERUN)\b", re.MULTILINE)
_FAILED_LINE = re.compile(r"^(?:FAILED|ERROR) (\S+::\S+)", re.MULTILINE)


@dataclass
class Run:
    """What one full run measured."""

    stages: list[tuple[str, float]] = field(default_factory=list)
    slowest: list[tuple[str, float]] = field(default_factory=list)
    flaky: list[str] = field(default_factory=list)


def seconds_shown(seconds: float) -> str:
    """`3.2 s`, `2 min 05 s` for a minute or more."""
    if seconds < 60:
        return f"{seconds:.1f} s"
    minutes, rest = divmod(round(seconds), 60)
    return f"{minutes} min {rest:02d} s"


def slowest_tests(output: str, count: int = SLOWEST_TESTS_COUNT) -> list[tuple[str, float]]:
    """The slowest tests of a pytest output printed with `--durations`, slowest first."""
    found = [(match[3], float(match[1])) for match in _DURATION_LINE.finditer(output)]
    return sorted(found, key=lambda entry: entry[1], reverse=True)[:count]


def flaky_tests(output: str) -> list[str]:
    """Tests that were retried (pytest-rerunfailures, `-rR`) and did not end up failing."""
    retried = dict.fromkeys(match[1] or match[2] for match in _RERUN_LINE.finditer(output))
    failed = {match[1] for match in _FAILED_LINE.finditer(output)}
    return [test for test in retried if test not in failed]


def ledger_entry(run: Run, label: str, day: datetime.date) -> str:
    """The markdown block of one run."""
    lines = [f"### {day.isoformat()} · {label}", "", "| Stage | Duration |", "| --- | --- |"]
    lines += [f"| {stage} | {seconds_shown(seconds)} |" for stage, seconds in run.stages]
    if run.slowest:
        lines += ["", f"Slowest tests ({len(run.slowest)}):", ""]
        lines += [f"- {seconds_shown(seconds)} `{test}`" for test, seconds in run.slowest]
    lines += ["", "Failed then passed on retry:", ""]
    lines += [f"- `{test}`" for test in run.flaky] or ["- none"]
    return "\n".join(lines) + "\n"


def append_run(root: Path, run: Run, label: str, day: datetime.date) -> bool:
    """Appends the run under the ledger's `## Runs` heading; False when the repo has no ledger."""
    ledger = root / LEDGER_PATH
    if not ledger.is_file():
        return False
    text = ledger.read_text(encoding="utf-8")
    if LEDGER_RUNS_HEADING not in text:
        text = text.rstrip("\n") + f"\n\n{LEDGER_RUNS_HEADING}\n"
    ledger.write_text(text.rstrip("\n") + "\n\n" + ledger_entry(run, label, day), encoding="utf-8")
    return True


def run_teeing(argv: list[str], cwd: Path, env: dict[str, str] | None = None) -> tuple[int, str]:
    """Runs a command with its output shown live and kept: exit code and output."""
    process = subprocess.Popen(
        argv,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    lines: list[str] = []
    assert process.stdout is not None
    for line in process.stdout:
        print(line, end="", flush=True)
        lines.append(line)
    return process.wait(), "".join(lines)
