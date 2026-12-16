"""The Session line of tickets, claude alone, gets its agy part from `ion repo update`."""

from pathlib import Path

from ion_repo import session_runners, tracker

TICKET = """# acme#T-01 · First
- **Type**: task
- **Effort**: S · **Owner**: — · **Due**: —
{line}
- **Origin**: test
"""


def _folder(tmp_path: Path, line: str) -> Path:
    tickets = tmp_path / tracker.TICKETS_DIR
    tickets.mkdir(parents=True)
    (tickets / "acme-T-01-first.md").write_text(TICKET.format(line=line), encoding="utf-8")
    return tmp_path


def _line(root: Path) -> str:
    text = (root / tracker.TICKETS_DIR / "acme-T-01-first.md").read_text(encoding="utf-8")
    return next(one for one in text.splitlines() if "**Session**" in one)


def test_claude_only_lines_name_both_runners_and_keep_the_branch(tmp_path: Path) -> None:
    root = _folder(tmp_path, "- **Session**: opus high, fix/first")

    assert len(session_runners.migrate(root)) == 1
    assert _line(root) == "- **Session**: claude opus high · agy gemini-4-neon high, fix/first"


def test_a_line_without_a_model_is_sonnet_and_free_text_stays(tmp_path: Path) -> None:
    root = _folder(tmp_path, "- **Session**: medium")

    session_runners.migrate(root)

    assert _line(root) == "- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium"


def test_a_note_in_brackets_after_the_effort_stays(tmp_path: Path) -> None:
    root = _folder(tmp_path, "- **Session**: opus low (new interface)")

    session_runners.migrate(root)

    assert _line(root) == "- **Session**: claude opus low · agy gemini-4-neon low (new interface)"


def test_a_line_already_naming_both_runners_is_left_alone(tmp_path: Path) -> None:
    line = "- **Session**: claude sonnet high · agy gemini-4-carbon low"
    root = _folder(tmp_path, line)

    assert session_runners.migrate(root) == []
    assert _line(root) == line
