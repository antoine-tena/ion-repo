"""Draw the pages of the Ion standard, `docs/standard/`, from the rule files of ion-score.

    uv run python scripts/standard_pages.py

A page per theme (every rule in full when it is scored or on trial, one line for a draft) and
the index. Nothing there is written by hand: a rule changes in ion-score, its new release enters
`uv.lock`, and this script draws the pages again. `tests/test_docs.py` fails when they lag.
"""

from collections.abc import Iterable
from pathlib import Path

from ion_score.model import THEMES, Rule, load_rules

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "docs/standard"
MARK = "<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->"

# Each theme's name and what it speaks of; the closed list is ion-score's `THEMES`.
ABOUT = {
    "structure": ("Structure", "where things live in the repo, and how a reader finds them"),
    "code-standards": ("Code standards", "linters, naming, and the habits that hide bugs"),
    "api-typing": ("Typing and API contracts", "static types, and the contract between two sides"),
    "architecture": ("Architecture", "which part of the code may call which"),
    "data-migrations": ("Data and migrations", "the database schema and how it changes"),
    "background-tasks": ("Background tasks", "work done outside a request"),
    "concurrency": ("Concurrency", "two things happening at the same time"),
    "cache": ("Cache", "what is kept, for how long, and what empties it"),
    "errors-logs": ("Errors and logs", "what is caught, and what is written down"),
    "app-security": ("Application security", "secrets, injections, sessions and permissions"),
    "personal-data": ("Personal data", "what is stored about a person, and for how long"),
    "supply-chain": ("Supply chain", "dependencies, images and actions written by others"),
    "tests": ("Tests", "what proves that a change is safe"),
    "performance": ("Performance", "queries, page weight and response times"),
    "front-accessibility": ("Front end and accessibility", "pages everyone can use"),
    "containers": ("Containers", "images and the way they run"),
    "operations": ("Operations", "deployments, backups and restarts"),
    "observability": ("Observability", "how you learn that production is unwell"),
    "ci-cd": ("CI and CD", "what runs on each change, and with which rights"),
    "git-versions": ("Git and versions", "branches, commits and releases"),
    "docs-tracking": ("Docs and tracking", "what is written for the next person"),
    "ai-assisted": ("AI-assisted work", "coding agents, and features built on a model"),
    "business-domain": ("Business domain", "money, bookings and other rules of a trade"),
}
DETECTED = {
    "script": "by a script",
    "approximate": "by a script that flags places, each one confirmed by a reader",
    "judgment": "by a reader",
}
LEVEL_TITLES = {
    "adopt": "Scored",
    "trial": "On trial, shown but not scored",
    "assess": "Drafts, not scored",
    "hold": "Dropped, kept for the record",
}


def one_line(text: str) -> str:
    return " ".join(text.split())


def cell(text: str) -> str:
    return one_line(text).replace("|", "\\|")


def several(count: int, word: str) -> str:
    return f"{count} {word}{'s' * (count != 1)}"


def scope(rule: Rule) -> str:
    return f"{rule.scope_name} ({rule.scope})" if rule.scope_name else "every repo"


def closed(rule: Rule) -> str:
    if rule.fixer:
        return f"`ion repo fix --rule {rule.id}`"
    return "by judgment: a person, or Claude Code with `/repo:modernize`"


def in_full(rule: Rule) -> list[str]:
    lines = [f"### {rule.id}", "", f"{one_line(rule.title)}.", "", one_line(rule.why), ""]
    lines += [
        f"- Applies to: {scope(rule)}",
        f"- Found: {DETECTED[rule.detectable]}",
        f"- Closed: {closed(rule)}",
    ]
    if rule.switch_when:
        lines.append(f"- Would change: {one_line(rule.switch_when)}")
    lines += [
        f"- Source: <{source.url}> ({source.kind}, checked {source.checked})"
        for source in rule.sources
    ]
    return [*lines, ""]


