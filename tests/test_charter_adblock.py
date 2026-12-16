"""`adblock-names` ban: no `id`, class, or anchor hidden by ad-blocker filter lists."""

import subprocess
from pathlib import Path

import pytest

from ion_repo.charter.adblock import adblock_names
from ion_repo.charter.cli import check_file
from ion_repo.charter.config import load
from ion_repo.charter.repo import Repo

CHARTER = """
[bans.adblock-names]
id = "ADBLOCK-NAMES"
files = ["frontend/**"]
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "charter.toml").write_text(CHARTER)
    (tmp_path / "frontend/app/pages").mkdir(parents=True)
    return tmp_path


def _check(root: Path) -> list[str]:
    loaded = Repo(root, load(root))
    return adblock_names(loaded, loaded.config["bans"]["adblock-names"])


def test_adhesion_id_is_reported_and_membership_is_not(repo: Path) -> None:
    (repo / "frontend/app/pages/index.vue").write_text(
        "<template>\n"
        '  <section id="adhesion"></section>\n'
        '  <section id="membership"></section>\n'
        "</template>\n"
    )

    failures = _check(repo)
    assert len(failures) == 1
    assert "[ADBLOCK-NAMES]" in failures[0]
    assert 'id="adhesion"' in failures[0]
    assert "membership" not in failures[0]


def test_adblock_classes_and_anchors_are_reported(repo: Path) -> None:
    (repo / "frontend/app/pages/club.tsx").write_text(
        '<section className="hero ad-container">\n'
        '  <div class="section ad-banner"></div>\n'
        '  <div class="section card"></div>\n'
        '  <a href="/club#adhesion">Join</a>\n'
        '  <NuxtLink to="#adhesion">Join</NuxtLink>\n'
        '  <a href="#membership">Ok</a>\n'
        "</section>\n"
    )

    failures = _check(repo)
    assert len(failures) == 1
    out = failures[0]
    assert 'class="ad-container"' in out
    assert 'class="ad-banner"' in out
    assert "club.tsx:4  #adhesion" in out
    assert "club.tsx:5  #adhesion" in out
    assert "card" not in out
    assert "#membership" not in out


def test_justified_line_and_charter_file(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    page = repo / "frontend/app/pages/ok.astro"
    page.write_text('<!-- Adblock: legacy anchor -->\n<section id="adhesion"></section>\n')
    assert _check(repo) == []

    bad = repo / "frontend/app/pages/bad.html"
    bad.write_text('<section id="adhesion"></section>\n')
    assert check_file(Repo(repo, load(repo)), str(bad)) == 1
    assert "[ADBLOCK-NAMES]" in capsys.readouterr().out
