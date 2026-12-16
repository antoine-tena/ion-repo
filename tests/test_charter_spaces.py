"""A file whose name holds spaces or quotes (Copier templates) is listed whole."""

import subprocess
from pathlib import Path

from ion_repo.charter.config import load
from ion_repo.charter.repo import Repo


def test_a_name_with_spaces_and_quotes_is_listed_whole(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "charter.toml").write_text("")
    (tmp_path / "backend").mkdir()
    template = tmp_path / '{% if backend == "django" %}.jinja'
    template.write_text("a = 1\n")

    listed = Repo(tmp_path, load(tmp_path)).tracked([])

    assert sorted(listed) == [tmp_path / "charter.toml", template]
