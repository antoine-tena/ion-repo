"""The session start reads the CI verdict from a cache that a detached process refreshes
(ion-repo#T-181): it never waits for GitHub."""

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

HOOK_PATH = Path(__file__).resolve().parent.parent / "plugins/repo/hooks/session_start.py"
RED_RUN = {
    "workflowName": "kiln",
    "status": "completed",
    "conclusion": "failure",
    "displayTitle": "fix: x",
    "url": "https://github.com/o/r/actions/runs/1",
}
subprocess_run = subprocess.run


def load_hook() -> ModuleType:
    spec = importlib.util.spec_from_file_location("session_start", HOOK_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


@pytest.fixture
def hook(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    module = load_hook()
    monkeypatch.setattr(module, "CI_CACHE_DIR", tmp_path / "cache")
    return module


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "commit", "-q", "--allow-empty", "-m", "first")
    git(root, "update-ref", "refs/remotes/origin/develop", "HEAD")
    return root


@pytest.fixture
def spawned(hook: ModuleType, monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """The background processes asked for, not started."""
    calls: list[dict[str, Any]] = []
    fake = SimpleNamespace(**vars(subprocess))
    fake.Popen = lambda command, **kw: calls.append({"command": command, **kw})
    # The hook's own view of the module: git still runs, through the real `Popen`.
    fake.run = subprocess_run
    monkeypatch.setattr(hook, "subprocess", fake)
    return calls


def test_the_start_asks_github_in_a_detached_process(
    hook: ModuleType, repo: Path, spawned: list[dict[str, Any]]
) -> None:
    assert hook.cached_red_ci(repo) == ""  # nothing known yet

    [call] = spawned
    assert call["command"][-2:] == [hook.CI_REFRESH, str(repo)]
    assert call["start_new_session"] is True
    # A pipe left open to the child would hold the hook's caller until GitHub answers.
    assert {call["stdin"], call["stdout"], call["stderr"]} == {subprocess.DEVNULL}


def test_the_refreshed_verdict_is_said_until_it_expires(
    hook: ModuleType,
    repo: Path,
    spawned: list[dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(hook, "red_ci", lambda root: "The CI of `develop` is red: x")
    hook.refresh_ci(repo)

    assert hook.cached_red_ci(repo) == "The CI of `develop` is red: x"
    assert len(spawned) == 1  # refreshed for the next session all the same

    later = time.time() + hook.CI_CACHE_SECONDS + 1
    monkeypatch.setattr(hook.time, "time", lambda: later)
    assert hook.cached_red_ci(repo) == ""


def test_a_worktree_reads_the_verdict_of_its_repo(
    hook: ModuleType,
    repo: Path,
    spawned: list[dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(hook, "red_ci", lambda root: "red")
    hook.refresh_ci(repo)
    git(repo, "worktree", "add", "-q", "../tree", "-b", "other")

    assert hook.cached_red_ci(repo.parent / "tree") == "red"


@pytest.mark.parametrize("content", ["", "not json", "[]", '{"at": "x", "said": 3}'])
def test_an_unreadable_cache_says_nothing(
    hook: ModuleType, repo: Path, spawned: list[dict[str, Any]], content: str
) -> None:
    path = hook.ci_cache(repo)
    path.parent.mkdir(parents=True)
    path.write_text(content)

    assert hook.cached_red_ci(repo) == ""


def test_the_local_ci_and_the_opt_out_need_no_background_process(
    hook: ModuleType, repo: Path, spawned: list[dict[str, Any]]
) -> None:
    git(repo, "notes", "--ref=ci", "add", "-m", "kiln ci: failure", "HEAD")
    git(repo, "config", "statusline.ci", "local")
    assert hook.cached_red_ci(repo).startswith("The CI of `develop` is red: `ion repo ci`")

    git(repo, "config", "statusline.ci", "false")
    assert hook.cached_red_ci(repo) == ""
    assert spawned == []


def test_the_hook_does_not_wait_for_a_slow_gh(tmp_path: Path, repo: Path) -> None:
    """End to end: a `gh` that takes seconds is waited for by the background process only."""
    (repo / "charter.toml").write_text("")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(f"#!/bin/sh\nsleep 2\ncat <<'END'\n{json.dumps([RED_RUN])}\nEND\n")
    gh.chmod(0o755)
    # `gh run view` answers the same list: not a job, so a failure of the code.
    ion = bin_dir / "ion"  # the machine's would ask for late tools over the network
    ion.write_text("#!/bin/sh\nexit 1\n")
    ion.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "XDG_STATE_HOME": str(tmp_path / "state"),
    }

    def start() -> str:
        return subprocess.run(
            [sys.executable, str(HOOK_PATH)],
            input=json.dumps({"cwd": str(repo), "source": "startup"}),
            capture_output=True,
            text=True,
            env=env,
            check=True,
            timeout=30,
        ).stdout

    assert "is red" not in start()  # GitHub has not answered yet

    cache = tmp_path / "state" / "ion-repo" / "ci"
    deadline = time.monotonic() + 20
    while not list(cache.glob("*.json")) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert "The CI of `develop` is red: kiln" in start()
