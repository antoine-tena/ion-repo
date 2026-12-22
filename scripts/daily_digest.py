"""Daily digest mail for ion-repo: issues, pull requests, discussions, gap reports.

    uv run --no-project scripts/daily_digest.py --dry-run

Fetches the last 24 hours of GitHub activity (opened issues/PRs/discussions, items waiting for
the maintainer, and ion-repo#T-38 gap reports), formats a one-line-per-item plain-text recap
without using any LLM tokens, optionally prepends a free-tier GitHub Models summary when
requested, and emails it via SMTP. Nothing is sent on an empty day, and nothing is even asked
while the MAIL_* variables are absent. The workflow's log is public: no address is printed.
"""

from __future__ import annotations

import argparse
import json
import os
import smtplib
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Any

GITHUB_API = "https://api.github.com"
GITHUB_MODELS_URL = "https://models.github.ai/inference/chat/completions"
DEFAULT_REPO = "antoine-tena/ion-repo"
DEFAULT_MAINTAINER = "antoine-tena"
DEFAULT_HOURS = 24
DEFAULT_PORT = 587
REQUEST_TIMEOUT = 20

# "Grid …": the titles ion-score gave before "the Ion standard".
GAP_TITLE_PREFIXES = ("standard gap:", "standard misfire:", "grid gap:", "grid misfire:")
GAP_LABEL = "gap-report"

DISCUSSIONS_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    discussions(first: 50, orderBy: {field: CREATED_AT, direction: DESC}) {
      nodes {
        number
        title
        url
        createdAt
        author {
          login
        }
      }
    }
  }
}
"""


@dataclass(frozen=True)
class DigestItem:
    """One line in the daily digest."""

    kind: str
    number: int
    title: str
    url: str
    author: str
    thumbs_up: int = 0

    def format_line(self) -> str:
        """Render the item as a single line with its link."""
        reactions = f" (👍 {self.thumbs_up})" if self.thumbs_up > 0 else ""
        return (
            f"- {self.kind} #{self.number}: {self.title}{reactions}"
            f" (by @{self.author}) — {self.url}"
        )


@dataclass(frozen=True)
class DigestData:
    """Collected sections for a single digest run."""

    opened: list[DigestItem] = field(default_factory=list)
    waiting: list[DigestItem] = field(default_factory=list)
    gap_reports: list[DigestItem] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        """Return True when there is nothing to report."""
        return not (self.opened or self.waiting or self.gap_reports)

    @property
    def total_items(self) -> int:
        """Total number of items across all sections."""
        return len(self.opened) + len(self.waiting) + len(self.gap_reports)


@dataclass(frozen=True)
class MailConfig:
    """SMTP configuration loaded from environment variables."""

    host: str
    port: int
    user: str
    password: str
    sender: str
    recipient: str

    @classmethod
    def from_env(cls) -> MailConfig | None:
        """Return MailConfig if all required variables are set, else None."""
        host = os.environ.get("MAIL_HOST", "").strip()
        user = os.environ.get("MAIL_USER", "").strip()
        password = os.environ.get("MAIL_PASSWORD", "").strip()
        recipient = os.environ.get("MAIL_TO", "").strip()
        if not (host and user and password and recipient):
            return None
        port_raw = os.environ.get("MAIL_PORT", str(DEFAULT_PORT)).strip()
        port = int(port_raw) if port_raw.isdigit() else DEFAULT_PORT
        sender = os.environ.get("MAIL_FROM", "").strip() or user
        return cls(
            host=host,
            port=port,
            user=user,
            password=password,
            sender=sender,
            recipient=recipient,
        )


def parse_iso(value: str) -> datetime:
    """Parse an ISO-8601 timestamp from GitHub into a UTC-aware datetime."""
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def is_gap_report(issue: dict[str, Any]) -> bool:
    """Return True if an issue is an ion-repo#T-38 gap or misfire report."""
    title = str(issue.get("title", "")).strip().lower()
    if title.startswith(GAP_TITLE_PREFIXES):
        return True
    labels = issue.get("labels") or []
    return any(str(label.get("name", "")).lower() == GAP_LABEL for label in labels)


