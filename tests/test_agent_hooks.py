"""The `repo` hooks protect in Claude Code, Codex and agy. Payload shapes as captured from
codex-cli 0.177.4 and agy 1.5.32 on 16 December 2026."""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

HOOKS = Path(__file__).resolve().parent.parent / "plugins/repo/hooks"
AGENTS = ("claude", "codex", "agy")


def shell_call(agent: str, command: str, cwd: Path) -> dict[str, Any]:
    if agent == "agy":
        call = {"name": "run_command", "args": {"CommandLine": command}}
        return {"hookEventName": "PreToolUse", "cwd": str(cwd), "toolCall": call}
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
    return {**payload, "turn_id": "01"} if agent == "codex" else payload


def write_call(agent: str, names: list[str], cwd: Path) -> dict[str, Any]:
    """Codex writes several files in one patch; the others one file per call."""
    if agent == "codex":
        body = "".join(f"*** Add File: {name}\n+x = 1\n" for name in names)
        patch = f"*** Begin Patch\n{body}*** End Patch"
        return {**shell_call(agent, patch, cwd), "tool_name": "apply_patch"}
    path = str(cwd / names[-1])
    if agent == "agy":
        call = {"name": "write_file", "args": {"Path": path, "Content": "x = 1\n"}}
        return {"hookEventName": "PreToolUse", "cwd": str(cwd), "toolCall": call}
    return {"tool_name": "Write", "tool_input": {"file_path": path}, "cwd": str(cwd)}


def run_hook(
    script: str, payload: dict[str, Any], cwd: Path = HOOKS, **env: str
) -> subprocess.CompletedProcess[str]:
    """`cwd`: agy starts a plugin's hooks in the plugin's folder, never in the repo."""
    return subprocess.run(
        [sys.executable, str(HOOKS / script)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        cwd=cwd,
        env={**os.environ, **env},
    )


def assert_refused(agent: str, result: subprocess.CompletedProcess[str], word: str) -> None:
    """agy only reads a refusal on exit 0; Claude Code and Codex read exit 2 and stderr."""
    if agent == "agy":
        assert result.returncode == 0, result.stderr
        answer = json.loads(result.stdout)
        assert set(answer) == {"decision", "reason"}
        assert answer["decision"] == "deny"
        assert word in answer["reason"]
    else:
        assert result.returncode == 2, result.stdout
        assert word in result.stderr


def assert_allowed(result: subprocess.CompletedProcess[str]) -> None:
    assert (result.returncode, result.stdout) == (0, ""), result.stderr


def repo_on(path: Path, branch: str) -> Path:
    """A repo with a first commit, so that the guard applies."""
    git = ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "init"], check=True)
    return path


@pytest.mark.parametrize("agent", AGENTS)
def test_commit_on_main_is_refused(agent: str, tmp_path: Path) -> None:
    repo = repo_on(tmp_path, "main")
    result = run_hook("branch_guard.py", shell_call(agent, "git commit -m x", repo))
    assert_refused(agent, result, "never commit on main")


@pytest.mark.parametrize("agent", AGENTS)
def test_commit_on_a_work_branch_is_allowed(agent: str, tmp_path: Path) -> None:
    repo = repo_on(tmp_path, "feat/x")
    assert_allowed(run_hook("branch_guard.py", shell_call(agent, "git commit -m x", repo)))


def test_the_directory_of_an_agy_command_wins_over_the_session_one(tmp_path: Path) -> None:
    main = repo_on(tmp_path / "main", "main")
    work = repo_on(tmp_path / "work", "feat/x")
    payload = shell_call("agy", "git commit -m x", work)
    payload["toolCall"]["args"]["Cwd"] = str(main)
    assert_refused("agy", run_hook("branch_guard.py", payload), "never commit on main")


@pytest.mark.parametrize("name", [".env", "uv.lock"])
@pytest.mark.parametrize("agent", AGENTS)
def test_protected_file_is_refused(agent: str, name: str, tmp_path: Path) -> None:
    result = run_hook("protect_files.py", write_call(agent, [name], tmp_path))
    assert_refused(agent, result, name)


@pytest.mark.parametrize("agent", AGENTS)
def test_example_env_file_is_allowed(agent: str, tmp_path: Path) -> None:
    assert_allowed(run_hook("protect_files.py", write_call(agent, [".env.example"], tmp_path)))


def test_patch_touching_a_protected_file_among_others_is_refused(tmp_path: Path) -> None:
    result = run_hook("protect_files.py", write_call("codex", ["a.py", ".env"], tmp_path))
    assert_refused("codex", result, ".env")


