"""The pieces other Ion tools bring to a project (ion-repo#T-394, docs/reference.md, "Pieces of
other Ion tools"). A tool ships its piece as a Copier template in its own repo (`copier.yml`,
`piece/`, answers in `.copier-answers.<tool>.yml`); `ion repo new` lays each piece after the
template, `ion repo update` updates each one after it. The table is `pieces` in `copier.yml`,
which the generated `.claude/settings.json` reads too."""

import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from subprocess import CalledProcessError
from typing import Any

import yaml
from ion_score import ui
from plumbum import ProcessExecutionError

from ion_repo import migrations
from ion_repo.shell import KilnError, quiet_git
from ion_repo.versions import follows_candidates

TEMPLATE_CONFIG = "copier.yml"
VALIDATION_ERROR_PREFIX = "Validation error"
# A piece's repo that asks for a password (private, no access) fails at once instead of waiting
# for a terminal nobody watches.
NO_PROMPT = {"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "", "SSH_ASKPASS": ""}
REACH_TIMEOUT = 30


@dataclass(frozen=True)
class Piece:
    tool: str  # `ion-host`: its catalogue's name too
    repo: str  # `antoine-tena/ion-host`: the catalogue on GitHub
    plugin: str  # `host`: enabled as `host@ion-host`
    when: Mapping[str, object]  # the answers that bring it; a list is any of its values
    template: str  # the tool's repo holding `copier.yml` and `piece/`; empty: skills only

    @property
    def answers_file(self) -> str:
        return f".copier-answers.{self.tool}.yml"


def template_config(source: str) -> dict[str, Any]:
    """`copier.yml` of the template at `source`: a local template (ion-repo development, a copy)
    is read as it is; the published one is the tool's own release, whose `copier.yml` ships with
    it."""
    local = Path(source) / TEMPLATE_CONFIG
    if local.is_file():
        text = local.read_text(encoding="utf-8")
    else:
        packaged = resources.files("ion_repo") / TEMPLATE_CONFIG
        in_repo = Path(__file__).resolve().parents[2] / TEMPLATE_CONFIG
        text = (packaged if packaged.is_file() else in_repo).read_text(encoding="utf-8")
    return yaml.safe_load(text) or {}


def table(source: str) -> list[Piece]:
    """The pieces of the template at `source`."""
    rows = template_config(source).get("pieces", {}).get("default", [])
    return [
        Piece(
            tool=row["tool"],
            repo=row["repo"],
            plugin=row["plugin"],
            when=row.get("when") or {},
            template=row.get("template") or "",
        )
        for row in rows
    ]


def brought(piece: Piece, answers: Mapping[str, object]) -> bool:
    """The answers bring the piece; a tool's own repo never takes its piece."""
    return answers.get("name") != piece.tool and all(
        answers.get(key) in value if isinstance(value, list) else answers.get(key) == value
        for key, value in piece.when.items()
    )


def apply_pieces(
    root: Path,
    source: str,
    spared: list[str],
    *,
    piece_answers: Mapping[str, Mapping[str, object]] | None = None,
    defaults: bool = True,
) -> None:
    """Each piece the answers bring, after the template: laid the first time, updated after.
    All of ion-repo's answers are passed to it (a piece reads `title` without asking it), never
    recorded in its answers file. A piece that cannot be fetched gets a note, its files left as
    they are, and the rest goes on."""
    from copier.errors import CopierError

    pieces_table = table(source)
    known_tools = {piece.tool for piece in pieces_table}
    if piece_answers and (unknown := sorted(set(piece_answers) - known_tools)):
        raise KilnError(
            f"unknown tool {', '.join(unknown)}; pieces: {', '.join(sorted(known_tools))}"
        )
    answers = {
        key: value for key, value in migrations.raw_answers(root).items() if not key.startswith("_")
    }
    for piece in pieces_table:
        if not piece.template or not brought(piece, answers):
            continue
        recorded = _recorded_source(root / piece.answers_file)
        src = recorded or piece.template
        if not reachable(src):
            ui.note(
                f"{piece.tool}'s piece left as it is: {src} cannot be reached from this machine "
                "(a private repo this account cannot read, or offline). With an account that "
                "can read it: gh auth login, gh auth setup-git, then ion repo update."
            )
            continue
        given = (piece_answers or {}).get(piece.tool, {})
        try:
            with _no_prompt(), quiet_git():
                if recorded:
                    _update_piece(root, piece, answers, spared, piece_changes=given)
                else:
                    _lay_piece(
                        root,
                        piece,
                        src,
                        answers,
                        spared,
                        piece_answers=given,
                        defaults=defaults,
                    )
        except (CopierError, ProcessExecutionError, CalledProcessError, OSError) as error:
            ui.note(f"{piece.tool}'s piece left as it is: {error}")


def set_piece_answers(
    root: Path,
    source: str,
    piece_changes: Mapping[str, Mapping[str, object]],
    spared: list[str] | None = None,
) -> None:
    """Write answers into `.copier-answers.<tool>.yml` and rerun each named piece's update."""
    from copier.errors import CopierError

    answers = {
        key: value for key, value in migrations.raw_answers(root).items() if not key.startswith("_")
    }
    pieces_table = table(source)
    by_tool = {piece.tool: piece for piece in pieces_table}
    for tool, changes in piece_changes.items():
        if tool not in by_tool:
            known = ", ".join(piece.tool for piece in pieces_table if piece.template)
            detail = f"pieces: {known}" if known else "no pieces with templates"
            raise KilnError(f'unknown tool "{tool}"; {detail}')
        piece = by_tool[tool]
        if not piece.template:
            raise KilnError(f"{piece.tool} has no template piece")
        if not brought(piece, answers):
            raise KilnError(f"{piece.tool}'s piece is not used by this project")
        answers_path = root / piece.answers_file
        if not answers_path.is_file():
            raise KilnError(f"{piece.tool}'s piece is not laid yet: run ion repo update first")
        src = _recorded_source(answers_path) or piece.template
        if not reachable(src):
            raise KilnError(f"{piece.tool}'s piece cannot be reached at {src}")
        try:
            with _no_prompt(), quiet_git():
                _update_piece(root, piece, answers, spared or [], piece_changes=changes)
        except (CopierError, ProcessExecutionError, CalledProcessError, OSError) as error:
            raise KilnError(f"{piece.tool}: {error}") from error


def piece_answers(root: Path, source: str) -> list[tuple[str, object]]:
    """Recorded `<tool>.<question>` answers of laid pieces brought by the repo."""
    answers = {
        key: value for key, value in migrations.raw_answers(root).items() if not key.startswith("_")
    }
    items: list[tuple[str, object]] = []
    for piece in table(source):
        if not piece.template or not brought(piece, answers):
            continue
        path = root / piece.answers_file
        if not path.is_file():
            continue
        recorded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if isinstance(recorded, dict):
            for key, value in recorded.items():
                if not str(key).startswith("_"):
                    items.append((f"{piece.tool}.{key}", value))
    return items


def reachable(src: str) -> bool:
    if Path(src).is_dir():
        return True
    try:
        with _no_prompt():
            found = subprocess.run(
                ["git", "ls-remote", "-q", "--exit-code", src, "HEAD"],
                capture_output=True,
                check=False,
                timeout=REACH_TIMEOUT,
            )
    except subprocess.TimeoutExpired:
        return False
    return found.returncode == 0


def _lay_piece(
    root: Path,
    piece: Piece,
    src: str,
    answers: Mapping[str, object],
    spared: list[str],
    *,
    piece_answers: Mapping[str, object] | None = None,
    defaults: bool = True,
) -> None:
    """The first time: rendered aside, then laid without overwriting a file. A file the
    template has just dropped for this piece (the handover) comes back as the project had it, so
    a change made by hand survives the move; the tool's next release then merges in three
    ways."""
    import copier

    given = dict(piece_answers or {})
    with tempfile.TemporaryDirectory() as scratch:
        rendered = Path(scratch) / "piece"
        try:
            worker = copier.run_copy(
                src,
                rendered,
                data={**answers, **given},
                vcs_ref=_revision(src),
                use_prereleases=follows_candidates(),
                defaults=defaults,
                quiet=defaults,
                unsafe=False,
            )
        except ValueError as error:
            if not str(error).startswith(VALIDATION_ERROR_PREFIX):
                raise
            raise KilnError(f"{piece.tool}: {error}") from error
        _check_piece_questions(piece.tool, given, worker.template.questions_data)
        laid, kept = 0, 0
        for path in sorted(rendered.rglob("*")):
            name = path.relative_to(rendered).as_posix()
            target = root / name
            if path.is_dir() or name in spared or name.startswith(".git/"):
                continue
            if name != piece.answers_file and (target.exists() or _restore(root, name)):
                kept += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            laid += 1
    ui.note(f"{piece.tool}'s piece laid: {laid} files written, {kept} kept as the repo had them.")


def _update_piece(
    root: Path,
    piece: Piece,
    answers: Mapping[str, object],
    spared: list[str],
    *,
    piece_changes: Mapping[str, object] | None = None,
) -> None:
    """The next times: Copier's update, three-way, conflicts inline like the template's. Copier
    wants a clean tree and the template has just changed this one: it runs on a clone of the
    last commit, and only what it changed comes back. Copier renders the old revision with the
    piece's recorded answers alone: ion-repo's are added to them in the clone (committed there,
    never in the repo), or a line reading `title` would conflict at each release of the tool."""
    import copier

    changes = dict(piece_changes or {})
    with tempfile.TemporaryDirectory() as scratch:
        # Resolved: macOS's /var is a link to /private/var, and Copier compares the two.
        clone = Path(scratch).resolve() / "repo"
        subprocess.run(
            ["git", "clone", "-q", "--no-hardlinks", str(root), str(clone)],
            check=True,
            capture_output=True,
        )
        answers_path = clone / piece.answers_file
        recorded = yaml.safe_load(answers_path.read_text(encoding="utf-8")) or {}
        previous_keys = {key for key in recorded if not str(key).startswith("_")}
        answers_path.write_text(yaml.safe_dump({**answers, **recorded}), encoding="utf-8")
        _clone_commit(clone)
        src = _recorded_source(answers_path) or piece.template
        try:
            worker = copier.run_update(
                clone,
                answers_file=piece.answers_file,
                data={**answers, **changes},
                vcs_ref=_revision(src),
                use_prereleases=follows_candidates(),
                exclude=spared,
                defaults=True,
                skip_answered=True,
                overwrite=True,
                conflict="inline",
                quiet=True,
                unsafe=False,
            )
        except ValueError as error:
            if not str(error).startswith(VALIDATION_ERROR_PREFIX):
                raise
            raise KilnError(f"{piece.tool}: {error}") from error
        _check_piece_questions(piece.tool, changes, worker.template.questions_data)
        updated = yaml.safe_load(answers_path.read_text(encoding="utf-8")) or {}
        new_questions = [
            str(key)
            for key in updated
            if not str(key).startswith("_") and key not in previous_keys and key not in changes
        ]
        changed = _changed_files(clone)
        for name in changed:
            source, target = clone / name, root / name
            if source.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            elif target.exists():
                target.unlink()
    if changed:
        note = f"{piece.tool}'s piece updated: {', '.join(changed)}"
        if new_questions:
            note += f" (new questions defaulted: {', '.join(new_questions)})"
        ui.note(f"{note}.")


def _piece_questions(questions_data: Mapping[str, object]) -> list[str]:
    return [
        str(name)
        for name, spec in questions_data.items()
        if not str(name).startswith("_")
        and not (isinstance(spec, Mapping) and spec.get("when") is False)
    ]


def _check_piece_questions(
    tool: str, given: Mapping[str, object], questions_data: Mapping[str, object]
) -> None:
    if not given:
        return
    known = _piece_questions(questions_data)
    unknown = [key for key in given if key not in known]
    if not unknown:
        return
    available = f"questions: {', '.join(known)}" if known else "this piece has no questions"
    raise KilnError(f"{tool}: unknown question {', '.join(unknown)}; {available}")


def _clone_commit(clone: Path) -> None:
    """A commit of the throwaway clone, under an identity of its own: Copier wants it clean."""
    for args in (["add", "-A"], ["commit", "-q", "--no-verify", "-m", "ion-repo's answers"]):
        subprocess.run(
            ["git", "-c", "user.name=ion-repo", "-c", "user.email=ion-repo@localhost", *args],
            cwd=clone,
            check=True,
            capture_output=True,
        )


def _changed_files(clone: Path) -> list[str]:
    listed = subprocess.run(
        ["git", "status", "--porcelain", "-z", "--untracked-files=all"],
        cwd=clone,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    # `XY name`, NUL-separated; a rename adds its old name as the next entry.
    names, entries = [], iter(listed.split("\0"))
    for entry in entries:
        if not entry:
            continue
        names.append(entry[3:])
        if entry[0] == "R":
            names.append(next(entries))
    return sorted(names)


def _restore(root: Path, name: str) -> bool:
    """A file of the last commit the working tree no longer has, put back."""
    shown = subprocess.run(
        ["git", "show", f"HEAD:{name}"], cwd=root, capture_output=True, check=False
    )
    if shown.returncode != 0:
        return False
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(shown.stdout)
    mode = subprocess.run(
        ["git", "ls-tree", "--format=%(objectmode)", "HEAD", "--", name],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    if mode == "100755":
        target.chmod(target.stat().st_mode | 0o111)
    return True


def _recorded_source(answers_file: Path) -> str:
    if not answers_file.is_file():
        return ""
    loaded = yaml.safe_load(answers_file.read_text(encoding="utf-8")) or {}
    return str(loaded.get("_src_path") or "") if isinstance(loaded, dict) else ""


def _revision(src: str) -> str | None:
    """A local template at its last commit; a tool's repo at its latest release (candidates on
    the channels that follow them, through `use_prereleases`)."""
    return "HEAD" if Path(src).is_dir() else None


@contextmanager
def _no_prompt() -> Iterator[None]:
    saved = {key: os.environ.get(key) for key in NO_PROMPT}
    os.environ.update(NO_PROMPT)
    try:
        yield
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
