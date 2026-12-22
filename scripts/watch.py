# /// script
# requires-python = ">=3.14"
# dependencies = [
#     "feedparser>=6.0",
#     "httpx>=0.28",
# ]
# ///
"""Weekly technology watch for ion-repo (ion-repo#T-363).

Collects candidate tools from curated awesome-* list diffs, stack newsletter feeds,
Show HN (Algolia), fast-growing dependents on ecosyste.ms, and repeated gap
reports (ion-repo#T-38), then applies a deterministic filter (unseen, ion-repo stack,
has license, released within a year) to leave 5-15 candidates a week.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

ION_REPO_REPO = "antoine-tena/ion-repo"
SHOW_HN_MIN_POINTS = 50
GAP_REPORT_MIN_COUNT = 2
# The titles of ion-score's gap reports, the one before "the Ion standard" included.
GAP_PREFIXES = ("Standard gap: ", "Grid gap: ")
MAX_CANDIDATES = 15
MAX_AGE_DAYS = 365
DEFAULT_SINCE_DAYS = 7

AWESOME_LISTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("vinta/awesome-python", ("python", "cli", "data")),
    ("wsvincent/awesome-django", ("django", "python")),
    ("mjhea0/awesome-fastapi", ("fastapi", "python")),
    ("sorrycc/awesome-javascript", ("js", "nuxt", "next", "astro", "vite-react")),
    ("vuejs/awesome-vue", ("nuxt", "js")),
    ("nuxt/awesome", ("nuxt", "js")),
    ("unicodeveloper/awesome-nextjs", ("next", "js")),
    ("one-a-developer/awesome-astro", ("astro", "js")),
    ("enaqx/awesome-react", ("vite-react", "next", "js")),
    ("tauri-apps/awesome-tauri", ("tauri", "rust", "js")),
    ("akullpp/awesome-java", ("java",)),
    ("veggiemonk/awesome-docker", ("podman",)),
)

NEWSLETTER_FEEDS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("PyCoder's Weekly", "https://pycoders.com/feed/", ("python",)),
    ("Django News", "https://django-news.com/issues.rss", ("django", "python")),
    ("JavaScript Weekly", "https://javascriptweekly.com/rss/", ("js",)),
    ("Vue News", "https://news.vuejs.org/feed.xml", ("nuxt", "js")),
    ("Nuxt Blog", "https://nuxt.com/blog/rss.xml", ("nuxt", "js")),
)

ECOSYSTEMS_REGISTRIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("pypi.org", ("python",)),
    ("npmjs.com", ("js",)),
    ("repo1.maven.org", ("java",)),
)

STACK_KEYWORDS: dict[str, str] = {
    "python": "python",
    "django": "django",
    "fastapi": "fastapi",
    "streamlit": "streamlit",
    "dash": "dash",
    "marimo": "data",
    "ruff": "python",
    "mypy": "python",
    "pytest": "python",
    "uv": "python",
    "javascript": "js",
    "typescript": "js",
    "node": "js",
    "pnpm": "js",
    "vue": "nuxt",
    "nuxt": "nuxt",
    "next.js": "next",
    "nextjs": "next",
    "react": "vite-react",
    "astro": "astro",
    "vite": "vite-react",
    "tauri": "tauri",
    "vitest": "js",
    "playwright": "js",
    "java": "java",
    "maven": "java",
    "docker": "podman",
    "podman": "podman",
    "github actions": "github-actions",
}

GITHUB_LANGUAGE_STACKS: dict[str, str] = {
    "python": "python",
    "javascript": "js",
    "typescript": "js",
    "vue": "nuxt",
    "astro": "astro",
    "java": "java",
    "rust": "tauri",
    "dockerfile": "podman",
}

INVALID_LICENSES = frozenset({"", "none", "noassertion", "unlicensed", "unknown"})
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
GITHUB_REPO_RE = re.compile(r"^https?://github\.com/([^/]+)/([^/#?]+)")
PYPI_PKG_RE = re.compile(r"^https?://pypi\.org/project/([^/#?]+)")
NPM_PKG_RE = re.compile(r"^https?://(?:www\.)?npmjs\.com/package/(@?[^/#?]+(?:/[^/#?]+)?)")
SKIP_LINK_HOSTS = ("img.shields.io", "shields.io", "badgen.net", "travis-ci.org")


@dataclass(frozen=True)
class Candidate:
    key: str
    name: str
    url: str
    description: str
    sources: tuple[str, ...]
    stacks: tuple[str, ...]
    license: str | None = None
    last_release_at: datetime | None = None
    score: int = 1


class FeedParsed(Protocol):
    @property
    def entries(self) -> Sequence[object]: ...


HttpGet = Callable[[str], tuple[int, str]]
ParseFeed = Callable[[str], FeedParsed]


def request_headers(url: str) -> dict[str, str]:
    """GitHub's API alone gets the workflow's token: 60 calls an hour without it, too few to look
    up a week's candidates."""
    headers = {"User-Agent": "weekly-watch/1.0"}
    token = os.environ.get("GH_TOKEN", "")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    return headers


