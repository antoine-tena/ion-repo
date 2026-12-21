"""Checks for the VS Code extension under editors/vscode/."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
VSCODE_DIR = ROOT / "editors" / "vscode"


def test_vscode_manifest_and_entry_point() -> None:
    manifest = json.loads((VSCODE_DIR / "package.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "ion-repo"
    assert (VSCODE_DIR / manifest["main"]).is_file()
    commands = {c["command"] for c in manifest["contributes"]["commands"]}
    assert {
        "ionRepo.refreshScore",
        "ionRepo.fixRule",
        "ionRepo.fixAll",
        "ionRepo.openDocs",
        "ionRepo.showOutput",
    } <= commands


def test_vscode_extension_unit_tests() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed")
    result = subprocess.run(
        [node, "--test", "test/parser.test.js", "test/diagnostics.test.js"],
        cwd=VSCODE_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
