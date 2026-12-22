"""Publish the backlog one way into a GitHub Project: one card per ticket (ion-repo#T-58).

    uv run --no-project --with packaging scripts/project_sync.py --dry-run

Reads `docs/backlog/` and makes the project titled "ion-repo roadmap" follow it: a draft issue per
open ticket, its release in a `Release` text field (a single-select field holds 50 options, the
plan has more releases), its state in the built-in `Status` field. A card whose ticket is closed
is set to Done; one whose ticket left without being closed is archived. Cards the script did not
write are left alone, and nothing is read back into the backlog.

A project owned by a user account takes a classic token with the `project` scope (`PROJECT_TOKEN`):
fine-grained tokens cannot reach it. Without the token, nothing is asked nor written.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from ion_repo import tracker  # noqa: E402

GRAPHQL_URL = "https://api.github.com/graphql"
DEFAULT_REPO = "antoine-tena/ion-repo"
PROJECT_TITLE = "ion-repo roadmap"
RELEASE_FIELD = "Release"
STATUS_FIELD = "Status"
REQUEST_TIMEOUT = 30
# GitHub allows about 80 writes of content a minute.
WRITE_PAUSE_SECONDS = 1.0
BODY_LIMIT = 60_000
CARD_TITLE = re.compile(r"^([a-z][a-z0-9-]*#T-\d+) · ")

PROJECT_QUERY = """
query($title: String!) {
  viewer {
    projectsV2(first: 50, query: $title) {
      nodes {
        id
        title
        fields(first: 50) {
          nodes {
            ... on ProjectV2Field { id name }
            ... on ProjectV2SingleSelectField { id name options { id name } }
          }
        }
      }
    }
  }
}
"""

ITEMS_QUERY = """
query($project: ID!, $after: String) {
  node(id: $project) {
    ... on ProjectV2 {
      items(first: 100, after: $after) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          isArchived
          content { ... on DraftIssue { id title body } }
          release: fieldValueByName(name: "Release") {
            ... on ProjectV2ItemFieldTextValue { text }
          }
          status: fieldValueByName(name: "Status") {
            ... on ProjectV2ItemFieldSingleSelectValue { name }
          }
        }
      }
    }
  }
}
"""

CREATE_FIELD = """
mutation($project: ID!, $name: String!) {
  createProjectV2Field(input: {projectId: $project, name: $name, dataType: TEXT}) {
    projectV2Field { ... on ProjectV2Field { id } }
  }
}
"""
ADD_CARD = """
mutation($project: ID!, $title: String!, $body: String!) {
  addProjectV2DraftIssue(input: {projectId: $project, title: $title, body: $body}) {
    projectItem { id }
  }
}
"""
EDIT_CARD = """
mutation($draft: ID!, $title: String!, $body: String!) {
  updateProjectV2DraftIssue(input: {draftIssueId: $draft, title: $title, body: $body}) {
    draftIssue { id }
  }
}
"""
SET_FIELD = """
mutation($project: ID!, $item: ID!, $field: ID!, $value: ProjectV2FieldValue!) {
  updateProjectV2ItemFieldValue(
    input: {projectId: $project, itemId: $item, fieldId: $field, value: $value}
  ) {
    projectV2Item { id }
  }
}
"""
ARCHIVE_CARD = """
mutation($project: ID!, $item: ID!) {
  archiveProjectV2Item(input: {projectId: $project, itemId: $item}) { item { id } }
}
"""

# A function sending a GraphQL document and its variables, returning `data`.
Call = Callable[[str, dict[str, Any]], dict[str, Any]]


class SyncError(Exception):
    """GitHub refused, or the project is not there."""


@dataclass(frozen=True)
class Card:
    """What a ticket's card must show."""

    ticket_id: str
    title: str
    body: str
    release: str
    status: str


@dataclass(frozen=True)
class Item:
    """A card already in the project."""

    item_id: str
    draft_id: str
    title: str
    body: str
    release: str
    status: str