@pytest.mark.parametrize(
    "header",
    [
        "*** Update File: .env",
        "*** Delete File: .env",
        "*** Update File: a.py\n*** Move to: .env",
        "*** Add File: docs/_archive/README.md\n+x\n*** Add File: docs/_archive/old.md",
    ],
)
def test_every_path_of_a_patch_is_read(header: str, tmp_path: Path) -> None:
    patch = f"*** Begin Patch\n{header}\n*** End Patch"
    payload = {**shell_call("codex", patch, tmp_path), "tool_name": "apply_patch"}
    assert run_hook("protect_files.py", payload).returncode == 2


@pytest.fixture
def ruff_repo(tmp_path: Path) -> Path:
    """A `ruff` that always fails, and two edited files."""
    ruff = tmp_path / ".venv/bin/ruff"
    ruff.parent.mkdir(parents=True)
    ruff.write_text("#!/bin/sh\necho violation\nexit 1\n")
    ruff.chmod(0o755)
    for name in ("a.py", "b.py"):
        (tmp_path / name).write_text("x = 1\n")
    return tmp_path


@pytest.mark.parametrize("agent", AGENTS)
def test_check_report_reaches_the_agent(agent: str, ruff_repo: Path) -> None:
    payload = write_call(agent, ["a.py"], ruff_repo)
    if agent == "agy":
        payload.update(hookEventName="PostToolUse", result="Created file.", error="")
    result = run_hook("check_file.py", payload)
    if agent == "agy":
        assert result.returncode == 0, result.stderr
        answer = json.loads(result.stdout)["overwriteResult"]
        assert answer.startswith("Created file.")
        assert "violation" in answer
    else:
        assert result.returncode == 2
        assert "violation" in result.stderr


def test_every_file_of_a_patch_is_checked(ruff_repo: Path) -> None:
    result = run_hook("check_file.py", write_call("codex", ["a.py", "b.py"], ruff_repo))
    assert "a.py" in result.stderr and "b.py" in result.stderr


@pytest.mark.parametrize("agent", ["codex", "agy"])
def test_rtk_stays_silent_outside_claude_code(agent: str, tmp_path: Path) -> None:
    """Measured in Codex: a rule forbidding `git log` lets the rewritten `rtk git log` through."""
    rtk = tmp_path / "bin/rtk"
    rtk.parent.mkdir()
    rtk.write_text(
        '#!/bin/sh\necho \'{"hookSpecificOutput": {"updatedInput": {"command": "rtk ls"}}}\'\n'
    )
    rtk.chmod(0o755)
    path = f"{rtk.parent}{os.pathsep}{os.environ['PATH']}"
    repo = repo_on(tmp_path / "repo", "feat/x")
    assert_allowed(run_hook("rtk.py", shell_call(agent, "ls", repo), PATH=path))


def test_session_start_answers_agy_in_its_format(tmp_path: Path) -> None:
    payload = {"hookEventName": "SessionStart", "cwd": str(tmp_path), "conversationId": "c"}
    result = run_hook(
        "session_start.py",
        payload,
        HOME=str(tmp_path),
        XDG_CONFIG_HOME=str(tmp_path / "config"),
        XDG_STATE_HOME=str(tmp_path / "state"),
        PATH="/usr/bin:/bin",
    )
    answer = json.loads(result.stdout)
    assert list(answer) == ["injectSteps"]
    assert "[REPORT-TO-ION-REPO]" in answer["injectSteps"][0]["systemMessage"]["systemMessage"]


def test_check_file_names_session_when_backlog_ticket_starts(tmp_path: Path) -> None:
    repo = repo_on(tmp_path / "shop", "feat/t13-cart")
    ticket = repo / "docs" / "backlog" / "tickets" / "shop-T-13-cart.md"
    ticket.parent.mkdir(parents=True)
    ticket.write_text(
        "# shop#T-13 · Cart totals\n"
        "- **Status**: in progress — branch feat/t13-cart, since 2026-10-30\n",
        encoding="utf-8",
    )
    payload = {
        "session_id": "sess-13",
        "tool_name": "Edit",
        "tool_input": {"file_path": str(ticket)},
        "cwd": str(repo),
    }
    state = tmp_path / "state"
    result = run_hook("check_file.py", payload, XDG_STATE_HOME=str(state), HOME=str(tmp_path))
    assert result.returncode == 0
    record = json.loads((state / "ion-repo" / "sessions" / "sess-13.json").read_text())
    assert record["name"] == "shop#T-13: Cart totals"
    assert record["branch"] == "feat/t13-cart"

    ticket.write_text(
        "# shop#T-14 · Another session's ticket\n"
        "- **Status**: in progress — branch feat/t14-other, since 2026-10-30\n",
        encoding="utf-8",
    )
    run_hook("check_file.py", payload, XDG_STATE_HOME=str(state), HOME=str(tmp_path))
    record = json.loads((state / "ion-repo" / "sessions" / "sess-13.json").read_text())
    assert record["name"] == "shop#T-13: Cart totals"