def _github_request(
    url: str,
    *,
    token: str = "",
    payload: dict[str, Any] | None = None,
) -> dict[str, Any] | list[Any]:
    """Perform a JSON request against GitHub API."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "ion-repo-daily-digest",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_open_issues_and_prs(repo: str, token: str = "") -> list[dict[str, Any]]:
    """Fetch recently updated open issues and pull requests for a repository."""
    url = f"{GITHUB_API}/repos/{repo}/issues?state=open&sort=updated&direction=desc&per_page=100"
    result = _github_request(url, token=token)
    return list(result) if isinstance(result, list) else []


def fetch_recent_discussions(repo: str, token: str = "") -> list[dict[str, Any]]:
    """Fetch recent discussions via GitHub GraphQL API; returns [] if unavailable."""
    if not token or "/" not in repo:
        return []
    owner, name = repo.split("/", 1)
    try:
        resp = _github_request(
            f"{GITHUB_API}/graphql",
            token=token,
            payload={"query": DISCUSSIONS_QUERY, "variables": {"owner": owner, "name": name}},
        )
    except urllib.error.URLError, TimeoutError, json.JSONDecodeError:
        return []
    if not isinstance(resp, dict) or resp.get("errors"):
        return []
    nodes = (((resp.get("data") or {}).get("repository") or {}).get("discussions") or {}).get(
        "nodes"
    )
    return list(nodes) if isinstance(nodes, list) else []


def _author_login(item: dict[str, Any], key: str = "user") -> str:
    actor = item.get(key) or {}
    return str(actor.get("login") or "ghost")


def _thumbs_up_count(issue: dict[str, Any]) -> int:
    reactions = issue.get("reactions") or {}
    count = reactions.get("+1", 0)
    return int(count) if isinstance(count, int) else 0


def build_digest(
    issues_and_prs: list[dict[str, Any]],
    discussions: list[dict[str, Any]],
    *,
    since: datetime,
    maintainer: str = DEFAULT_MAINTAINER,
) -> DigestData:
    """Categorize GitHub items into opened, waiting for maintainer, and gap reports."""
    opened: list[DigestItem] = []
    waiting: list[DigestItem] = []
    gap_reports: list[DigestItem] = []
    opened_numbers: set[int] = set()

    for raw in issues_and_prs:
        number = int(raw["number"])
        title = str(raw["title"])
        url = str(raw["html_url"])
        author = _author_login(raw)
        created_at = parse_iso(str(raw["created_at"]))
        updated_at = parse_iso(str(raw["updated_at"]))
        is_pr = "pull_request" in raw

        if not is_pr and is_gap_report(raw):
            if created_at >= since or updated_at >= since:
                gap_reports.append(
                    DigestItem(
                        kind="Gap",
                        number=number,
                        title=title,
                        url=url,
                        author=author,
                        thumbs_up=_thumbs_up_count(raw),
                    )
                )
            continue

        kind = "PR" if is_pr else "Issue"
        if created_at >= since:
            opened.append(DigestItem(kind=kind, number=number, title=title, url=url, author=author))
            opened_numbers.add(number)

        reviewers = {
            str(r.get("login", ""))
            for r in (raw.get("requested_reviewers") or [])
            if isinstance(r, dict)
        }
        assignees = {
            str(a.get("login", "")) for a in (raw.get("assignees") or []) if isinstance(a, dict)
        }
        is_draft = bool(raw.get("draft", False))
        waits_for_review = is_pr and not is_draft and maintainer in reviewers
        active_external = (
            updated_at >= since and author != maintainer and number not in opened_numbers
        )
        assigned_active = maintainer in assignees and updated_at >= since

        if waits_for_review or (not is_draft and active_external) or assigned_active:
            waiting.append(
                DigestItem(kind=kind, number=number, title=title, url=url, author=author)
            )

    for disc in discussions:
        created_at = parse_iso(str(disc["createdAt"]))
        if created_at >= since:
            opened.append(
                DigestItem(
                    kind="Discussion",
                    number=int(disc["number"]),
                    title=str(disc["title"]),
                    url=str(disc["url"]),
                    author=_author_login(disc, key="author"),
                )
            )

    return DigestData(opened=opened, waiting=waiting, gap_reports=gap_reports)


def format_digest(
    data: DigestData,
    *,
    repo: str,
    date_str: str,
    maintainer: str = DEFAULT_MAINTAINER,
) -> tuple[str, str]:
    """Format the digest subject and plain-text body."""
    subject = f"[{repo}] Daily digest — {date_str}"
    sections: list[str] = [f"{repo} daily digest — {date_str}"]

    if data.opened:
        sections.append("\nOpened\n" + "\n".join(item.format_line() for item in data.opened))
    if data.waiting:
        sections.append(
            f"\nWaiting for {maintainer}\n" + "\n".join(item.format_line() for item in data.waiting)
        )
    if data.gap_reports:
        sections.append(
            "\nGap reports\n" + "\n".join(item.format_line() for item in data.gap_reports)
        )

    return subject, "\n".join(sections) + "\n"


def summarize_with_github_models(
    body: str,
    *,
    token: str,
    model: str = "openai/gpt-4o-mini",
) -> str | None:
    """Optionally summarize a dense digest via GitHub Models free tier; None on failure."""
    if not token:
        return None
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Summarize this GitHub daily digest in 2 concise plain-text sentences "
                    "highlighting what needs the maintainer's attention first."
                ),
            },
            {"role": "user", "content": body},
        ],
        "max_tokens": 150,
        "temperature": 0.2,
    }
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    req = urllib.request.Request(
        GITHUB_MODELS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        choices = result.get("choices") or []
        content = ((choices[0].get("message") or {}).get("content") or "").strip()
        return content or None
    except urllib.error.URLError, TimeoutError, json.JSONDecodeError, IndexError, KeyError:
        return None


def send_mail(config: MailConfig, subject: str, body: str) -> None:
    """Send a plain-text email over SMTP (SSL on 465, STARTTLS otherwise)."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = config.sender
    msg["To"] = config.recipient
    msg.set_content(body)

    if config.port == 465:
        with smtplib.SMTP_SSL(config.host, config.port, timeout=REQUEST_TIMEOUT) as smtp:
            smtp.login(config.user, config.password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(config.host, config.port, timeout=REQUEST_TIMEOUT) as smtp:
            smtp.starttls()
            smtp.login(config.user, config.password)
            smtp.send_message(msg)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(description="Send the daily GitHub digest mail.")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPO))
    parser.add_argument(
        "--maintainer", default=os.environ.get("DIGEST_MAINTAINER", DEFAULT_MAINTAINER)
    )
    parser.add_argument("--hours", type=int, default=DEFAULT_HOURS)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--summarize",
        action="store_true",
        default=os.environ.get("DIGEST_SUMMARIZE", "").lower() in {"1", "true", "yes"},
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the daily digest pipeline."""
    args = parse_args(argv)
    config = MailConfig.from_env()
    if config is None and not args.dry_run:
        print("Mail credentials not configured: nothing to do.")
        return 0
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    now = datetime.now(UTC)
    since = now - timedelta(hours=args.hours)

    issues_and_prs = fetch_open_issues_and_prs(args.repo, token=token)
    discussions = fetch_recent_discussions(args.repo, token=token)
    data = build_digest(issues_and_prs, discussions, since=since, maintainer=args.maintainer)

    if data.is_empty:
        print("Empty day: nothing to send.")
        return 0

    subject, body = format_digest(
        data,
        repo=args.repo,
        date_str=now.strftime("%Y-%m-%d"),
        maintainer=args.maintainer,
    )
    if args.summarize:
        summary = summarize_with_github_models(body, token=token)
        if summary:
            body = f"Summary: {summary}\n\n{body}"

    if args.dry_run or config is None:
        print(f"Subject: {subject}\n\n{body}")
        return 0

    try:
        send_mail(config, subject, body)
    except (smtplib.SMTPException, OSError) as error:
        # The message may quote an address: only its type reaches the log.
        print(f"Mail not sent: {type(error).__name__}.", file=sys.stderr)
        return 1
    print(f"Digest sent ({data.total_items} item(s)).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
