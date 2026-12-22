"""What `ion repo new` writes from the answers no template file holds: the "Project context"
section of `CLAUDE.md`, and the `CONTRIBUTING.md` of an open-source repo. The project owns both
from then on: `ion repo update` never touches them."""

from collections.abc import Sequence
from pathlib import Path

from ion_repo.stack import read_answers

HEADING = "## Project context"
NOTES_HEADING = "\n## Notes\n"  # the last section of the template's CLAUDE.md
INTRODUCTION = "Answered when the repo was created; correct it as the project changes."
CONTRIBUTING = {
    "en": """# Contributing

1. Open an issue first for anything bigger than a small fix.
2. Fork, then a branch off `develop`: `feat/…`, `fix/…`.
3. Follow the rules of [`.claude/rules/ion-repo/`](.claude/rules/ion-repo/); the setup and the
   checks are in the [README](README.md).
4. Open a pull request into `develop`: what changes, why, how you tested it.
""",
    "fr": """# Contribuer

1. Ouvrir d'abord une issue pour tout ce qui dépasse une petite correction.
2. Forker, puis une branche depuis `develop` : `feat/…`, `fix/…`.
3. Suivre les règles de [`.claude/rules/ion-repo/`](.claude/rules/ion-repo/) ; l'installation et
   les contrôles sont dans le [README](README.md).
4. Ouvrir une pull request vers `develop` : ce qui change, pourquoi, comment c'est testé.
""",
}


def write_context(root: Path, lines: Sequence[str]) -> None:
    path = root / "CLAUDE.md"
    if not lines or not path.is_file():
        return
    section = "\n".join([HEADING, "", INTRODUCTION, "", *(f"- {line}" for line in lines), ""])
    text = path.read_text(encoding="utf-8")
    before, notes, after = text.rpartition(NOTES_HEADING)
    text = f"{before}\n{section}{notes}{after}" if notes else f"{text.rstrip()}\n\n{section}"
    path.write_text(text, encoding="utf-8")


def write_contributing(root: Path) -> None:
    path = root / "CONTRIBUTING.md"
    if not path.exists():
        answers = read_answers(root)
        language = str(answers.get("language_docs") or answers.get("language"))
        path.write_text(CONTRIBUTING.get(language, CONTRIBUTING["en"]), encoding="utf-8")
