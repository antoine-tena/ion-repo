import subprocess
from pathlib import Path

from ion_repo.charter.ratchets import instructions_size
from ion_repo.charter.repo import Repo


def test_only_an_instruction_file_over_the_ceiling_counts_at_any_depth(tmp_path: Path) -> None:
    (tmp_path / "back").mkdir()
    (tmp_path / "CLAUDE.md").write_text("é" * 5000)  # 10 000 bytes: at the ceiling
    (tmp_path / "back" / "CLAUDE.md").write_text("x" * 10_001)
    (tmp_path / "README.md").write_text("x" * 20_000)
    (tmp_path / "charter.toml").write_text("")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)

    found = instructions_size(Repo(tmp_path, {}), {"files": ["CLAUDE.md", "**/CLAUDE.md"]})

    assert found == (1, [" 10001  back/CLAUDE.md"])
