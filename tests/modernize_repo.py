"""A repo with one gap of the grid, and a fake `gh` and `claude` that only record and obey."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

RULE = "BARE-EXCEPT"
BARE = "def read():\n    try:\n        return 1\n    except:\n        return 0\n"
NAMED = BARE.replace("except:", "except ValueError:")
FILES = {
    "pyproject.toml": '[project]\nname = "demo"\nversion = "0.1.0"\n',
    "src/demo/app.py": BARE,
    "src/demo/other.py": "def other():\n    return 2\n",
    "tests/test_app.py": "def test_read():\n    assert True\n",
}

FAKE_GH = """
import json, os, sys
with open(os.environ["FAKE_GH_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
command = sys.argv[1:3]
if command == ["issue", "list"]:
    print(os.environ.get("FAKE_GH_ISSUES", "[]"))
elif command in (["issue", "create"], ["pr", "create"]):
    print("https://github.test/demo/1")
sys.exit(int(command[0] in os.environ.get("FAKE_GH_FAILS", "").split()))
"""

FAKE_CLAUDE = """
import json, os, subprocess, sys
from pathlib import Path
with open(os.environ["FAKE_CLAUDE_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
action = os.environ.get("FAKE_CLAUDE", "fix")
git = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True)
app = Path("src/demo/app.py")
if action == "fail":
    print(json.dumps({"is_error": True, "result": "usage limit reached"}))
    sys.exit(1)
if action in ("fix", "outside", "uncommitted"):
    app.write_text(app.read_text().replace("except:", "except ValueError:"))
if action == "half":
    app.write_text(app.read_text() + "# looked at\\n")
if action == "outside":
    Path("src/demo/other.py").write_text("def other():\\n    return 3\\n")
if action == "waive":
    Path("waivers.toml").write_text(
        '[[waiver]]\\nrule = "BARE-EXCEPT"\\nreason = "no"\\nby = "Test"\\n'
        'since = 2026-01-01\\nuntil = "never"\\n'
    )
if action in ("fix", "outside", "half", "waive"):
    git("add", "--all")
    git("commit", "-q", "-m", "fix: name the exception", "-m", "BARE-EXCEPT")
usage = {"input_tokens": 10, "cache_read_input_tokens": 200, "output_tokens": 5}
print(json.dumps({"result": "Done.\\nPATTERN: Name the exception.", "usage": usage}))
"""


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=True
    ).stdout.strip()


def commit(root: Path, message: str, files: dict[str, str]) -> str:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git(root, "add", "--all")
    git(root, "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD")


def make_repo(folder: Path, name: str = "demo") -> Path:
    """On `develop`, pushed to a bare origin beside it."""
    root = folder / name
    root.mkdir(parents=True)
    git(root, "init", "-q", "-b", "develop")
    commit(root, "start", FILES)
    origin = folder / f"{name}.git"
    git(folder, "init", "-q", "--bare", str(origin))
    git(root, "remote", "add", "origin", str(origin))
    git(root, "push", "-q", "-u", "origin", "develop")
    return root


class Fakes:
    """`gh` and `claude` first on PATH, each call recorded."""

    def __init__(self, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        bin_dir = folder / "bin"
        bin_dir.mkdir()
        for name, source in (("gh", FAKE_GH), ("claude", FAKE_CLAUDE)):
            (bin_dir / name).write_text(f"#!{sys.executable}\n{source}")
            (bin_dir / name).chmod(0o755)
            monkeypatch.setenv(f"FAKE_{name.upper()}_LOG", str(folder / f"{name}.log"))
        self.folder = folder
        monkeypatch.setenv("PATH", f"{bin_dir}:{Path('/usr/bin')}:/bin")

    def calls(self, name: str) -> list[list[str]]:
        log = self.folder / f"{name}.log"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
