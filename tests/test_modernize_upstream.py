"""What modernize tells ion-repo, only with a yes (ion-repo#T-137, ion-repo#T-204 O12)."""

import json
import shutil
from pathlib import Path

import pytest
from modernize_repo import Fakes, git, make_repo

from ion_repo.modernize import log, upstream
from ion_repo.shell import KilnError


@pytest.fixture(autouse=True)
def fakes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Fakes:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    return Fakes(tmp_path, monkeypatch)


def _twice(rule: str = "BARE-EXCEPT", pattern: str = "name the exception") -> None:
    for _ in range(2):
        log.append(log.Entry(rule=rule, pattern=pattern, repo="secret-client"))


def _say(answer: str) -> upstream.Ask:
    return lambda _prompt: answer


def test_nothing_leaves_without_a_yes(fakes: Fakes, capsys: pytest.CaptureFixture[str]) -> None:
    _twice()

    assert upstream.propose(None) == []
    assert upstream.propose(_say("n")) == []
    assert fakes.calls("gh") == []
    out = capsys.readouterr().out
    assert 'BARE-EXCEPT: "name the exception" (fixed 2 times in 1 repo(s)' in out
    assert "--yes" in out


def test_a_proposal_opens_one_issue_without_the_repos_name(fakes: Fakes) -> None:
    _twice()

    [sent] = upstream.propose(_say("y"))

    assert sent.reached
    create = fakes.calls("gh")[-1]
    assert create[:2] == ["issue", "create"]
    assert "Converter proposal: BARE-EXCEPT (name the exception)" in create
    assert not any("secret-client" in argument for argument in create)
    # Proposed once.
    assert upstream.propose(_say("y")) == []


def test_an_open_proposal_gets_a_thumbs_up_or_a_link(
    fakes: Fakes, monkeypatch: pytest.MonkeyPatch
) -> None:
    title = "Converter proposal: BARE-EXCEPT (name the exception)"
    monkeypatch.setenv("FAKE_GH_ISSUES", json.dumps([{"number": 42, "title": title}]))
    _twice()

    [sent] = upstream.propose(None, yes=True)

    assert sent.message.endswith("added to #42")
    assert "content=+1" in fakes.calls("gh")[-1]
    _twice("SQL-PARAMETERS", "bind the value")
    monkeypatch.setenv("FAKE_GH_FAILS", "issue")
    [link] = upstream.propose(None, yes=True)
    assert not link.reached
    assert "issues/new?title=" in link.message


def test_never_is_kept(fakes: Fakes) -> None:
    _twice()
    assert upstream.propose(_say("v")) == []

    assert upstream.propose(_say("y")) == []
    assert upstream.propose(None, yes=True) == []
    assert fakes.calls("gh") == []


def test_without_gh_a_link_is_given(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _: None)
    _twice()

    [sent] = upstream.propose(None, yes=True)

    assert "open https://github.com/antoine-tena/ion-repo/issues/new?" in sent.message


def test_a_verdict_is_a_tally_with_public_stacks_only(tmp_path: Path, fakes: Fakes) -> None:
    root = make_repo(tmp_path, "secret-client")

    line = upstream.label_line(root, "sql-parameters", 3, 1)

    assert line == "label: SQL-PARAMETERS = 3 confirmed, 1 false positive (stack: python)"
    with pytest.raises(KilnError, match="nothing to confirm"):
        upstream.label_line(root, "BARE-EXCEPT", 1, 0)
    with pytest.raises(KilnError, match="how many places"):
        upstream.label_line(root, "SQL-PARAMETERS", 0, 0)
    assert upstream.verdict(root, "SQL-PARAMETERS", 3, 1, None) is None
    assert fakes.calls("gh") == []


def test_a_verdict_is_a_comment_on_the_rules_issue(
    tmp_path: Path, fakes: Fakes, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = make_repo(tmp_path, "secret-client")
    issues = [{"number": 7, "title": "Grid label: SQL-PARAMETERS"}]
    monkeypatch.setenv("FAKE_GH_ISSUES", json.dumps(issues))

    sent = upstream.verdict(root, "SQL-PARAMETERS", 0, 2, None, yes=True)

    assert sent is not None and sent.reached
    comment = fakes.calls("gh")[-1]
    assert comment[:3] == ["issue", "comment", "7"]
    assert "0 confirmed, 2 false positive" in comment[-1]
    assert not any("secret-client" in argument for argument in comment)


def test_never_is_kept_per_repo(tmp_path: Path, fakes: Fakes) -> None:
    root = make_repo(tmp_path)

    assert upstream.verdict(root, "SQL-PARAMETERS", 1, 0, _say("v")) is None

    assert git(root, "config", "ion-repo.report-labels") == "never"
    assert upstream.verdict(root, "SQL-PARAMETERS", 1, 0, None, yes=True) is None
    assert fakes.calls("gh") == []
