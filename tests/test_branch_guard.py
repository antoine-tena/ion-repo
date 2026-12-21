import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "plugins/repo/hooks/branch_guard.py"


def run_hook(
    command: str, cwd: Path, trailers: str = "never", folder: str = "ion-repo"
) -> subprocess.CompletedProcess[str]:
    """The machine's `ai_trailers` in a throwaway config folder (`kiln`: its old place)."""
    config = cwd.parent / f"config-{trailers}-{folder}"
    (config / folder).mkdir(parents=True, exist_ok=True)
    (config / folder / "config.toml").write_text(f'ai_trailers = "{trailers}"\n')
    payload = json.dumps({"tool_input": {"command": command}, "cwd": str(cwd)})
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=payload,
        capture_output=True,
        text=True,
        timeout=20,
        env={**os.environ, "XDG_CONFIG_HOME": str(config)},
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "feat/x", str(tmp_path)], check=True)
    return tmp_path


@pytest.mark.parametrize(
    "message",
    ["Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>", "Claude-Session: abc"],
)
def test_claude_signature_is_refused(repo: Path, message: str) -> None:
    result = run_hook(f'git commit -m "feat: x" -m "{message}"', repo)
    assert result.returncode == 2
    assert "Co-Authored-By" in result.stderr


def test_disclosure_passes_where_the_machine_chose_it(repo: Path) -> None:
    disclosed = 'git commit -m "feat: x" -m "Co-Authored-By: Claude <noreply@anthropic.com>"'
    assert run_hook(disclosed, repo, trailers="disclose").returncode == 0
    session = 'git commit -m "feat: x" -m "Claude-Session: abc"'
    assert run_hook(session, repo, trailers="disclose").returncode == 2


def test_the_machine_choice_is_still_read_at_its_old_place(repo: Path) -> None:
    disclosed = 'git commit -m "feat: x" -m "Co-Authored-By: Claude <noreply@anthropic.com>"'
    assert run_hook(disclosed, repo, trailers="disclose", folder="kiln").returncode == 0


def test_claude_signature_in_message_file_is_refused(repo: Path) -> None:
    (repo / "msg.txt").write_text("feat: x\n\nCo-Authored-By: Claude <noreply@anthropic.com>\n")
    assert run_hook("git commit -F msg.txt", repo).returncode == 2


def test_plain_commit_on_feature_branch_passes(repo: Path) -> None:
    assert run_hook('git commit -m "feat: x"', repo).returncode == 0


def test_signature_outside_a_commit_passes(repo: Path) -> None:
    assert run_hook('echo "Co-Authored-By: Claude"', repo).returncode == 0


def first_commit(repo: Path) -> None:
    command = ["git", "-C", str(repo), "commit", "-q", "--allow-empty", "-m", "chore: initial"]
    subprocess.run(command, check=True)


def test_commit_on_develop_is_refused(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "develop", str(tmp_path)], check=True)
    first_commit(tmp_path)
    assert run_hook('git commit -m "feat: x"', tmp_path).returncode == 2


@pytest.mark.parametrize(
    "answers",
    [
        "protected_branches:\n- dev\n- prerelease\nsize: medium\n",
        "protected_branches: [dev, prerelease]\n",
    ],
)
def test_the_repo_protected_branches_are_refused_too(tmp_path: Path, answers: str) -> None:
    """`ion repo set protected_branches=dev,prerelease`, as copier writes it: block or flow list."""
    subprocess.run(["git", "init", "-q", "-b", "dev", str(tmp_path)], check=True)
    first_commit(tmp_path)
    (tmp_path / ".copier-answers.yml").write_text(answers)
    assert run_hook('git commit -m "feat: x"', tmp_path).returncode == 2
    subprocess.run(["git", "-C", str(tmp_path), "switch", "-q", "-c", "devops"], check=True)
    assert run_hook('git commit -m "feat: x"', tmp_path).returncode == 0
    subprocess.run(["git", "-C", str(tmp_path), "switch", "-q", "-c", "develop"], check=True)
    assert run_hook('git commit -m "feat: x"', tmp_path).returncode == 0


@pytest.mark.parametrize("key", ["ion-repo.branch-guard", "kiln.branch-guard"])
def test_a_repo_that_opted_out_commits_on_develop(tmp_path: Path, key: str) -> None:
    """Today's key, and kiln's of before ion-repo 0.4.15."""
    subprocess.run(["git", "init", "-q", "-b", "develop", str(tmp_path)], check=True)
    first_commit(tmp_path)
    subprocess.run(["git", "-C", str(tmp_path), "config", key, "false"], check=True)
    assert run_hook('git commit -m "feat: x"', tmp_path).returncode == 0


def test_commit_that_creates_the_repo_passes_on_main(tmp_path: Path) -> None:
    """The first commit, as `ion repo new` makes it; the next one on main is refused."""
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    assert run_hook('git commit -m "chore: initial commit"', tmp_path).returncode == 0
    first_commit(tmp_path)
    assert run_hook('git commit -m "feat: x"', tmp_path).returncode == 2


@pytest.mark.parametrize(
    "switch",
    [
        "git switch -qc feat",
        "git switch -C feat",
        "git checkout -b feat",
        "git checkout -qB feat",
        "git branch feat && git switch feat",
        "cd .. && git -C {repo} switch -c feat && cd {repo}",
    ],
)
def test_commit_after_switching_off_develop_passes(tmp_path: Path, switch: str) -> None:
    subprocess.run(["git", "init", "-q", "-b", "develop", str(tmp_path)], check=True)
    first_commit(tmp_path)
    command = f"{switch.format(repo=tmp_path)} && git commit -m x"
    assert run_hook(command, tmp_path).returncode == 0


