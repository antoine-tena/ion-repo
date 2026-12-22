"""The score `ion repo update` shows before and after (ion-repo#T-194), and what stays offline."""

import socket
from dataclasses import replace
from pathlib import Path

import pytest
from ion_score.model import Rule, load_rules
from ion_score.score import score_repo

from ion_repo import cli, quality_sheet, tool_update, update_score
from ion_repo.shell import KilnError

README_RULE = "README"


def rules_of(*ids: str, since: str = "0.4.1") -> list[Rule]:
    by_id = {rule.id: rule for rule in load_rules()}
    return [replace(by_id[one], since=since, applies=()) for one in ids]


def a_met_and_an_unmet_rule(root: Path) -> tuple[str, str]:
    """Two real rules of the grid that a repo holding only a `.gitignore` answers differently."""
    report = score_repo(root, [replace(rule, applies=()) for rule in load_rules()])
    met = next(found.rule for found in report.findings if found.status == "pass")
    unmet = next(found.rule for found in report.findings if found.status == "fail")
    return met, unmet


def test_only_rules_after_the_repo_version_are_new() -> None:
    rule = load_rules()[0]
    assert update_score._is_newer(replace(rule, since="0.4.5"), "v0.4.4")
    assert not update_score._is_newer(replace(rule, since="0.4.5"), "v0.4.5-rc.1")
    assert not update_score._is_newer(replace(rule, since="0.4.5"), "abc1234")


def test_a_drop_from_new_rules_is_shown_and_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".gitignore").write_text(".env\n")
    met, unmet = a_met_and_an_unmet_rule(tmp_path)
    grid = [*rules_of(met), *rules_of(unmet, since="0.9.0")]
    monkeypatch.setattr(update_score, "load_rules", lambda: grid)

    update_score.compare(tmp_path, update_score.measure(tmp_path, "v0.4.1"))

    out = capsys.readouterr().out
    assert "ion repo score: 100/100 → 50/100" in out
    assert f"Rules new since v0.4.1 that apply here: {unmet} (to close)" in out


def test_a_drop_the_grid_does_not_explain_stops_the_update(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "README.md").write_text("# x\n")
    rule = replace(
        load_rules()[0],
        level="adopt",
        since="0.4.1",
        applies=(),
        detector={"kind": "file", "paths": ["README.md"]},
    )
    monkeypatch.setattr(update_score, "load_rules", lambda: [rule])
    baseline = update_score.measure(tmp_path, "v0.4.1")
    assert baseline is not None and baseline.report.score == 100
    (tmp_path / "README.md").unlink()  # what a bad update would do

    with pytest.raises(KilnError, match=f"100 → 0.*{rule.id}"):
        update_score.compare(tmp_path, baseline)


def test_a_grid_that_cannot_score_never_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(*_: object) -> None:
        raise ValueError("boom")

    monkeypatch.setattr(update_score, "score_repo", broken)
    update_score.compare(tmp_path, update_score.measure(tmp_path, "v0.4.1"))
    assert "not measured before" in capsys.readouterr().out


def test_score_works_offline_and_says_how_old_its_data_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_network(*_: object, **__: object) -> None:
        raise OSError("offline")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    (tmp_path / "README.md").write_text("# x\n")
    monkeypatch.setattr("sys.argv", ["ion-repo", "score", str(tmp_path)])
    cli.main()
    assert "Ion standard checked on 20" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("styled", "options", "is_drawn"),
    [(True, [], True), (False, [], False), (True, ["--badge"], False)],
)
def test_the_ion_stands_above_the_score_of_a_terminal_report_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    styled: bool,
    options: list[str],
    is_drawn: bool,
) -> None:
    shown: list[str] = []
    monkeypatch.setattr("ion_repo.banner.show_banner", lambda action, root: shown.append(action))
    monkeypatch.setattr("ion_score.ui.is_styled", lambda stream=None: styled)
    monkeypatch.setattr("ion_repo.dev.menu.is_interactive", lambda: False)
    (tmp_path / "README.md").write_text("# x\n")
    monkeypatch.setattr("sys.argv", ["ion-repo", "score", str(tmp_path), *options])

    cli.main()

    assert shown == (["score"] if is_drawn else [])


def test_new_rules_are_counted_once_and_kept_for_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[str] = []
    monkeypatch.setattr(tool_update, "latest_release", lambda: "v9.0.0")
    monkeypatch.setattr(tool_update, "installed_version", lambda: "v0.4.1")

    def count(tag: str) -> int:
        asked.append(tag)
        return 12

    monkeypatch.setattr(quality_sheet, "new_rules_in", count)
    state: dict[str, object] = {}

    tool_update.newer_release(state, 100_000.0)
    tool_update.newer_release(state, 100_001.0)

    assert state["new_rules"] == 12 and asked == ["v9.0.0"]


def test_the_announced_rules_beyond_this_tool_are_the_new_ones(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    here = sum(rule.is_scored for rule in load_rules())
    notes = tmp_path / "CHANGELOG.md"
    notes.write_text(f"## v9.0.0 — x\n- Quality sheet: {here + 12} scored rules, …\n")
    monkeypatch.setattr(quality_sheet, "CHANGELOG_URL", notes.as_uri() + "?{tag}")
    assert quality_sheet.new_rules_in("v9.0.0") == 12
