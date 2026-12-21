"""`ion repo pause` without a name: names proposed from the work at hand."""

import subprocess
from pathlib import Path

import pytest

from ion_repo.pause import suggested_names


def git(root: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=root, check=True, capture_output=True)


def test_names_come_from_branch_tickets_and_last_commit(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q", "-b", "develop")
    backlog = tmp_path / "docs" / "backlog" / "backlog.md"
    backlog.parent.mkdir(parents=True)
    backlog.write_text(
        "### T-12 · Done one\n- **Status**: todo\n"
        "### acme#T-13 · The pause names\n"
        "- **Status**: in progress — branch feat/x, since 2026-10-26\n"
    )
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "feat: first")
    assert suggested_names(tmp_path) == ["acme#T-13: The pause names", "feat: first"]
    git(tmp_path, "switch", "-q", "-c", "feat/pause-names")
    assert suggested_names(tmp_path)[0] == "pause names"


def test_tickets_in_progress_are_read_from_the_folder(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q", "-b", "develop")
    tickets = tmp_path / "docs/backlog/tickets"
    tickets.mkdir(parents=True)
    (tickets / "acme-T-12.md").write_text("# acme#T-12 · Waiting\n- **Status**: todo\n")
    (tickets / "acme-T-13.md").write_text(
        "# acme#T-13 · The pause names\n"
        "- **Status**: in progress — branch feat/x, since 2026-10-26\n"
    )
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "feat: first")
    assert suggested_names(tmp_path) == ["acme#T-13: The pause names", "feat: first"]


def test_auto_name_writes_session_on_work_branch_and_respects_manual_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    from ion_repo import config, pause, worktree

    state = tmp_path / "state"
    claude = tmp_path / "claude"
    monkeypatch.setattr(config, "state_dir", lambda: state)
    monkeypatch.setenv(pause.SESSION_VARIABLE, "sess-1")

    repo = tmp_path / "shop"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "develop")
    git(repo, "commit", "-q", "--allow-empty", "-m", "init")

    # Left on the integration branch: no automatic name.
    assert pause.auto_name(repo, "should not happen", claude_dir=claude) is None
    assert not (state / "sessions" / "sess-1.json").exists()

    # Creating a worktree names the session from the branch.
    monkeypatch.setattr(worktree, "_prepare_script", lambda: _noop_script(tmp_path))
    wt = worktree.create_worktree(repo, "feat/cart-totals")
    record = json.loads((state / "sessions" / "sess-1.json").read_text(encoding="utf-8"))
    assert record["name"] == "cart totals"
    assert record["manual"] is False
    assert record["branch"] == "feat/cart-totals"

    # A ticket name updates an automatic name.
    pause.auto_name(wt, "shop#T-13: Cart totals", branch="feat/cart-totals", claude_dir=claude)
    record = json.loads((state / "sessions" / "sess-1.json").read_text(encoding="utf-8"))
    assert record["name"] == "shop#T-13: Cart totals"

    # A name given via `ion repo pause` is never overwritten.
    pause.pause(wt, "my custom pause", "merge")
    assert pause.auto_name(wt, "ignored", branch="feat/cart-totals", claude_dir=claude) is None
    record = json.loads((state / "sessions" / "sess-1.json").read_text(encoding="utf-8"))
    assert record["name"] == "my custom pause"
    assert record["manual"] is True

    # A name given via `/rename` (`custom-title` in transcript) is never overwritten either.
    monkeypatch.setenv(pause.SESSION_VARIABLE, "sess-2")
    project = claude / "projects" / "shop"
    project.mkdir(parents=True)
    (project / "sess-2.jsonl").write_text(
        json.dumps(
            {"type": "custom-title", "customTitle": "Renamed by user", "sessionId": "sess-2"}
        )
        + "\n",
        encoding="utf-8",
    )
    assert pause.auto_name(wt, "ignored", branch="feat/cart-totals", claude_dir=claude) is None
    assert not (state / "sessions" / "sess-2.json").exists()


def _noop_script(tmp_path: Path) -> Path:
    script = tmp_path / "noop.sh"
    script.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    return script
