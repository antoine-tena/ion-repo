"""What each judgment gap costs, logged per rule, and the fixes made twice (ion-repo#T-137, O17).

One JSON line per gap worked, in `~/.local/state/ion-repo/modernize/log.jsonl`: points won, tokens
spent, items left on the roadmap, and a short pattern saying how the gap was closed. All of it is
measured but the pattern: the score before and after the commit, the tokens from the session's
transcript. A `(rule, pattern)` pair met twice, in one repo or across repos, is a converter
candidate: the script then repeats what Claude invented once.
"""

import datetime
import json
import os
from collections import defaultdict
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from ion_repo import config
from ion_repo.modernize import standard
from ion_repo.pause import SESSION_VARIABLE
from ion_repo.shell import KilnError

MIN_OCCURRENCES = 2
# A pattern may leave for ion-repo's public issues: a few words on the technique, never a path.
MAX_PATTERN = 80
PATH_SEPARATORS = ("/", "\\")
USAGE_KEYS = (
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
)


@dataclass(frozen=True)
class Entry:
    rule: str
    pattern: str  # "" for an attempt that closed nothing: its cost counts, it repeats nothing
    repo: str
    points_won: int = 0
    tokens_spent: int = 0  # 0: unknown
    items_left: int = 0
    commit: str = ""
    session: str = ""
    recorded_at: str = ""


@dataclass(frozen=True)
class RuleStats:
    rule: str
    runs: int
    points_won: int
    tokens_spent: int
    items_left: int
    repos: int
    patterns: tuple[str, ...]


@dataclass(frozen=True)
class Candidate:
    rule: str
    pattern: str
    occurrences: int
    repo_count: int
    points_won: int
    tokens_spent: int

    @property
    def key(self) -> str:
        return f"{self.rule}::{self.pattern}"


def state_dir() -> Path:
    return config.state_dir() / "modernize"


def log_path() -> Path:
    return state_dir() / "log.jsonl"


def clean_pattern(pattern: str) -> str:
    """One spelling per pattern, so that the same fix counts twice."""
    cleaned = " ".join(pattern.replace("`", " ").replace('"', " ").lower().split()).rstrip(". ")
    if len(cleaned) > MAX_PATTERN or any(mark in cleaned for mark in PATH_SEPARATORS):
        raise KilnError(
            f"a pattern is the technique in a few words ({MAX_PATTERN} characters at most), "
            "without a path or a private name: it may be proposed to ion-repo"
        )
    return cleaned


def load() -> list[Entry]:
    """Every entry; a line cut short by an interrupted write is left out."""
    path = log_path()
    if not path.is_file():
        return []
    names = {field.name for field in fields(Entry)}
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            data = json.loads(line)
            entries.append(Entry(**{key: value for key, value in data.items() if key in names}))
        except ValueError, TypeError, AttributeError:
            continue
    return entries


def append(entry: Entry) -> bool:
    """False when this commit is logged already: logging it twice would invent a repetition."""
    if entry.commit and any(
        (known.repo, known.rule, known.commit) == (entry.repo, entry.rule, entry.commit)
        for known in load()
    ):
        return False
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
    return True


def now() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat()


def record(
    root: Path,
    rule: str,
    pattern: str,
    *,
    commit: str = "HEAD",
    points_won: int | None = None,
    tokens_spent: int | None = None,
) -> tuple[Entry, bool]:
    """Logs the gap `commit` closed; what is not given is measured. Returns it, and whether new."""
    canonical = standard.known_rule(rule).id
    cleaned = clean_pattern(pattern)
    if (points_won or 0) < 0 or (tokens_spent or 0) < 0:
        raise KilnError("points won and tokens spent cannot be negative")
    sha = standard.git(root, "rev-parse", "--verify", f"{commit}^{{commit}}")
    after = standard.score_at(root, sha)
    if points_won is None:
        before = standard.score_at(root, f"{sha}^")
        points_won = max(0, (after.score or 0) - (before.score or 0))
    session = os.environ.get(SESSION_VARIABLE, "")
    entry = Entry(
        rule=canonical,
        pattern=cleaned,
        repo=standard.main_tree(root).name,
        points_won=points_won,
        tokens_spent=session_tokens(session) if tokens_spent is None else tokens_spent,
        items_left=len(after.roadmap()),
        commit=sha,
        session=session,
        recorded_at=now(),
    )
    return entry, append(entry)


def session_tokens(session: str) -> int:
    """Tokens (input, cache included, and output) this Claude Code session spent since its last
    logged gap, read from its transcript; 0 when there is none to read."""
    if not session or any(mark in session for mark in PATH_SEPARATORS):
        return 0
    since = max(
        (_time(entry.recorded_at) for entry in load() if entry.session == session),
        default=_time(""),
    )
    claude_dir = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    spent: dict[str, int] = {}
    for transcript in claude_dir.glob(f"projects/*/{session}.jsonl"):
        for line in transcript.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                data = json.loads(line)
                message = data["message"]
                if _time(data["timestamp"]) > since:
                    # One line per block of a message, each with the whole message's usage.
                    spent[message["id"]] = tokens_of(message["usage"])
            except ValueError, TypeError, KeyError:
                continue
    return sum(spent.values())


def tokens_of(usage: object) -> int:
    if not isinstance(usage, dict):
        return 0
    return sum(value for key in USAGE_KEYS if isinstance(value := usage.get(key), int))


def _time(written: str) -> datetime.datetime:
    try:
        return datetime.datetime.fromisoformat(written)
    except ValueError:
        return datetime.datetime.min.replace(tzinfo=datetime.UTC)


def stats(entries: list[Entry]) -> list[RuleStats]:
    """Per rule, the costliest first."""
    by_rule: dict[str, list[Entry]] = defaultdict(list)
    for entry in entries:
        by_rule[entry.rule].append(entry)
    found = [
        RuleStats(
            rule=rule,
            runs=len(group),
            points_won=sum(entry.points_won for entry in group),
            tokens_spent=sum(entry.tokens_spent for entry in group),
            items_left=group[-1].items_left,
            repos=len({entry.repo for entry in group}),
            patterns=tuple(dict.fromkeys(entry.pattern for entry in group if entry.pattern)),
        )
        for rule, group in by_rule.items()
    ]
    return sorted(found, key=lambda item: (-item.tokens_spent, -item.points_won, item.rule))


def candidates(entries: list[Entry]) -> list[Candidate]:
    """The `(rule, pattern)` pairs fixed at least twice, the most repeated first."""
    groups: dict[tuple[str, str], list[Entry]] = defaultdict(list)
    for entry in entries:
        if entry.pattern:
            groups[entry.rule, entry.pattern].append(entry)
    found = [
        Candidate(
            rule=rule,
            pattern=pattern,
            occurrences=len(group),
            repo_count=len({entry.repo for entry in group}),
            points_won=sum(entry.points_won for entry in group),
            tokens_spent=sum(entry.tokens_spent for entry in group),
        )
        for (rule, pattern), group in groups.items()
        if len(group) >= MIN_OCCURRENCES
    ]
    return sorted(
        found, key=lambda item: (-item.occurrences, -item.tokens_spent, item.rule, item.pattern)
    )
