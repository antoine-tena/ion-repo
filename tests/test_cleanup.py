import json
import os
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from ion_repo import cleanup, cli
from ion_repo.shell import KilnError


def _git(cwd: Path, *args: str) -> str:
    completed = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)
    return completed.stdout.strip()


def _init_repo_with_origin(tmp_path: Path) -> tuple[Path, Path]:
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "--bare", "-b", "develop", str(origin))

    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "develop")
    (repo / "README.md").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-q", "-m", "init")
    _git(repo, "remote", "add", "origin", str(origin))
    _git(repo, "push", "-q", "-u", "origin", "develop")
    return repo, origin


def _add_worktree(repo: Path, branch: str, *, base: str = "develop") -> Path:
    wt = repo / ".claude" / "worktrees" / branch.replace("/", "-")
    _git(repo, "worktree", "add", "-q", "--no-track", "-b", branch, str(wt), base)
    return wt


def test_cleanup_classifies_safe_review_and_protected_and_removes_only_safe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _ = _init_repo_with_origin(tmp_path)
    monkeypatch.setattr(cleanup, "_open_pr_branches", lambda _root: {"feat/open-pr"})
    monkeypatch.setattr(cleanup, "CLAUDE_DIR", tmp_path / ".claude-empty")

    # 1. Safe worktree: merged into origin/develop, clean, pushed.
    wt_safe = _add_worktree(repo, "feat/safe")
    (wt_safe / "safe.txt").write_text("safe content\n", encoding="utf-8")
    _git(wt_safe, "add", "safe.txt")
    _git(wt_safe, "commit", "-q", "-m", "feat: safe")
    _git(repo, "merge", "-q", "--no-ff", "feat/safe", "-m", "merge safe")
    _git(repo, "push", "-q", "origin", "develop")

    # 2. Safe standalone branch: merged into origin/develop, no worktree.
    _git(repo, "branch", "feat/safe-branch", "develop")

    # 3. Review worktree: pushed to origin, not merged into develop, no open PR.
    wt_review = _add_worktree(repo, "feat/review")
    (wt_review / "review.txt").write_text("review\n", encoding="utf-8")
    _git(wt_review, "add", "review.txt")
    _git(wt_review, "commit", "-q", "-m", "feat: review")
    _git(wt_review, "push", "-q", "-u", "origin", "feat/review")

    # 4. Protected: dirty worktree.
    wt_dirty = _add_worktree(repo, "feat/dirty")
    (wt_dirty / "untracked.txt").write_text("wip\n", encoding="utf-8")

    # 5. Protected: unpushed commits.
    wt_unpushed = _add_worktree(repo, "feat/unpushed")
    (wt_unpushed / "local.txt").write_text("local\n", encoding="utf-8")
    _git(wt_unpushed, "add", "local.txt")
    _git(wt_unpushed, "commit", "-q", "-m", "feat: local")

    # 6. Protected: locked worktree.
    wt_locked = _add_worktree(repo, "feat/locked")
    _git(repo, "worktree", "lock", str(wt_locked))

    # 7. Protected: open PR.
    wt_pr = _add_worktree(repo, "feat/open-pr")
    (wt_pr / "pr.txt").write_text("pr\n", encoding="utf-8")
    _git(wt_pr, "add", "pr.txt")
    _git(wt_pr, "commit", "-q", "-m", "feat: pr")
    _git(wt_pr, "push", "-q", "-u", "origin", "feat/open-pr")

    # Dry run first: nothing removed.
    dry_report = cleanup.cleanup(repo, dry_run=True, as_json=True)
    assert dry_report["dry_run"] is True
    assert dry_report["removed"] == []
    by_branch = {item["branch"]: item for item in dry_report["items"]}  # type: ignore[index]
    assert by_branch["feat/safe"]["status"] == "safe"
    assert by_branch["feat/safe"]["bytes"] > 0
    assert by_branch["feat/safe-branch"]["status"] == "safe"
    assert by_branch["feat/review"]["status"] == "review"
    assert by_branch["feat/dirty"]["status"] == "protected"
    assert "dirty" in by_branch["feat/dirty"]["reasons"]
    assert by_branch["feat/unpushed"]["status"] == "protected"
    assert "unpushed" in by_branch["feat/unpushed"]["reasons"]
    assert by_branch["feat/locked"]["status"] == "protected"
    assert "locked" in by_branch["feat/locked"]["reasons"]
    assert by_branch["feat/open-pr"]["status"] == "protected"
    assert "open pull request" in by_branch["feat/open-pr"]["reasons"]
    assert wt_safe.exists()

    # Real run: removes only safe items.
    report = cleanup.cleanup(repo, as_json=True)
    assert report["undo_available"] is True
    assert report["freed_bytes"] > 0
    removed_branches = {item["branch"] for item in report["removed"]}  # type: ignore[index]
    assert removed_branches == {"feat/safe", "feat/safe-branch"}
    assert not wt_safe.exists()
    assert wt_review.exists()
    assert wt_dirty.exists()
    assert wt_unpushed.exists()
    assert wt_locked.exists()
    assert wt_pr.exists()

    # Undo restores removed worktree and branch.
    undo_report = cleanup.cleanup(repo, undo=True, as_json=True)
    assert len(undo_report["restored"]) == 2  # type: ignore[arg-type]
    assert wt_safe.is_dir()
    assert (wt_safe / "safe.txt").read_text(encoding="utf-8") == "safe content\n"
    branches = _git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines()
    assert "feat/safe" in branches
    assert "feat/safe-branch" in branches

    with pytest.raises(KilnError, match="nothing to undo"):
        cleanup.cleanup(repo, undo=True)