def theme_page(theme: str, rules: Iterable[Rule]) -> str:
    title, subject = ABOUT[theme]
    rules = list(rules)
    levels = {level: [rule for rule in rules if rule.level == level] for level in LEVEL_TITLES}
    lines = [MARK, f"# {title}", "", "[The Ion standard](README.md) · [Docs](../README.md)", ""]
    lines += [f"{subject[0].upper()}{subject[1:]}.", ""]
    if not levels["adopt"]:
        lines += ["No rule of this theme counts in the score yet.", ""]
    lines += [f"In a terminal: `ion repo standard --theme {theme}`.", ""]
    for level, heading in LEVEL_TITLES.items():
        if not levels[level]:
            continue
        lines += [f"## {heading}", ""]
        if level in ("adopt", "trial"):
            for rule in levels[level]:
                lines += in_full(rule)
        else:
            lines += ["| Rule | What it asks | Applies to |", "|---|---|---|"]
            lines += [
                f"| `{rule.id}` | {cell(rule.title)} | {scope(rule)} |" for rule in levels[level]
            ]
            lines.append("")
    return "\n".join(lines)


def index(rules: list[Rule]) -> str:
    count = {level: sum(rule.level == level for rule in rules) for level in LEVEL_TITLES}
    scripted = sum(rule.is_scored and bool(rule.fixer) for rule in rules)
    lines = [
        MARK,
        "# The Ion standard",
        "",
        "[Docs](../README.md) · [Score](../score.md) · [Fix](../fix.md) · "
        "[Modernize](../modernize.md)",
        "",
        "The practices ion-repo stands behind, one small file per rule, each with its reason, its",
        "sources and the date they were last checked. `ion repo score` measures a repo against",
        f"them: {count['adopt']} rules are scored, and a script closes {scripted} of those.",
        "",
        "Levels are those of the [Thoughtworks Technology Radar]"
        "(https://www.thoughtworks.com/radar/faq):",
        "",
        f"- `adopt` ({count['adopt']}): scored, with a source checked in the last six months",
        f"- `trial` ({count['trial']}): shown, not scored",
        f"- `assess` ({count['assess']}): drafts, shown on request",
        f"- `hold` ({count['hold']}): practices dropped",
        "",
        "Sources are weighed in this order: official docs, security advisories, measured studies,",
        "adoption data, blogs.",
        "",
        "```sh",
        "ion repo standard                    # scored and on trial, by theme",
        "ion repo standard PINNED-ACTIONS     # one rule in full",
        "ion repo standard --scope django     # what applies to Django",
        "ion repo standard --level assess     # the drafts",
        "```",
        "",
        "Up to v0.4.17 the command is `ion repo grid`, still accepted since.",
        "",
        "A repo that differs on purpose says so with a reason and an end date:",
        '`ion repo waive REPO-MAP --reason "the README covers this small app"`. The rule then',
        "leaves the count until that date ([charter](../charter.md#waivers)).",
        "",
        "| Theme | What it speaks of | Scored | Trial | Drafts |",
        "|---|---|---:|---:|---:|",
    ]
    for theme in THEMES:
        title, subject = ABOUT[theme]
        counts = [
            sum(rule.theme == theme and rule.level == level for rule in rules)
            for level in ("adopt", "trial", "assess")
        ]
        lines.append(f"| [{title}]({theme}.md) | {subject} | {' | '.join(map(str, counts))} |")
    lines += [
        "",
        "The rules live in [ion-score](https://github.com/antoine-tena/ion-score), the engine",
        "behind `ion repo score`. A rule you find wrong or missing: "
        "[open an issue](https://github.com/antoine-tena/ion-repo/issues).",
        "",
    ]
    return "\n".join(lines)


def pages() -> dict[Path, str]:
    """Every page of the standard, by path."""
    rules = load_rules()
    drawn = {PAGES / "README.md": index(rules)}
    for theme in THEMES:
        drawn[PAGES / f"{theme}.md"] = (
            theme_page(theme, [rule for rule in rules if rule.theme == theme]).rstrip() + "\n"
        )
    return drawn


def main() -> None:
    drawn = pages()
    PAGES.mkdir(parents=True, exist_ok=True)
    for path in set(PAGES.glob("*.md")) - set(drawn):
        path.unlink()
        print(f"{path.name}: removed")
    for path, text in drawn.items():
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
            print(f"{path.name}: drawn")


if __name__ == "__main__":
    main()