def test_commit_after_switching_onto_develop_is_refused(repo: Path) -> None:
    first_commit(repo)
    assert run_hook("git switch develop && git commit -m x", repo).returncode == 2


@pytest.fixture
def two_repos(tmp_path: Path) -> Path:
    """`on develop` and `on feature`, side by side, their names with a space."""
    for name, branch in (("on develop", "develop"), ("on feature", "feat/x")):
        subprocess.run(["git", "init", "-q", "-b", branch, str(tmp_path / name)], check=True)
        first_commit(tmp_path / name)
    return tmp_path


@pytest.mark.parametrize(
    "command",
    [
        'cd "../on feature" && git commit -m x',
        "cd -- '../on feature' && git commit -m x",
        'git -C "../on feature" commit -m x',
        'pushd "../on feature" && git commit -m x',
        '(cd "../on feature" && git commit -m x)',
    ],
)
def test_the_commit_is_judged_in_the_repo_it_runs_in(two_repos: Path, command: str) -> None:
    assert run_hook(command, two_repos / "on develop").returncode == 0


@pytest.mark.parametrize(
    "command",
    [
        'cd "../on develop" && git commit -m x',
        'git -C "../on develop" commit -m x',
        'git -c user.name="A B" -C "../on develop" commit -m x',
        '(cd "../on feature" && git commit -m x); cd "../on develop" && git commit -m x',
        'pushd "../on develop" && git commit -m x',
    ],
)
def test_a_commit_that_runs_in_a_repo_on_develop_is_refused(two_repos: Path, command: str) -> None:
    assert run_hook(command, two_repos / "on feature").returncode == 2


@pytest.mark.parametrize(
    "command",
    [
        '(cd "../on develop" && git log) && git commit -m x',
        'pushd "../on develop"; popd; git commit -m x',
        'echo "$(cd "../on develop" && pwd)"; git commit -m x',
        'x=$(cd "../on develop" && pwd); git commit -m x',
    ],
)
def test_leaving_a_folder_brings_the_commit_back(two_repos: Path, command: str) -> None:
    assert run_hook(command, two_repos / "on feature").returncode == 0


@pytest.mark.parametrize("command", ["git -C /{path} status", "cd /{path}'"])
def test_a_long_path_is_read_at_once(repo: Path, command: str) -> None:
    """A backtracking pattern doubles its time at each character: the guard would freeze."""
    started = time.monotonic()
    assert run_hook(command.format(path="a" * 200), repo).returncode == 0
    assert time.monotonic() - started < 5


@pytest.mark.parametrize(
    "command",
    [
        "git add -A",
        "git add --all",
        "git add .",
        "git add ./",
        "git add -Av",
        "git add -A 2>&1",
        "git add -A > /dev/null",
        "git add \\\n  -A",
        "(git add .)",
        "git status && git add -A",
        "git commit -a -m x",
        "git commit -am x",
        "git commit -qam 'feat: x'",
        "git commit --all -m x",
        "git commit -m x -a",
        "git commit -am \"$(cat <<'EOF'\nfeat: it's\nEOF\n)\"",
        "echo \"it's\" # don't\ngit add -A",
        "cat <<'EOF' > f\nit's\nEOF\ngit add .",
    ],
)
def test_bulk_staging_is_refused(repo: Path, command: str) -> None:
    result = run_hook(command, repo)
    assert result.returncode == 2
    assert "name the files" in result.stderr


@pytest.mark.parametrize(
    "command",
    [
        "git add -p",
        "git add -p .",
        "git add -n .",
        "git add src/a.py .gitignore ./b.py",
        "git add -u src/a.py",
        "git add -u src tests",
        "git add -- -A",
        "git commit -m x",
        "git commit --amend --no-edit",
        "git commit -ma",
        "git commit -m -a",
        "git commit --message --all",
        "git commit -uall -m x",
        "git commit --allow-empty -m x",
        "git commit -m 'x; git add -A'",
        'git commit -m "never run git commit -a\nor this: && git add ."',
        'git commit -m "$(cat <<\'EOF\'\nfeat: x\n\ngit add -A is "refused"\ngit add .\nEOF\n)"',
        "cat <<EOF > notes\ngit add -A\nEOF",
        'echo "git add -A"',
        "grep -r 'a|git add .' src",
        "# git add -A",
    ],
)
def test_named_files_and_quoted_text_pass(repo: Path, command: str) -> None:
    result = run_hook(command, repo)
    assert result.returncode == 0, result.stderr


def test_bulk_staging_is_judged_in_the_repo_it_runs_in(two_repos: Path) -> None:
    """The repo that opted out of the branch guard stages as it wants."""
    opted_out = two_repos / "on develop"
    subprocess.run(["git", "-C", str(opted_out), "config", "ion-repo.branch-guard", "false"])
    feature = two_repos / "on feature"
    assert run_hook('git -C "../on develop" add -A', feature).returncode == 0
    assert run_hook('cd "../on develop" && git commit -am x', feature).returncode == 0
    assert run_hook('git -C "../on feature" add -A', opted_out).returncode == 2
    assert run_hook('cd "../on feature" && git add .', opted_out).returncode == 2


@pytest.mark.parametrize("command", ["git add {path}'", 'echo "{path}', "git commit -{path}"])
def test_a_long_command_is_read_at_once(repo: Path, command: str) -> None:
    started = time.monotonic()
    run_hook(command.format(path="a" * 5000), repo)
    assert time.monotonic() - started < 5