def test_cleanup_protects_current_worktree_and_active_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _ = _init_repo_with_origin(tmp_path)
    monkeypatch.setattr(cleanup, "_open_pr_branches", lambda _root: set())

    wt_current = _add_worktree(repo, "feat/current")
    wt_session = _add_worktree(repo, "feat/in-session")

    claude_dir = tmp_path / ".claude-home"
    sessions_dir = claude_dir / "sessions"
    projects_dir = claude_dir / "projects" / "test-proj"
    sessions_dir.mkdir(parents=True)
    projects_dir.mkdir(parents=True)
    (sessions_dir / f"{os.getpid()}.json").write_text(
        json.dumps({"sessionId": "other-session"}), encoding="utf-8"
    )
    (projects_dir / "other-session.jsonl").write_text(
        json.dumps({"cwd": str(wt_session), "gitBranch": "feat/in-session"}) + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(cleanup, "CLAUDE_DIR", claude_dir)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)

    report = cleanup.cleanup(wt_current, dry_run=True, as_json=True)
    by_branch = {item["branch"]: item for item in report["items"]}  # type: ignore[index]
    assert by_branch["feat/current"]["status"] == "protected"
    assert "current" in by_branch["feat/current"]["reasons"]
    assert by_branch["feat/in-session"]["status"] == "protected"
    assert "in use by session" in by_branch["feat/in-session"]["reasons"]


def test_a_new_worktree_an_idle_session_and_a_release_are_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _ = _init_repo_with_origin(tmp_path)
    monkeypatch.setattr(cleanup, "_open_pr_branches", lambda _root: set())
    monkeypatch.setattr(cleanup, "CLAUDE_DIR", tmp_path / ".claude")
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    _add_worktree(repo, "feat/new")
    old, idle = _add_worktree(repo, "feat/old"), _add_worktree(repo, "feat/idle")
    yesterday = time.time() - 2 * 24 * 3600
    for tree in (old, idle):
        log = _git(tree, "rev-parse", "--path-format=absolute", "--git-path", "logs/HEAD")
        os.utime(log, (yesterday, yesterday))
    _git(repo, "branch", "main")
    release = _add_worktree(repo, "release/v1")
    _git(release, "commit", "-q", "--allow-empty", "-m", "candidate")
    _git(repo, "merge", "-q", "--no-ff", "release/v1", "-m", "back into develop")
    _git(repo, "push", "-q", "origin", "develop", "main", "release/v1")
    # A session of another account, silent for two days but still open.
    account = tmp_path / ".claude-second"
    (account / "projects" / "launch").mkdir(parents=True)
    (account / "sessions").mkdir()
    (account / "sessions" / f"{os.getpid()}.json").write_text('{"sessionId": "aaa"}')
    transcript = account / "projects" / "launch" / "aaa.jsonl"
    transcript.write_text(json.dumps({"cwd": str(idle), "gitBranch": "feat/idle"}) + "\n")
    os.utime(transcript, (yesterday, yesterday))

    report = cleanup.cleanup(repo, dry_run=True, as_json=True)
    found = {item["branch"]: (item["status"], item["reasons"]) for item in report["items"]}  # type: ignore[index]
    assert found["feat/old"][0] == "safe"
    assert found["feat/new"] == ("protected", ["just created"])
    assert found["feat/idle"] == ("protected", ["in use by session"])
    assert found["release/v1"][0] == "review"


def test_cleanup_classifies_ci_worktrees(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, _ = _init_repo_with_origin(tmp_path)
    monkeypatch.setattr(cleanup, "_open_pr_branches", lambda _root: set())
    monkeypatch.setattr(cleanup, "CLAUDE_DIR", tmp_path / ".claude-empty")

    ci_cache = tmp_path / "ci-cache"
    ci_cache.mkdir()
    monkeypatch.setattr(cleanup, "CI_CACHE_DIRS", (ci_cache,))

    wt_running = ci_cache / "repo-running"
    wt_dead = ci_cache / "repo-dead"
    wt_kept = ci_cache / "repo-kept"
    _git(repo, "worktree", "add", "-q", "--detach", str(wt_running), "HEAD")
    _git(repo, "worktree", "add", "-q", "--detach", str(wt_dead), "HEAD")
    _git(repo, "worktree", "add", "-q", "--detach", str(wt_kept), "HEAD")

    (ci_cache / "repo-running.pid").write_text(str(os.getpid()), encoding="utf-8")
    (ci_cache / "repo-dead.pid").write_text("99999999", encoding="utf-8")

    report = cleanup.cleanup(repo, as_json=True)
    by_path = {item["path"]: item for item in report["items"]}  # type: ignore[index]
    assert by_path[str(wt_running)]["status"] == "protected"
    assert by_path[str(wt_dead)]["status"] == "safe"
    assert by_path[str(wt_dead)]["removed"] is True
    assert by_path[str(wt_kept)]["status"] == "review"
    assert wt_running.exists()
    assert not wt_dead.exists()
    assert wt_kept.exists()


def test_cli_parses_cleanup_flags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, _ = _init_repo_with_origin(tmp_path)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(cleanup, "_open_pr_branches", lambda _root: set())
    monkeypatch.setattr(cleanup, "CLAUDE_DIR", tmp_path / ".claude-empty")

    args = cli.build_parser().parse_args(["cleanup", "--dry-run", "--json"])
    assert args.command == "cleanup"
    assert args.dry_run is True
    assert args.json is True
    assert args.undo is False

    cli.dispatch(SimpleNamespace(**vars(args)))
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["integration"] == "develop"
    assert parsed["dry_run"] is True