@dataclass(frozen=True)
class Step:
    """One change to the project: `add`, `edit`, `release`, `status` or `archive`."""

    action: str
    ticket_id: str
    card: Card | None = None
    item: Item | None = None

    def line(self) -> str:
        if self.card is None:
            return f"{self.action}: {self.ticket_id}"
        if self.action == "add":
            release = self.card.release or "no release"
            return f"add: {self.card.title} [{release}] [{self.card.status}]"
        value = {"release": self.card.release, "status": self.card.status}.get(self.action)
        suffix = "" if value is None else f" -> {value or 'none'}"
        return f"{self.action}: {self.ticket_id}{suffix}"


def status_of(ticket_status: str) -> str:
    """The built-in `Status` option for a ticket's state."""
    started = ticket_status.startswith(("in progress", "to verify"))
    return "In Progress" if started else "Todo"


def _release_label(release: str, titles: dict[str, str]) -> str:
    return f"{release} · {titles[release]}" if release in titles else release


def cards(root: Path, repo: str) -> list[Card]:
    """A card per open ticket."""
    # A release holds its tickets by their `Release` line or, not migrated yet, by its own lines.
    titles = {f"v{one.version}": one.title for one in tracker.releases(root) if one.version}
    planned = tracker.release_by_ticket(root)
    found = []
    for ticket in tracker.open_tickets(root):
        source = ticket.path.relative_to(root).as_posix()
        link = f"From [{source}](https://github.com/{repo}/blob/develop/{source}), edit it there."
        body = f"{link}\n\n{ticket.body.strip()}"
        found.append(
            Card(
                ticket_id=ticket.ticket_id,
                title=f"{ticket.ticket_id} · {ticket.title}",
                body=body[:BODY_LIMIT],
                release=_release_label(planned.get(ticket.number, ""), titles),
                status=status_of(ticket.field("Status")),
            )
        )
    return found


def closed_ids(root: Path) -> set[str]:
    """Tickets listed as done, this month's and the earlier ones."""
    paths = [root / tracker.DONE, *sorted((root / tracker.DONE_DIR).glob("*.md"))]
    text = "\n".join(path.read_text(encoding="utf-8") for path in paths if path.is_file())
    return set(re.findall(r"^- \*\*[\d-]+\*\* · ([a-z][a-z0-9-]*#T-\d+) ·", text, re.M))


def _same_text(left: str, right: str) -> bool:
    return left.replace("\r\n", "\n").strip() == right.replace("\r\n", "\n").strip()


def plan(wanted: list[Card], items: list[Item], done: set[str]) -> list[Step]:
    """What to change for the project to show `wanted`; empty once it does."""
    existing: dict[str, Item] = {}
    steps: list[Step] = []
    for item in items:
        found = CARD_TITLE.match(item.title)
        if not found:
            continue
        if found[1] in existing:
            steps.append(Step("archive", found[1], item=item))
        else:
            existing[found[1]] = item
    for card in wanted:
        item = existing.pop(card.ticket_id, None)
        if item is None:
            steps.append(Step("add", card.ticket_id, card))
            continue
        if item.title != card.title or not _same_text(item.body, card.body):
            steps.append(Step("edit", card.ticket_id, card, item))
        if item.release != card.release:
            steps.append(Step("release", card.ticket_id, card, item))
        if item.status != card.status:
            steps.append(Step("status", card.ticket_id, card, item))
    for ticket_id, item in existing.items():
        if ticket_id not in done:
            steps.append(Step("archive", ticket_id, item=item))
        elif item.status != "Done":
            closed = Card(ticket_id, item.title, item.body, item.release, "Done")
            steps.append(Step("status", ticket_id, closed, item))
    return steps


