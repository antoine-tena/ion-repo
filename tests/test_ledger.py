"""The test ledger: durations, slowest tests, retried tests; quarantine expiry."""

import datetime
import subprocess
from pathlib import Path

from ion_repo import ledger, quarantine

PYTEST_OUTPUT = """\
tests/test_a.py::test_fast RERUN
tests/test_a.py::test_fast PASSED
tests/test_b.py::test_broken RERUN
tests/test_b.py::test_broken FAILED
============ slowest 30 durations ============
2.50s call     tests/test_b.py::test_slow
0.10s setup    tests/test_a.py::test_fast
12.00s call     tests/test_a.py::test_slowest
FAILED tests/test_b.py::test_broken - boom
"""


def test_slowest_tests_come_slowest_first() -> None:
    assert ledger.slowest_tests(PYTEST_OUTPUT, 2) == [
        ("tests/test_a.py::test_slowest", 12.0),
        ("tests/test_b.py::test_slow", 2.5),
    ]


def test_a_test_that_failed_then_passed_is_flaky() -> None:
    assert ledger.flaky_tests(PYTEST_OUTPUT) == ["tests/test_a.py::test_fast"]


def test_a_rerun_summary_line_marks_a_flaky_test() -> None:
    summary = (
        "RERUN tests/test_a.py::test_fast\n"
        "RERUN tests/test_b.py::test_broken\n"
        "FAILED tests/test_b.py::test_broken\n"
    )
    assert ledger.flaky_tests(summary) == ["tests/test_a.py::test_fast"]


def test_seconds_are_shown_in_minutes_from_sixty() -> None:
    assert ledger.seconds_shown(3.24) == "3.2 s"
    assert ledger.seconds_shown(125) == "2 min 05 s"


def test_a_run_is_appended_to_the_ledger(tmp_path: Path) -> None:
    path = tmp_path / ledger.LEDGER_PATH
    path.parent.mkdir(parents=True)
    path.write_text("# Ledger\n", encoding="utf-8")
    run = ledger.Run([("backend pytest", 61.0)], [("t::slow", 3.0)], ["t::flaky"])
    assert ledger.append_run(tmp_path, run, "release/v1", datetime.date(2026, 11, 29))
    text = path.read_text(encoding="utf-8")
    assert "## Runs" in text
    assert "### 2026-11-29 · release/v1" in text
    assert "| backend pytest | 1 min 01 s |" in text
    assert "- 3.0 s `t::slow`" in text
    assert "- `t::flaky`" in text


def test_a_repo_without_ledger_gets_nothing(tmp_path: Path) -> None:
    assert not ledger.append_run(tmp_path, ledger.Run(), "x", datetime.date(2026, 11, 29))
    assert not (tmp_path / ledger.LEDGER_PATH).exists()


def _repo_with_marker(root: Path, marker: str) -> None:
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / "test_x.py").write_text(f"@pytest.mark.quarantine({marker})\ndef test_x(): ...\n")
    subprocess.run(["git", "add", "."], cwd=root, check=True)


TODAY = datetime.date(2026, 11, 29)


def test_an_expired_quarantine_fails_the_check(tmp_path: Path) -> None:
    _repo_with_marker(tmp_path, 'until="2026-11-28", reason="flaky"')
    assert quarantine.quarantine_problems(tmp_path, TODAY) == [
        "test_x.py:1: quarantine expired on 2026-11-28"
    ]


def test_a_quarantine_within_a_fortnight_passes(tmp_path: Path) -> None:
    _repo_with_marker(tmp_path, 'until="2026-12-13", reason="flaky"')
    assert quarantine.quarantine_problems(tmp_path, TODAY) == []


def test_a_quarantine_beyond_a_fortnight_fails(tmp_path: Path) -> None:
    _repo_with_marker(tmp_path, 'until="2026-12-14"')
    assert "more than 14 days" in quarantine.quarantine_problems(tmp_path, TODAY)[0]


def test_a_quarantine_without_date_fails(tmp_path: Path) -> None:
    _repo_with_marker(tmp_path, 'reason="flaky"')
    assert "needs until" in quarantine.quarantine_problems(tmp_path, TODAY)[0]