def default_http_get(url: str) -> tuple[int, str]:
    import httpx

    try:
        resp = httpx.get(
            url,
            timeout=15.0,
            follow_redirects=True,
            headers=request_headers(url),
        )
    except httpx.HTTPError:
        return 0, ""
    return resp.status_code, resp.text


def default_parse_feed(text: str) -> FeedParsed:
    import feedparser

    return feedparser.parse(text)  # type: ignore[no-any-return]


def canonical_key(url: str, name: str = "") -> str:
    clean = url.strip().rstrip("/")
    if match := GITHUB_REPO_RE.match(clean):
        owner, repo = match.group(1).lower(), match.group(2).removesuffix(".git").lower()
        return f"github:{owner}/{repo}"
    if match := PYPI_PKG_RE.match(clean):
        return f"pypi:{match.group(1).lower()}"
    if match := NPM_PKG_RE.match(clean):
        return f"npm:{match.group(1).lower()}"
    if clean:
        return f"url:{clean.lower()}"
    return f"name:{name.strip().lower()}"


def infer_stacks_from_text(text: str) -> tuple[str, ...]:
    lower = text.lower()
    found: list[str] = []
    for kw, stack in STACK_KEYWORDS.items():
        if re.search(rf"\b{re.escape(kw)}\b", lower) and stack not in found:
            found.append(stack)
    return tuple(found)


def parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def parse_awesome_diff(diff_text: str, repo: str, stacks: tuple[str, ...]) -> list[Candidate]:
    candidates: list[Candidate] = []
    for line in diff_text.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        content = line[1:].strip()
        match = MD_LINK_RE.search(content)
        if not match:
            continue
        name, url = match.group(1).strip(), match.group(2).strip()
        if any(host in url for host in SKIP_LINK_HOSTS):
            continue
        desc = content[match.end() :].lstrip(" -\u2013\u2014:").strip()
        candidates.append(
            Candidate(
                key=canonical_key(url, name),
                name=name,
                url=url,
                description=desc[:160],
                sources=(f"awesome:{repo}",),
                stacks=stacks,
            )
        )
    return candidates


