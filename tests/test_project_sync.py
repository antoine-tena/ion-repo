"""Tests for scripts/project_sync.py (ion-repo#T-58): GitHub's answers are stubbed."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import project_sync  # type: ignore[import-not-found]  # noqa: E402


def backlog(root: Path) -> Path:
    folder = root / "docs" / "backlog"
    (folder / "tickets").mkdir(parents=True)
    (folder / "releases").mkdir()
    (folder / "releases" / "launch.md").write_text("# Launch day\n\n- **Version**: v0.5.3\n")
    (folder / "tickets" / "demo-T-02-second.md").write_text(
        "# demo#T-02 · Second\n- **Priority**: 🟡 normal\n- **Status**: in progress — branch x\n"
        "- **Release**: launch\n\nWhy.\n"
    )
    (folder / "done.md").write_text("# Done\n\n- **2026-12-01** · demo#T-01 · First — done\n")
    return root


def test_release_listed_in_its_own_file_counts(tmp_path: Path) -> None:
    root = backlog(tmp_path)
    folder = root / "docs" / "backlog"
    (folder / "releases" / "launch.md").write_text(
        "# Launch day\n\n- **Version**: v0.5.3\n- demo#T-03 · Listed (S)\n"
    )
    (folder / "tickets" / "demo-T-03-listed.md").write_text("# demo#T-03 · Listed\n\nWhy.\n")
    releases = {card.ticket_id: card.release for card in project_sync.cards(root, "me/demo")}
    assert releases["demo#T-03"] == "v0.5.3 · Launch day"


def node(title: str, body: str = "", release: str = "", status: str = "Todo") -> dict[str, Any]:
    return {
        "id": f"item {title}",
        "isArchived": False,
        "content": {"id": f"draft {title}", "title": title, "body": body},
        "release": {"text": release} if release else None,
        "status": {"name": status},
    }


class GitHub:
    """A stubbed GraphQL API holding the project's cards, in two pages."""

    def __init__(self, nodes: list[dict[str, Any]]) -> None:
        self.nodes = nodes
        self.writes: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, document: str, variables: dict[str, Any]) -> dict[str, Any]:
        if document == project_sync.PROJECT_QUERY:
            options = [{"id": name, "name": name} for name in ("Todo", "In Progress", "Done")]
            status = {"id": "status", "name": "Status", "options": options}
            project = {"id": "p", "title": variables["title"], "fields": {"nodes": [status, {}]}}
            return {"viewer": {"projectsV2": {"nodes": [project]}}}
        if document == project_sync.ITEMS_QUERY:
            first = variables["after"] is None
            page = self.nodes[:1] if first else self.nodes[1:]
            info = {"hasNextPage": first, "endCursor": "next"}
            return {"node": {"items": {"pageInfo": info, "nodes": page}}}
        name = document.split("{", 1)[1].split("(", 1)[0].strip()
        self.writes.append((name, variables))
        if name == "createProjectV2Field":
            return {name: {"projectV2Field": {"id": "release"}}}
        return {name: {"projectItem": {"id": "new"}}}


def test_cards_carry_release_status_and_link(tmp_path: Path) -> None:
    [card] = project_sync.cards(backlog(tmp_path), "me/demo")
    assert card.title == "demo#T-02 · Second"
    assert card.release == "v0.5.3 · Launch day"
    assert card.status == "In Progress"
    assert "https://github.com/me/demo/blob/develop/docs/backlog/tickets/" in card.body
    assert card.body.endswith("Why.")


def test_sync_adds_closes_and_archives_then_changes_nothing(tmp_path: Path) -> None:
    root = backlog(tmp_path)
    github = GitHub(
        [node("demo#T-01 · First"), node("demo#T-09 · Dropped"), node("A note by hand")]
    )
    project = project_sync.Project(github, "demo", pause=0)
    wanted, done = project_sync.cards(root, "me/demo"), project_sync.closed_ids(root)
    steps = project_sync.plan(wanted, project.items(), done)
    assert [(step.action, step.ticket_id) for step in steps] == [
        ("add", "demo#T-02"),
        ("status", "demo#T-01"),
        ("archive", "demo#T-09"),
    ]
    project.apply(steps)
    assert [name for name, _ in github.writes] == [
        "createProjectV2Field",
        "addProjectV2DraftIssue",
        "updateProjectV2ItemFieldValue",
        "updateProjectV2ItemFieldValue",
        "updateProjectV2ItemFieldValue",
        "archiveProjectV2Item",
    ]
    assert github.writes[2][1]["value"] == {"text": "v0.5.3 · Launch day"}
    assert github.writes[3][1]["value"] == {"singleSelectOptionId": "In Progress"}
    [card] = wanted
    synced = [
        node(card.title, card.body.replace("\n", "\r\n"), card.release, card.status),
        node("demo#T-01 · First", status="Done"),
    ]
    again = project_sync.Project(GitHub(synced), "demo", pause=0)
    assert project_sync.plan(wanted, again.items(), done) == []


def test_missing_project_is_an_error() -> None:
    def call(document: str, variables: dict[str, Any]) -> dict[str, Any]:
        return {"viewer": {"projectsV2": {"nodes": []}}}

    with pytest.raises(project_sync.SyncError, match="no project titled"):
        project_sync.Project(call, "demo")


def test_without_token_nothing_is_asked(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("PROJECT_TOKEN", raising=False)
    monkeypatch.setattr(project_sync, "github_call", lambda token: pytest.fail("called"))
    assert project_sync.main([]) == 0
    assert "nothing to do" in capsys.readouterr().out


def test_dry_run_prints_a_card_per_ticket(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("PROJECT_TOKEN", raising=False)
    assert project_sync.main(["--dry-run", "--root", str(backlog(tmp_path))]) == 0
    out = capsys.readouterr().out
    assert "add: demo#T-02 · Second [v0.5.3 · Launch day] [In Progress]" in out
    assert "1 ticket(s), 1 change(s)." in out
