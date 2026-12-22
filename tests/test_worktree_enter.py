"""`worktree_enter.py`: a worktree another live session works in is not entered (ion-repo#T-441)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1] / "plugins" / "repo" / "hooks"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repo with the worktree `cart` on `feat/cart`."""
    root = tmp_path / "shop"
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "init"], check=True)
    worktree = root / ".claude" / "worktrees" / "cart"
    subprocess.run([*git, "worktree", "add", "-q", "-b", "feat/cart", str(worktree)], check=True)
    return root


def open_session(home: Path, name: str, cwd: Path, account: str = ".claude") -> None:
    """A running session (this test process) that last wrote in `cwd`."""
    folder = home / account / "projects" / "launch"
    folder.mkdir(parents=True, exist_ok=True)
    line = json.dumps({"cwd": str(cwd), "gitBranch": "feat/cart"})
    (folder / f"{name}.jsonl").write_text(line + "\n", encoding="utf-8")
    records = home / account / "sessions"
    records.mkdir(exist_ok=True)
    (records / f"{os.getpid()}.json").write_text(json.dumps({"sessionId": name}))


def run_hook(script: str, home: Path, stdin: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOKS / script)],
        input=stdin,
        capture_output=True,
        text=True,
        cwd=cwd,
        env={**os.environ, "HOME": str(home), "CLAUDE_CODE_SESSION_ID": "mine"},
        check=False,
    )


def enter(home: Path, repo: Path, **tool_input: str) -> subprocess.CompletedProcess[str]:
    payload = {"cwd": str(repo), "session_id": "mine", "tool_input": tool_input}
    return run_hook("worktree_enter.py", home, json.dumps(payload), repo)


@pytest.mark.parametrize(
    "tool_input", [{"path": ".claude/worktrees/cart"}, {"name": "cart"}], ids=["path", "name"]
)
def test_a_worktree_in_use_is_refused_and_another_one_proposed(
    tmp_path: Path, repo: Path, tool_input: dict[str, str]
) -> None:
    open_session(tmp_path, "aaa", repo / ".claude" / "worktrees" / "cart")

    done = enter(tmp_path, repo, **tool_input)

    assert done.returncode == 2
    assert "[WORKTREE-BUSY]" in done.stderr
    assert "session aaa" in done.stderr
    proposed = repo / ".claude" / "worktrees" / "feat-cart-2"
    assert f"git worktree add {proposed} -b feat/cart-2 feat/cart" in done.stderr


@pytest.mark.parametrize(
    ("session", "place"),
    [("mine", ".claude/worktrees/cart"), ("aaa", "."), (None, ".")],
    ids=["itself", "main tree", "nobody"],
)
def test_a_free_worktree_is_entered(
    tmp_path: Path, repo: Path, session: str | None, place: str
) -> None:
    if session:
        open_session(tmp_path, session, repo / place)

    done = enter(tmp_path, repo, path=".claude/worktrees/cart")

    assert (done.returncode, done.stderr) == (0, "")


def test_a_payload_that_cannot_be_read_never_blocks(tmp_path: Path, repo: Path) -> None:
    done = run_hook("worktree_enter.py", tmp_path, "not json", repo)

    assert done.returncode == 0


def test_the_open_sessions_are_listed_before_a_prompt_is_written(
    tmp_path: Path, repo: Path
) -> None:
    open_session(tmp_path, "aaa", repo)

    listed = run_hook("others.py", tmp_path, "", repo)

    assert "- feat/cart, session aaa" in listed.stdout


def test_a_session_of_another_account_counts(tmp_path: Path, repo: Path) -> None:
    worktree = repo / ".claude" / "worktrees" / "cart"
    open_session(tmp_path, "aaa", worktree, account=".claude-second")
    refused = enter(tmp_path, repo, name="cart")
    assert refused.returncode == 2
    assert "aaa" in refused.stderr
