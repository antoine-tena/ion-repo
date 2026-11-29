"""`done.md` keeps the current month; earlier months go to `done/YYYY-MM.md` (ion-repo#94)."""

from datetime import date
from pathlib import Path

from ion_repo import done_archive

INTRO = "# Done\n\nThe closed tickets, most recent first.\n"
TODAY = date(2026, 12, 3)


def write_log(root: Path, entries: list[str]) -> Path:
    log = root / "docs/backlog/done.md"
    log.parent.mkdir(parents=True)
    log.write_text(INTRO + "\n" + "\n".join(entries) + "\n")
    return log


def test_past_months_move_and_the_current_one_stays(tmp_path: Path) -> None:
    log = write_log(
        tmp_path,
        [
            "- **2026-12-02** · shop#T-09 · Now — a (b) · opened 2026-12-01",
            "- **2026-11-29** · shop#T-08 · Before — a (b) · opened 2026-11-20",
            "  second line of the same entry",
            "- **2026-10-05** · shop#T-01 · Older — a (b) · opened 2026-10-01",
        ],
    )

    assert done_archive.archive(tmp_path, TODAY) == ["2026-10", "2026-11"]

    kept = log.read_text()
    assert "T-09" in kept and "T-08" not in kept and "T-01" not in kept
    assert "Earlier months: [done/](done/)." in kept
    november = (tmp_path / "docs/backlog/done/2026-11.md").read_text()
    assert november.startswith("# Done · 2026-11\n")
    assert "T-08" in november and "second line of the same entry" in november
    assert "T-01" in (tmp_path / "docs/backlog/done/2026-10.md").read_text()


def test_a_second_run_changes_nothing(tmp_path: Path) -> None:
    log = write_log(tmp_path, ["- **2026-11-29** · shop#T-08 · Before — a · opened 2026-11-20"])
    done_archive.archive(tmp_path, TODAY)
    before = (log.read_text(), (tmp_path / "docs/backlog/done/2026-11.md").read_text())

    assert done_archive.archive(tmp_path, TODAY) == []

    assert before == (log.read_text(), (tmp_path / "docs/backlog/done/2026-11.md").read_text())


def test_an_entry_already_in_the_month_file_is_not_written_twice(tmp_path: Path) -> None:
    entry = "- **2026-11-29** · shop#T-08 · Before — a · opened 2026-11-20"
    write_log(tmp_path, [entry])
    month = tmp_path / "docs/backlog/done/2026-11.md"
    month.parent.mkdir()
    month.write_text(f"# Done · 2026-11\n\n{entry}\n")

    done_archive.archive(tmp_path, TODAY)

    assert month.read_text().count("T-08") == 1


def test_closed_text_reads_the_log_and_every_month(tmp_path: Path) -> None:
    write_log(tmp_path, ["- **2026-11-29** · shop#T-08 · Before — a · opened 2026-11-20"])
    done_archive.archive(tmp_path, TODAY)

    assert "shop#T-08" in done_archive.closed_text(tmp_path)


def test_no_log_means_nothing_to_move(tmp_path: Path) -> None:
    assert done_archive.archive(tmp_path, TODAY) == []
