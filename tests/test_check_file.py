"""The lint after each edit: a change made in two edits (an import added, its use next) must
not be reported as an error in between (ion-repo#T-446)."""

import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from test_agent_hooks import run_hook, write_call


def install(root: Path, relative: str, script: str) -> None:
    tool = root / relative
    tool.parent.mkdir(parents=True)
    tool.write_text(script)
    tool.chmod(0o755)


@pytest.fixture
def python_repo(tmp_path: Path) -> Path:
    """The real ruff, with `RUF100` on: a `noqa` must not become "unused" for the hook."""
    ruff = Path(sys.executable).parent / "ruff"
    install(tmp_path, ".venv/bin/ruff", f'#!/bin/sh\nexec "{ruff}" "$@"\n')
    (tmp_path / "ruff.toml").write_text('lint.select = ["E", "F", "RUF100"]\n')
    return tmp_path


@pytest.mark.parametrize(
    "source",
    ["import os\n", "print(os.sep)\n", "import os  # noqa: F401\n"],
    ids=["import before its use", "use before its import", "noqa kept"],
)
def test_half_of_a_python_change_is_not_reported(source: str, python_repo: Path) -> None:
    (python_repo / "a.py").write_text(source)
    result = run_hook("check_file.py", write_call("claude", ["a.py"], python_repo))
    assert (result.returncode, result.stderr) == (0, "")


def test_other_python_errors_are_still_reported(python_repo: Path) -> None:
    (python_repo / "a.py").write_text("import os\nl = 1\n")
    result = run_hook("check_file.py", write_call("claude", ["a.py"], python_repo))
    assert result.returncode == 2
    assert "E741" in result.stderr
    assert "F401" not in result.stderr


def eslint_repo(root: Path, lines: list[str]) -> Path:
    """An `eslint` that prints these findings in its default format."""
    output = "\n".join(["", str(root / "a.ts"), *lines, "", "✖ 9 problems", ""])
    install(root, "node_modules/.bin/eslint", f"#!/bin/sh\ncat <<'END'\n{output}\nEND\nexit 1\n")
    (root / "a.ts").write_text("x\n")
    return root


HALF_DONE = [
    "  1:10  error  'ref' is defined but never used  @typescript-eslint/no-unused-vars",
    "  2:3   error  'computed' is not defined        no-undef",
    "  3:3   error  'Card' is not used               vue/no-unused-components",
    "  4:1   warning  Unexpected console statement   no-console",
]


def test_half_of_a_script_change_is_not_reported(tmp_path: Path) -> None:
    repo = eslint_repo(tmp_path, HALF_DONE)
    result = run_hook("check_file.py", write_call("claude", ["a.ts"], repo))
    assert (result.returncode, result.stderr) == (0, "")


def test_other_script_errors_are_still_reported(tmp_path: Path) -> None:
    repo = eslint_repo(tmp_path, [*HALF_DONE, "  5:1   error  Unexpected var   no-var"])
    result = run_hook("check_file.py", write_call("claude", ["a.ts"], repo))
    assert result.returncode == 2
    assert "no-var" in result.stderr and "a.ts" in result.stderr
    assert "no-unused" not in result.stderr and "no-undef" not in result.stderr
    assert "problems" not in result.stderr


def test_a_broken_linter_is_still_reported(tmp_path: Path) -> None:
    install(tmp_path, "node_modules/.bin/eslint", "#!/bin/sh\necho 'bad config' >&2\nexit 2\n")
    (tmp_path / "a.ts").write_text("x\n")
    result = run_hook("check_file.py", write_call("claude", ["a.ts"], tmp_path))
    assert result.returncode == 2
    assert "bad config" in result.stderr


def edit_in_scored_repo(tmp_path: Path, answers: bool) -> tuple[Path, Path]:
    """Runs the edit hook in a repo with a fake `ion`: the file counting its calls, the cache."""
    repo = tmp_path / "repo"
    repo.mkdir(exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    (repo / "a.py").write_text("x = 1\n")
    if answers:
        (repo / ".copier-answers.yml").write_text("")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    calls = tmp_path / "ion_calls"
    ion = bin_dir / "ion"
    ion.write_text(f"#!/bin/sh\necho called >> '{calls}'\necho '{{\"score\": 94}}'\n")
    ion.chmod(0o755)
    result = run_hook(
        "check_file.py",
        write_call("claude", ["a.py"], repo),
        PATH=f"{bin_dir}:{os.environ['PATH']}",
        XDG_CACHE_HOME=str(tmp_path / "cache"),
    )
    assert result.returncode == 0
    key = hashlib.sha1(os.path.realpath(repo).encode()).hexdigest()[:12]
    return calls, tmp_path / "cache" / "ion-repo" / "score" / key


def test_an_edit_refreshes_the_score_once_a_minute(tmp_path: Path) -> None:
    calls, cache = edit_in_scored_repo(tmp_path, answers=True)
    deadline = time.monotonic() + 10  # the refresh is detached
    while not cache.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert cache.read_text().strip() == "94"

    edit_in_scored_repo(tmp_path, answers=True)
    time.sleep(0.5)
    assert calls.read_text().splitlines() == ["called"]


def test_a_repo_ion_repo_does_not_follow_is_never_scored(tmp_path: Path) -> None:
    calls, cache = edit_in_scored_repo(tmp_path, answers=False)
    time.sleep(0.5)
    assert not calls.exists() and not cache.parent.exists()
