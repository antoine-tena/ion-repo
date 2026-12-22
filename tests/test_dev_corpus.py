"""What `ion repo dev` missed on a corpus of public repos (`docs/dev-detection.md`): one made-up
tree per miss."""

from pathlib import Path

import pytest

from ion_repo.dev.processes import dev_processes
from ion_repo.stack import Command


def lay(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


@pytest.mark.parametrize("pattern", [".", "./", "/elsewhere/*", "./packages/*", ""])
def test_a_workspace_pattern_naming_the_root_does_not_crash(tmp_path: Path, pattern: str) -> None:
    lay(
        tmp_path,
        {
            "package.json": f'{{"workspaces": ["{pattern}"], "scripts": {{"dev": "vite"}}}}',
            "packages/ui/package.json": "{}",
        },
    )

    assert dev_processes(tmp_path) == [Command("dev", ".", ("npm", "run", "dev"))]
