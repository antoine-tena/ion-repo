"""A ticket's Session line names both runners, migrated by `ion repo update`.

Before: `- **Session**: sonnet high[, <branch>]` (Claude Code only, the model optional).
After: `- **Session**: claude sonnet high · agy gemini-4-hydrogen high[, <branch>]`, the agy part
derived as `ion repo session --agy` derives it (`AGY_MODEL_BY_CLAUDE`, same effort). Whatever
follows the effort (the branch, free text) stays as written. Run twice, the second changes
nothing.
"""

import re
from pathlib import Path

from ion_repo import tracker
from ion_repo.session_models import AGY_MODEL_BY_CLAUDE, DEFAULT_MODEL, EFFORTS, MODELS

CLAUDE_ONLY_SESSION = re.compile(
    rf"^(- \*\*Session\*\*: *)(?:({'|'.join(MODELS)}) +)?({'|'.join(EFFORTS)})(?=,|[ \t]*(?:\(|$))",
    re.M,
)


def migrate(root: Path) -> list[str]:
    """The tickets whose Session line names Claude Code alone, given their agy part; what was
    done, one line (empty when nothing was left to do)."""
    if not tracker.is_folder(root):
        return []
    changed = 0
    for path in sorted((root / tracker.TICKETS_DIR).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        migrated = CLAUDE_ONLY_SESSION.sub(_both_runners, text, count=1)
        if migrated != text:
            path.write_text(migrated, encoding="utf-8")
            changed += 1
    return [f"{changed} ticket Session lines name both runners (claude, agy)"] if changed else []


def _both_runners(found: re.Match[str]) -> str:
    model = found[2] or DEFAULT_MODEL
    effort = found[3]
    return f"{found[1]}claude {model} {effort} · agy {AGY_MODEL_BY_CLAUDE[model]} {effort}"
