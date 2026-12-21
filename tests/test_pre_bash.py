import json
import os
import subprocess
import sys
from pathlib import Path

HOOKS = Path(__file__).resolve().parent.parent / "plugins/repo/hooks"
PRE_BASH = HOOKS / "pre_bash.py"


def _fake_rtk(tmp_path: Path, log: Path | None = None) -> str:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    rtk = bin_dir / "rtk"
    touch = f"echo called >> {log}\n" if log else ""
    rtk.write_text(
        "#!/bin/sh\n"
        f"{touch}"
        "python3 -c '\n"
        "import json, sys\n"
        'cmd = json.load(sys.stdin)["tool_input"]["command"]\n'
        'print(json.dumps({"hookSpecificOutput": {"updatedInput": {"command": "rtk " + cmd}}}))\n'
        "'\n"
    )
    rtk.chmod(0o755)
    return f"{bin_dir}{os.pathsep}{os.environ['PATH']}"


def _repo_on(path: Path, branch: str) -> Path:
    git = ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "init"], check=True)
    return path


def _run(
    hook: Path, command: str, cwd: Path, path: str | None = None
) -> subprocess.CompletedProcess[str]:
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)})
    env = {**os.environ, "PATH": path} if path else os.environ
    return subprocess.run(
        [sys.executable, str(hook)],
        input=payload,
        capture_output=True,
        text=True,
        env=env,
        timeout=20,
    )


def test_hooks_json_runs_one_bash_hook() -> None:
    hooks = json.loads((HOOKS / "hooks.json").read_text())["hooks"]["PreToolUse"]
    bash = next(entry for entry in hooks if entry["matcher"] == "Bash")
    assert len(bash["hooks"]) == 1
    assert bash["hooks"][0]["command"].endswith('/hooks/pre_bash.py"')


def test_refused_commit_does_not_call_rtk(tmp_path: Path) -> None:
    repo = _repo_on(tmp_path / "repo", "main")
    log = tmp_path / "rtk.log"
    result = _run(PRE_BASH, "git commit -m x", repo, _fake_rtk(tmp_path, log))
    assert result.returncode == 2
    assert "never commit on main" in result.stderr
    assert not log.exists()


def test_allowed_commit_is_rewritten_by_rtk(tmp_path: Path) -> None:
    repo = _repo_on(tmp_path / "repo", "feat/x")
    result = _run(PRE_BASH, "git commit -m x", repo, _fake_rtk(tmp_path))
    assert result.returncode == 0
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["updatedInput"]["command"] == "rtk git commit -m x"


def test_git_config_opt_outs_work_together(tmp_path: Path) -> None:
    repo = _repo_on(tmp_path / "repo", "develop")
    subprocess.run(["git", "-C", str(repo), "config", "ion-repo.branch-guard", "false"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "ion-repo.rtk", "false"], check=True)
    log = tmp_path / "rtk.log"
    result = _run(PRE_BASH, "git commit -m x", repo, _fake_rtk(tmp_path, log))
    assert (result.returncode, result.stdout) == (0, "")
    assert not log.exists()


def test_legacy_relays_forward_without_error(tmp_path: Path) -> None:
    repo = _repo_on(tmp_path / "repo", "main")
    plugins = Path(__file__).resolve().parent.parent / "plugins"
    for guard in (
        plugins / "repo/hooks/branch_guard.py",
        plugins / "kiln/hooks/branch_guard.py",
        plugins / "base/hooks/garde-branche.py",
    ):
        result = _run(guard, "git commit -m x", repo)
        assert result.returncode == 2, guard

    feat = _repo_on(tmp_path / "feat", "feat/x")
    path = _fake_rtk(tmp_path)
    for rtk_hook in (
        plugins / "repo/hooks/rtk.py",
        plugins / "kiln/hooks/rtk.py",
        plugins / "base/hooks/rtk.py",
    ):
        result = _run(rtk_hook, "ls", feat, path)
        assert result.returncode == 0, rtk_hook
        out = json.loads(result.stdout)["hookSpecificOutput"]
        assert out["updatedInput"]["command"] == "rtk ls"