def default_git_diff_awesome(repo: str, since_days: int) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        clone_dir = Path(tmp) / "repo"
        res = subprocess.run(
            [
                "git",
                "clone",
                "--quiet",
                "--depth=20",
                "--single-branch",
                f"https://github.com/{repo}.git",
                str(clone_dir),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if res.returncode != 0:
            return ""
        base = subprocess.run(
            ["git", "rev-list", "-n", "1", f"--before={since_days} days ago", "HEAD"],
            cwd=clone_dir,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        if not base:
            return ""
        diff = subprocess.run(
            ["git", "diff", base, "HEAD", "--", "README.md"],
            cwd=clone_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        return diff.stdout if diff.returncode == 0 else ""


def collect_awesome_diffs(
    since_days: int = DEFAULT_SINCE_DAYS,
    diff_fn: Callable[[str, int], str] = default_git_diff_awesome,
) -> list[Candidate]:
    out: list[Candidate] = []
    for repo, stacks in AWESOME_LISTS:
        diff_text = diff_fn(repo, since_days)
        if diff_text:
            out.extend(parse_awesome_diff(diff_text, repo, stacks))
    return out


def _entry_published_at(entry: object) -> datetime | None:
    parsed = getattr(entry, "published_parsed", None) or getattr(entry, "updated_parsed", None)
    if parsed is None:
        return None
    try:
        return datetime.fromtimestamp(time.mktime(parsed), tz=UTC)
    except TypeError, ValueError, OverflowError:
        return None


def collect_feeds(
    http_get: HttpGet = default_http_get,
    parse_feed: ParseFeed = default_parse_feed,
    since_days: int = DEFAULT_SINCE_DAYS,
    now: datetime | None = None,
) -> list[Candidate]:
    now_dt = now or datetime.now(UTC)
    cutoff = now_dt - timedelta(days=since_days)
    out: list[Candidate] = []
    for feed_name, feed_url, stacks in NEWSLETTER_FEEDS:
        status, body = http_get(feed_url)
        if status != 200 or not body:
            continue
        parsed = parse_feed(body)
        for entry in getattr(parsed, "entries", ()):
            pub = _entry_published_at(entry)
            if pub is not None and pub < cutoff:
                continue
            title = str(getattr(entry, "title", "") or "").strip()
            link = str(getattr(entry, "link", "") or "").strip()
            summary = str(getattr(entry, "summary", "") or "")
            if link and ("github.com/" in link or "pypi.org/" in link or "npmjs.com/" in link):
                out.append(
                    Candidate(
                        key=canonical_key(link, title),
                        name=title or link,
                        url=link,
                        description=re.sub(r"<[^>]+>", "", summary).strip()[:160],
                        sources=(f"feed:{feed_name}",),
                        stacks=stacks,
                        last_release_at=pub,
                    )
                )
            for match in re.finditer(
                r"https?://(?:github\.com/[^/\s\"'<>]+/[^/\s\"'<>#?]+|"
                r"pypi\.org/project/[^/\s\"'<>#?]+|"
                r"(?:www\.)?npmjs\.com/package/@?[^/\s\"'<>#?]+(?:/[^/\s\"'<>#?]+)?)",
                summary,
            ):
                found_url = match.group(0).rstrip(".,);")
                out.append(
                    Candidate(
                        key=canonical_key(found_url),
                        name=found_url.rsplit("/", 1)[-1],
                        url=found_url,
                        description=title[:160],
                        sources=(f"feed:{feed_name}",),
                        stacks=stacks,
                        last_release_at=pub,
                    )
                )
    return out


def collect_show_hn(
    http_get: HttpGet = default_http_get,
    min_points: int = SHOW_HN_MIN_POINTS,
    since_days: int = DEFAULT_SINCE_DAYS,
    now: datetime | None = None,
) -> list[Candidate]:
    now_dt = now or datetime.now(UTC)
    cutoff_ts = int((now_dt - timedelta(days=since_days)).timestamp())
    api_url = (
        "https://hn.algolia.com/api/v1/search"
        f"?tags=show_hn&numericFilters=points>={min_points},created_at_i>={cutoff_ts}"
    )
    status, body = http_get(api_url)
    if status != 200 or not body:
        return []
    try:
        hits = json.loads(body).get("hits", [])
    except json.JSONDecodeError:
        return []
    out: list[Candidate] = []
    for hit in hits:
        title = str(hit.get("title") or "").strip()
        object_id = str(hit.get("objectID") or "").strip()
        url = str(hit.get("url") or f"https://news.ycombinator.com/item?id={object_id}").strip()
        points = int(hit.get("points") or 0)
        created_at = parse_iso_datetime(hit.get("created_at"))
        stacks = infer_stacks_from_text(title)
        out.append(
            Candidate(
                key=canonical_key(url, title),
                name=title.removeprefix("Show HN:").strip() or title,
                url=url,
                description="",
                sources=(f"show_hn ({points} pts)",),
                stacks=stacks,
                last_release_at=created_at,
                score=points,
            )
        )
    return out


def collect_ecosystems(
    http_get: HttpGet = default_http_get,
    prev_dependents: dict[str, int] | None = None,
) -> tuple[list[Candidate], dict[str, int]]:
    prev = prev_dependents or {}
    current: dict[str, int] = dict(prev)
    growth_items: list[tuple[int, Candidate]] = []

    for registry, stacks in ECOSYSTEMS_REGISTRIES:
        url = (
            f"https://packages.ecosyste.ms/api/v1/registries/{registry}/packages"
            "?sort=dependent_packages_count&order=desc&per_page=30"
        )
        status, body = http_get(url)
        if status != 200 or not body:
            continue
        try:
            packages = json.loads(body)
        except json.JSONDecodeError:
            continue
        if not isinstance(packages, list):
            continue
        for pkg in packages:
            name = str(pkg.get("name") or "").strip()
            if not name:
                continue
            dep_count = int(pkg.get("dependent_packages_count") or 0)
            pkg_key = f"{registry}:{name.lower()}"
            old_count = prev.get(pkg_key)
            current[pkg_key] = dep_count
            if old_count is None:
                continue
            delta = dep_count - old_count
            if delta <= 0:
                continue
            repo_url = str(pkg.get("repository_url") or pkg.get("homepage") or "").strip()
            pkg_url = repo_url or f"https://{registry}/package/{name}"
            licenses = str(pkg.get("licenses") or "").strip() or None
            latest_at = parse_iso_datetime(pkg.get("latest_release_published_at"))
            growth_items.append(
                (
                    delta,
                    Candidate(
                        key=canonical_key(pkg_url, name),
                        name=name,
                        url=pkg_url,
                        description=str(pkg.get("description") or "").strip()[:160],
                        sources=(f"ecosyste.ms (+{delta} dependents)",),
                        stacks=stacks,
                        license=licenses,
                        last_release_at=latest_at,
                        score=delta,
                    ),
                )
            )
    growth_items.sort(key=lambda item: item[0], reverse=True)
    return [cand for _, cand in growth_items[:15]], current


def collect_gap_reports(
    http_get: HttpGet = default_http_get,
    min_count: int = GAP_REPORT_MIN_COUNT,
) -> list[Candidate]:
    url = f"https://api.github.com/repos/{ION_REPO_REPO}/issues?state=open&per_page=100"
    status, body = http_get(url)
    if status != 200 or not body:
        return []
    try:
        issues = json.loads(body)
    except json.JSONDecodeError:
        return []
    if not isinstance(issues, list):
        return []
    out: list[Candidate] = []
    for issue in issues:
        title = str(issue.get("title") or "")
        prefix = next((known for known in GAP_PREFIXES if title.startswith(known)), None)
        if prefix is None:
            continue
        subject = title.removeprefix(prefix).strip()
        reactions = issue.get("reactions") or {}
        count = 1 + int(reactions.get("+1") or 0)
        if count < min_count:
            continue
        issue_url = str(issue.get("html_url") or "").strip()
        updated_at = parse_iso_datetime(issue.get("updated_at"))
        stacks = infer_stacks_from_text(f"{subject} {issue.get('body') or ''}")
        out.append(
            Candidate(
                key=f"gap:{subject.lower()}",
                name=subject,
                url=issue_url,
                description="Repeated standard gap report (ion-repo#T-38)",
                sources=(f"gap_report ({count} reports)",),
                stacks=stacks or ("python",),
                license="reported",
                last_release_at=updated_at,
                score=count * 10,
            )
        )
    return out


def merge_candidates(candidates: list[Candidate]) -> list[Candidate]:
    merged: dict[str, Candidate] = {}
    for cand in candidates:
        existing = merged.get(cand.key)
        if existing is None:
            merged[cand.key] = cand
            continue
        sources = tuple(dict.fromkeys((*existing.sources, *cand.sources)))
        stacks = tuple(dict.fromkeys((*existing.stacks, *cand.stacks)))
        merged[cand.key] = replace(
            existing,
            description=existing.description or cand.description,
            sources=sources,
            stacks=stacks,
            license=existing.license or cand.license,
            last_release_at=existing.last_release_at or cand.last_release_at,
            score=existing.score + cand.score,
        )
    return list(merged.values())


def enrich_candidate(cand: Candidate, http_get: HttpGet = default_http_get) -> Candidate:
    if cand.license and cand.last_release_at and cand.stacks:
        return cand
    if match := GITHUB_REPO_RE.match(cand.url):
        owner, repo = match.group(1), match.group(2).removesuffix(".git")
        status, body = http_get(f"https://api.github.com/repos/{owner}/{repo}")
        if status == 200 and body:
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return cand
            lic_info = data.get("license") or {}
            lic = cand.license or (lic_info.get("spdx_id") if isinstance(lic_info, dict) else None)
            pushed = cand.last_release_at or parse_iso_datetime(data.get("pushed_at"))
            stacks = list(cand.stacks)
            lang = str(data.get("language") or "").lower()
            if lang in GITHUB_LANGUAGE_STACKS and GITHUB_LANGUAGE_STACKS[lang] not in stacks:
                stacks.append(GITHUB_LANGUAGE_STACKS[lang])
            for topic in data.get("topics") or ():
                if str(topic).lower() in STACK_KEYWORDS:
                    mapped = STACK_KEYWORDS[str(topic).lower()]
                    if mapped not in stacks:
                        stacks.append(mapped)
            desc = cand.description or str(data.get("description") or "").strip()[:160]
            return replace(
                cand,
                description=desc,
                stacks=tuple(stacks),
                license=lic,
                last_release_at=pushed,
            )
    if match := PYPI_PKG_RE.match(cand.url):
        pkg = match.group(1)
        status, body = http_get(f"https://pypi.org/pypi/{pkg}/json")
        if status == 200 and body:
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return cand
            info = data.get("info") or {}
            lic = cand.license or str(info.get("license") or "").strip() or None
            releases = data.get("releases") or {}
            latest_at = cand.last_release_at
            if latest_at is None and releases:
                times = [
                    parse_iso_datetime(f.get("upload_time_iso_8601"))
                    for files in releases.values()
                    for f in files
                    if isinstance(f, dict)
                ]
                valid_times = [t for t in times if t is not None]
                if valid_times:
                    latest_at = max(valid_times)
            return replace(
                cand,
                stacks=cand.stacks or ("python",),
                license=lic,
                last_release_at=latest_at,
            )
    return cand


def has_valid_license(lic: str | None) -> bool:
    if not lic:
        return False
    return lic.strip().lower() not in INVALID_LICENSES


def filter_candidates(
    candidates: list[Candidate],
    seen: set[str],
    now: datetime | None = None,
    max_candidates: int = MAX_CANDIDATES,
) -> list[Candidate]:
    now_dt = now or datetime.now(UTC)
    cutoff = now_dt - timedelta(days=MAX_AGE_DAYS)
    kept: list[Candidate] = []
    for cand in candidates:
        if cand.key in seen:
            continue
        if not cand.stacks:
            continue
        if not has_valid_license(cand.license):
            continue
        if cand.last_release_at is None or cand.last_release_at < cutoff:
            continue
        kept.append(cand)
    kept.sort(key=lambda c: (-len(c.sources), -c.score, c.name.lower()))
    return kept[:max_candidates]


def as_plain_text(text: str) -> str:
    """Text of an outside page, safe in an issue: one line, no link or tag, nobody notified."""
    text = " ".join(re.sub(r"[\[\]<>`*]", "", text).split())
    return text.replace("@", "@\u200b")


def format_issue_body(candidates: list[Candidate]) -> str:
    if not candidates:
        return ""
    lines = [
        "Weekly technology watch candidates for `ion-repo` / `ion-score` "
        "(judge with `/watch`, add accepted tools at `assess` only):",
        "",
    ]
    for cand in candidates:
        stacks = ", ".join(cand.stacks)
        sources = ", ".join(cand.sources)
        desc = f" — {as_plain_text(cand.description)}" if cand.description else ""
        name = as_plain_text(cand.name)
        lines.append(f"- **[{name}]({cand.url})** (`{stacks}`){desc} — sources: {sources}")
    return "\n".join(lines) + "\n"


def load_state(path: Path) -> dict[str, dict[str, object]]:
    if not path.is_file():
        return {"seen": {}, "ecosystems_dependents": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        return {"seen": {}, "ecosystems_dependents": {}}
    return {
        "seen": dict(data.get("seen") or {}),
        "ecosystems_dependents": dict(data.get("ecosystems_dependents") or {}),
    }


def save_state(path: Path, state: dict[str, dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run_watch(
    state_path: Path,
    since_days: int = DEFAULT_SINCE_DAYS,
    http_get: HttpGet = default_http_get,
    parse_feed: ParseFeed = default_parse_feed,
    diff_fn: Callable[[str, int], str] = default_git_diff_awesome,
    now: datetime | None = None,
) -> tuple[list[Candidate], str]:
    now_dt = now or datetime.now(UTC)
    state = load_state(state_path)
    seen = set(state["seen"].keys())

    raw: list[Candidate] = []
    raw.extend(collect_awesome_diffs(since_days=since_days, diff_fn=diff_fn))
    raw.extend(
        collect_feeds(http_get=http_get, parse_feed=parse_feed, since_days=since_days, now=now_dt)
    )
    raw.extend(collect_show_hn(http_get=http_get, since_days=since_days, now=now_dt))
    eco_cands, new_dependents = collect_ecosystems(
        http_get=http_get, prev_dependents=state["ecosystems_dependents"]
    )
    raw.extend(eco_cands)
    raw.extend(collect_gap_reports(http_get=http_get))

    merged = [c for c in merge_candidates(raw) if c.key not in seen]
    enriched = [enrich_candidate(c, http_get=http_get) for c in merged]
    selected = filter_candidates(enriched, seen=seen, now=now_dt)

    today = now_dt.date().isoformat()
    for cand in enriched:
        state["seen"].setdefault(cand.key, today)
    state["ecosystems_dependents"] = new_dependents
    save_state(state_path, state)

    return selected, format_issue_body(selected)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run weekly technology watch for ion-repo.")
    parser.add_argument("--state", type=Path, default=Path(".watch-state.json"))
    parser.add_argument("--markdown", type=Path, default=None)
    parser.add_argument("--since-days", type=int, default=DEFAULT_SINCE_DAYS)
    args = parser.parse_args(argv)

    selected, body = run_watch(state_path=args.state, since_days=args.since_days)
    if args.markdown is not None:
        args.markdown.write_text(body, encoding="utf-8")
    elif body:
        sys.stdout.write(body)
    print(f"watch: {len(selected)} candidate(s) selected", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
