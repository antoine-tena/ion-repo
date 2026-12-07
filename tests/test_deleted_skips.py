"""A file the project owns (`_skip_if_exists`) and deleted stays deleted when the template is
applied again."""

import subprocess
from pathlib import Path

import copier
import pytest

from ion_repo import update
from ion_repo.template import TEMPLATE_SOURCE_VARIABLE

REPO = Path(__file__).resolve().parent.parent
ANSWERS = {
    "size": "tiny",
    "title": "Site",
    "description": "A site",
    "project_type": "site",
    "backend": "none",
    "frontend": "astro",
    "language": "en",
    "team": [],
    "podman": False,
}
ICONS = ("frontend/public/favicon.ico", "frontend/public/favicon.svg")


def commit(root: Path, message: str) -> None:
    for arguments in (["add", "-A"], ["commit", "-qm", message, "--no-verify"]):
        subprocess.run(["git", *arguments], cwd=root, check=True, capture_output=True)


def test_a_deleted_icon_stays_deleted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clone = tmp_path / "template"
    subprocess.run(["git", "clone", "-q", str(REPO), str(clone)], check=True)
    monkeypatch.setenv(TEMPLATE_SOURCE_VARIABLE, str(clone))
    root = tmp_path / "site"
    copier.run_copy(
        str(clone), root, data={**ANSWERS, "name": "site"}, defaults=True, vcs_ref="HEAD"
    )
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    commit(root, "generated")
    for icon in ICONS:
        (root / icon).unlink()
    commit(root, "drop the icons")

    update.apply_template(root, {"language": "fr"})

    assert [icon for icon in ICONS if (root / icon).exists()] == []
