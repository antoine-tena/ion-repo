import subprocess
from pathlib import Path

from ion_repo.charter.seed import SEEDED_NOTE, seed_new_ratchets

OLD_CHARTER = """[ratchets.kept]
id = "FILE-SIZE"
rule = "file-size"
files = ["src/*.py"]
budget = 0
"""
NEW_RATCHET = """
[ratchets.file-size]
id = "FILE-SIZE"
files = ["src/*.py"]
budget = 0
"""


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


def repo_with_two_long_files(root: Path) -> None:
    (root / "src").mkdir()
    for name in ("a.py", "b.py"):
        (root / "src" / name).write_text("x = 1\n" * 301)
    (root / "charter.toml").write_text(OLD_CHARTER.replace("budget = 0", "budget = 2"))
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-qm", "init")


def test_a_ratchet_the_update_adds_starts_at_the_debt_found(tmp_path: Path) -> None:
    repo_with_two_long_files(tmp_path)
    charter = tmp_path / "charter.toml"
    charter.write_text(charter.read_text() + NEW_RATCHET)

    assert seed_new_ratchets(tmp_path) == ["file-size: 2"]

    text = charter.read_text()
    assert text.endswith(f'files = ["src/*.py"]\n{SEEDED_NOTE}\nbudget = 2\n')
    assert text.startswith(OLD_CHARTER.replace("budget = 0", "budget = 2"))


def test_a_ratchet_already_committed_keeps_its_budget(tmp_path: Path) -> None:
    repo_with_two_long_files(tmp_path)
    charter = tmp_path / "charter.toml"
    charter.write_text(OLD_CHARTER)  # lowered by hand below the debt: the check says so

    assert seed_new_ratchets(tmp_path) == []
    assert charter.read_text() == OLD_CHARTER


def test_a_charter_in_conflict_is_left_to_the_person(tmp_path: Path) -> None:
    repo_with_two_long_files(tmp_path)
    charter = tmp_path / "charter.toml"
    conflicted = "<<<<<<< before updating\nbudget = 2\n=======\n" + NEW_RATCHET + ">>>>>>> after\n"
    charter.write_text(conflicted)

    assert seed_new_ratchets(tmp_path) == []
    assert charter.read_text() == conflicted
