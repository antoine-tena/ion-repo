"""Ban on `id`, class, and anchor names hidden by ad-blocker filter lists."""

from __future__ import annotations

import re
from pathlib import Path

from ion_repo.charter.repo import Params, Repo, failure, justified

# Generic cosmetic selector names from EasyList that hide sections when used as id/class/anchor.
ADBLOCK_NAMES: frozenset[str] = frozenset(
    {
        "adhesion",
        "ad-banner",
        "ad-container",
        "ad-wrapper",
        "ad-slot",
        "ad-box",
        "ad-unit",
        "ad-sidebar",
        "ad-footer",
        "ad-header",
        "ad-block",
        "ad-space",
        "ad-panel",
        "ad-overlay",
        "ad-popup",
        "ad-modal",
        "ad-placeholder",
        "ad-frame",
        "ad-label",
        "ad-link",
        "ad-text",
        "ad-content",
        "ad-notice",
        "ad-bar",
        "ad-strip",
        "ad-sticky",
        "ad-top",
        "ad-bottom",
        "ad-left",
        "ad-right",
        "ad-leaderboard",
        "ad-skyscraper",
        "banner-ad",
        "banner_ad",
        "sponsor-banner",
        "sponsored-content",
        "promo-banner",
        "pub-banner",
        "publicite",
    }
)

TEMPLATE_SUFFIXES = {".vue", ".astro", ".tsx", ".jsx", ".html"}
ADBLOCK_MARKERS = ("Adblock", "Bloqueur")

_ID_ATTR = re.compile(r"""\bid\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_CLASS_ATTR = re.compile(r"""\bclass(?:Name)?\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_ANCHOR_ATTR = re.compile(r"""\b(?:href|to)\s*=\s*(?:"[^"]*#([^"#\s]+)"|'[^']*#([^'#\s]+)')""")


def _line_matches(line: str, forbidden: frozenset[str]) -> list[str]:
    hits: list[str] = []
    for match in _ID_ATTR.finditer(line):
        value = (match.group(1) or match.group(2) or "").strip()
        if value.lower() in forbidden:
            hits.append(f'id="{value}"')
    for match in _CLASS_ATTR.finditer(line):
        raw = match.group(1) or match.group(2) or ""
        for token in raw.split():
            if token.lower() in forbidden:
                hits.append(f'class="{token}"')
    for match in _ANCHOR_ATTR.finditer(line):
        anchor = (match.group(1) or match.group(2) or "").strip()
        if anchor.lower() in forbidden:
            hits.append(f"#{anchor}")
    return hits


def _justified_adblock(lines: list[str], number: int, above: int = 8) -> bool:
    if justified(lines, number, *ADBLOCK_MARKERS, above=above):
        return True
    block = "\n".join(lines[max(0, number - above - 1) : number])
    return any(
        re.search(rf"(?:<!--|//)\s*{marker}\s*:", block, re.IGNORECASE)
        for marker in ADBLOCK_MARKERS
    )


def adblock_names(repo: Repo, params: Params) -> list[str]:
    """No `id`, class, or anchor name hidden by ad-blocker filter lists.
    Exception justified by `<!-- Adblock: <reason> -->` or `// Adblock: <reason>`."""
    suffixes = set(params.get("suffixes", TEMPLATE_SUFFIXES))
    extra = {str(name).lower() for name in params.get("names", [])}
    forbidden = ADBLOCK_NAMES | extra
    culprits: list[str] = []

    for path in repo.tracked(params.get("files", ["frontend/**"])):
        if not isinstance(path, Path) or path.suffix not in suffixes or repo.is_generated(path):
            continue
        try:
            lines = path.read_text("utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(lines, start=1):
            hits = _line_matches(line, forbidden)
            if hits and not _justified_adblock(lines, number):
                culprits.append(f"{repo.rel(path)}:{number}  {', '.join(hits)}")

    if not culprits:
        return []
    message = params.get(
        "message",
        "id, class, or anchor hidden by ad-blocker filter lists (e.g. #adhesion, .ad-banner)",
    )
    return [failure(params.get("id", "ADBLOCK-NAMES"), message, culprits)]
