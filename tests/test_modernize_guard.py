"""A modernize commit keeps to its places and their tests (ion-repo#T-204, O11)."""

from pathlib import Path

import pytest
from modernize_repo import NAMED, RULE, commit, git, make_repo

from ion_repo import cli
from ion_repo.modernize import guard

PLACE = "src/demo/app.py"


def _branch(tmp_path: Path, name: str = "chore/modernize-bare-except") -> Path:
    root = make_repo(tmp_path)
    git(root, "switch", "-q", "-c", name)
    return root


def _flagged(root: Path) -> list[str]:
    return [path for scope in guard.review(root) for path in scope.flagged]


def test_the_places_their_tests_and_what_goes_with_them_are_in_scope(tmp_path: Path) -> None:
    root = _branch(tmp_path)
    commit(
        root,
        f"fix: name the exception\n\n{RULE}",
        {
            PLACE: NAMED,
            "tests/test_app.py": "def test_read():\n    assert 1\n",
            "tests/test_reading.py": "from demo.app import read\n",
            "tests/conftest.py": "",
            "src/demo/errors.py": "class ReadError(Exception): ...\n",
            "waivers.toml": "",
            "docs/backlog/done.md": "closed\n",
        },
    )

    [scope] = guard.review(root)

    assert scope.rules == (RULE,)
    assert scope.flagged == ()


def test_what_is_beyond_them_is_flagged(tmp_path: Path) -> None:
    root = _branch(tmp_path)
    commit(
        root,
        f"fix: name the exception\n\n{RULE}",
        {
            PLACE: NAMED,
            "src/demo/other.py": "def other():\n    return 3\n",
            # A test of a neighbour module of the same package is not a test of the place.
            "tests/test_neighbour.py": "from demo import other\n",
            "docs/notes.md": "notes\n",
        },
    )

    assert sorted(_flagged(root)) == [
        "docs/notes.md",
        "src/demo/other.py",
        "tests/test_neighbour.py",
    ]


def test_commits_are_judged_one_by_one(tmp_path: Path) -> None:
    root = _branch(tmp_path)
    commit(root, "test: pin what read does", {"tests/test_app.py": "def test_read(): ...\n"})
    commit(root, f"fix: name the exception\n\n{RULE}", {PLACE: NAMED})
    commit(root, "chore: and this", {"src/demo/other.py": "x = 1\n"})

    # On a modernize branch every commit is held to its rule; after the fix the rule names no
    # place any more, so each is judged against the places it had just before.
    scopes = guard.review(root)

    assert [scope.flagged for scope in scopes] == [(), (), ("src/demo/other.py",)]


def test_elsewhere_only_commits_citing_a_rule_are_modernize_commits(tmp_path: Path) -> None:
    root = _branch(tmp_path, "feat/anything")
    commit(root, "feat: other", {"src/demo/other.py": "x = 1\n"})
    commit(root, "docs: the README wording", {"README.md": "# demo\n"})
    assert guard.review(root) == []

    commit(root, f"fix: name the exception\n\n{RULE}", {PLACE: NAMED, "extra/x.py": "y = 1\n"})

    assert _flagged(root) == ["extra/x.py"]


def test_a_location_gives_its_file() -> None:
    assert guard.place_path("src/a.py:12") == "src/a.py"
    assert guard.place_path("Containerfile (no USER)") == "Containerfile"
    assert guard.place_path("docs/") == "docs"


def test_cli_guard_fails_while_a_file_is_flagged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _branch(tmp_path)
    commit(root, f"fix: {RULE}", {PLACE: NAMED, "src/demo/other.py": "x = 1\n"})
    monkeypatch.chdir(root)
    monkeypatch.setattr("sys.argv", ["ion-repo", "modernize", "guard"])

    with pytest.raises(SystemExit) as exit_request:
        cli.main()

    assert exit_request.value.code
    assert "src/demo/other.py" in capsys.readouterr().out