class Project:
    """The GitHub Project the backlog is published into."""

    def __init__(self, call: Call, title: str, pause: float = WRITE_PAUSE_SECONDS) -> None:
        self.call = call
        self.pause = pause
        nodes = call(PROJECT_QUERY, {"title": title})["viewer"]["projectsV2"]["nodes"]
        node = next((one for one in nodes if one["title"] == title), None)
        if node is None:
            raise SyncError(f"no project titled '{title}' for this token's account")
        self.project_id: str = node["id"]
        self.fields = {one["name"]: one for one in node["fields"]["nodes"] if one.get("name")}

    def items(self) -> list[Item]:
        found: list[Item] = []
        after = None
        while True:
            data = self.call(ITEMS_QUERY, {"project": self.project_id, "after": after})
            page = data["node"]["items"]
            for node in page["nodes"]:
                content = node.get("content") or {}
                if node.get("isArchived") or "title" not in content:
                    continue
                found.append(
                    Item(
                        item_id=node["id"],
                        draft_id=content["id"],
                        title=content["title"],
                        body=content.get("body") or "",
                        release=(node.get("release") or {}).get("text") or "",
                        status=(node.get("status") or {}).get("name") or "",
                    )
                )
            if not page["pageInfo"]["hasNextPage"]:
                return found
            after = page["pageInfo"]["endCursor"]

    def apply(self, steps: list[Step]) -> None:
        if steps and RELEASE_FIELD not in self.fields:
            data = self._write(CREATE_FIELD, name=RELEASE_FIELD)
            self.fields[RELEASE_FIELD] = data["createProjectV2Field"]["projectV2Field"]
        for step in steps:
            self._apply(step)

    def _write(self, document: str, **variables: object) -> dict[str, Any]:
        if "$project" in document:
            variables["project"] = self.project_id
        data = self.call(document, variables)
        time.sleep(self.pause)
        return data

    def _apply(self, step: Step) -> None:
        card, item = step.card, step.item
        if step.action == "add" and card:
            data = self._write(ADD_CARD, title=card.title, body=card.body)
            item_id = data["addProjectV2DraftIssue"]["projectItem"]["id"]
            self._set_release(item_id, card.release)
            self._set_status(item_id, card.status)
        elif step.action == "archive" and item:
            self._write(ARCHIVE_CARD, item=item.item_id)
        elif step.action == "edit" and card and item:
            self._write(EDIT_CARD, draft=item.draft_id, title=card.title, body=card.body)
        elif step.action == "release" and card and item:
            self._set_release(item.item_id, card.release)
        elif step.action == "status" and card and item:
            self._set_status(item.item_id, card.status)

    def _set_release(self, item_id: str, release: str) -> None:
        field = self.fields[RELEASE_FIELD]["id"]
        self._write(SET_FIELD, item=item_id, field=field, value={"text": release})

    def _set_status(self, item_id: str, status: str) -> None:
        """Left unset when the project has no such option (a `Status` field edited by hand)."""
        field = self.fields.get(STATUS_FIELD) or {}
        option = next((one for one in field.get("options", []) if one["name"] == status), None)
        if option:
            value = {"singleSelectOptionId": option["id"]}
            self._write(SET_FIELD, item=item_id, field=field["id"], value=value)


def github_call(token: str) -> Call:
    """A GraphQL caller authenticated with `token`."""

    def call(document: str, variables: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            GRAPHQL_URL,
            data=json.dumps({"query": document, "variables": variables}).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "User-Agent": "ion-repo-project-sync"},
        )
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            raise SyncError(f"GitHub did not answer: {error}") from error
        if payload.get("errors"):
            raise SyncError("; ".join(str(one.get("message")) for one in payload["errors"]))
        return payload["data"]

    return call


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Publish the backlog into a GitHub Project.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPO))
    parser.add_argument("--title", default=PROJECT_TITLE, help="title of the project")
    parser.add_argument("--dry-run", action="store_true", help="print the changes, write nothing")
    args = parser.parse_args(argv)
    token = os.environ.get("PROJECT_TOKEN", "").strip()
    if not token and not args.dry_run:
        print("PROJECT_TOKEN not set: nothing to do.")
        return 0
    wanted = cards(args.root, args.repo)
    try:
        # A dry run without a token compares with an empty project.
        project = Project(github_call(token), args.title) if token else None
        steps = plan(wanted, project.items() if project else [], closed_ids(args.root))
        if args.dry_run or project is None:
            for step in steps:
                print(step.line())
        else:
            project.apply(steps)
    except SyncError as error:
        print(f"Sync stopped: {error}. Run it again: what is done stays.", file=sys.stderr)
        return 1
    print(f"{len(wanted)} ticket(s), {len(steps)} change(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
