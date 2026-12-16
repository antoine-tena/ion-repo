"""`ion-repo-ci`, the public satellite exported from the private ion-repo (ion-repo#T-482)."""

import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml

from ion_repo import ci_export

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def satellite(tmp_path_factory: pytest.TempPathFactory) -> Path:
    dest = tmp_path_factory.mktemp("satellite") / "ion-repo-ci"
    ci_export.export(ROOT, dest, "v0.5.0")
    return dest


def test_the_satellite_carries_the_workflows_actions_and_engine(satellite: Path) -> None:
    for name in ci_export.CI_WORKFLOWS:
        assert (satellite / ".github/workflows" / f"{name}.yml").is_file()
    for name in ci_export.CI_ACTIONS:
        assert (satellite / "actions" / name / "action.yml").is_file()
    assert (satellite / "src/ion_repo/charter/cli.py").is_file()
    assert (satellite / "LICENSE").read_text().startswith("MIT License")
    project = tomllib.loads((satellite / "pyproject.toml").read_text())["project"]
    assert project["name"] == "ion-repo-ci"
    assert project["version"] == "0.5.0"
    assert set(project["scripts"]) == {"charter", "charte"}
    # What needs the whole tool, so the private repository, is not exported.
    assert not (satellite / ".github/workflows/bot.yml").exists()
    assert not (satellite / ".github/workflows/score.yml").exists()
    assert not (satellite / "src/ion_repo/cli.py").exists()


def test_no_exported_file_reads_the_private_repository(satellite: Path) -> None:
    for path in [*satellite.glob(".github/workflows/*.yml"), *satellite.glob("actions/*/*.yml")]:
        text = path.read_text()
        assert "antoine-tena/ion-repo@" not in text, path
        assert "repository: antoine-tena/ion-repo\n" not in text, path
        assert "./.ion-repo/" not in text, path


def test_every_exported_workflow_is_a_reusable_one(satellite: Path) -> None:
    for name in ci_export.CI_WORKFLOWS:
        workflow = yaml.safe_load((satellite / ".github/workflows" / f"{name}.yml").read_text())
        assert "workflow_call" in (workflow.get(True) or workflow.get("on")), name


def test_the_exported_engine_imports_with_nothing_of_ion_repo(
    satellite: Path, tmp_path: Path
) -> None:
    """Every module the `charter` command imports is in the satellite: with ion-repo's own `src`
    off the path, they all come from the exported folder."""
    src = str(satellite / "src")
    script = (
        f"import sys; sys.path[:] = [p for p in sys.path if p != {str(ROOT / 'src')!r}]; "
        f"sys.path.insert(0, {src!r}); "
        "import ion_repo.charter.cli; "
        "mine = [m for n, m in sys.modules.items() if n.split('.')[0] == 'ion_repo']; "
        f"assert mine and all(m.__file__.startswith({src!r}) for m in mine), mine"
    )
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, cwd=tmp_path, check=False
    )
    assert result.returncode == 0, result.stderr


def test_an_existing_folder_is_never_overwritten(tmp_path: Path) -> None:
    (tmp_path / "x").write_text("mine")
    with pytest.raises(FileExistsError):
        ci_export.export(ROOT, tmp_path, "v0.5.0")


def test_the_satellite_s_commit_is_recorded_in_the_pin_table(tmp_path: Path) -> None:
    copier = tmp_path / "copier.yml"
    copier.write_text("a: 1\n\nci_pins:\n  type: yaml\n  when: false\n  default: {}\n\nb: 2\n")

    ci_export.record_pin(copier, "v0.5.0-rc.1", "a" * 40)
    ci_export.record_pin(copier, "v0.5.0", "b" * 40)
    ci_export.record_pin(copier, "v0.5.0", "c" * 40)

    loaded = yaml.safe_load(copier.read_text())
    assert loaded["ci_pins"]["default"] == {"v0.5.0-rc.1": "a" * 40, "v0.5.0": "c" * 40}
    assert loaded["a"] == 1 and loaded["b"] == 2
    assert loaded["ci_pins"]["when"] is False
