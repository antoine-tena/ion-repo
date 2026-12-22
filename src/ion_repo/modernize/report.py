"""What a night did, written for the morning."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Outcome:
    rule: str
    title: str
    status: str
    branch: str
    seconds: float = 0
    tokens: int = 0
    detail: str = ""
    pr_url: str = ""
    flagged: tuple[str, ...] = ()
    ends_night: bool = False  # what stopped this item would stop the next ones too


@dataclass
class Night:
    repo: str
    item_minutes: int
    night_minutes: int
    planned: list[str] = field(default_factory=list)
    outcomes: list[Outcome] = field(default_factory=list)
    deferred: list[str] = field(default_factory=list)
    by_hand: list[str] = field(default_factory=list)  # GitHub settings: no file closes them


def format_report(night: Night) -> str:
    opened = sum(outcome.status == "pr_opened" for outcome in night.outcomes)
    tokens = sum(outcome.tokens for outcome in night.outcomes)
    lines = [
        f"# Modernize report: {night.repo}",
        "",
        f"- Budget: {night.item_minutes} min per item, {night.night_minutes} min for the night",
        f"- Pull requests opened: {opened} of {len(night.outcomes)} item(s) worked",
        f"- Tokens: {tokens}",
        "",
    ]
    for outcome in night.outcomes:
        said = outcome.pr_url or outcome.detail
        lines.append(
            f"- **{outcome.rule}** `{outcome.status}` on `{outcome.branch}` "
            f"({outcome.seconds / 60:.0f} min){f': {said}' if said else ''}"
        )
        lines += [f"  - out of scope: `{line}`" for line in outcome.flagged]
    if night.deferred:
        lines += ["", f"Not worked: {', '.join(night.deferred)}."]
    if night.by_hand:
        lines += ["", f"Left to you, GitHub settings: {', '.join(night.by_hand)}."]
    return "\n".join(lines) + "\n"


def write_report(path: Path, night: Night) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(format_report(night), encoding="utf-8")
