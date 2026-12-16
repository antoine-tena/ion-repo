"""Frozen files: the `file = "…"` waivers of `waivers.toml`. `ion repo update` and `ion repo
set` no longer touch them; but a frozen file must not drift silently, hence the report of what
ion-repo changed in them between two versions."""

import difflib
import subprocess
import tempfile
from pathlib import Path

from ion_score import ui
from ion_score.waivers import load, waivers_path
from packaging.version import Version

from ion_repo import renames
from ion_repo.stack import read_answers
from ion_repo.versions import release_version

DIFF_LINES = 40
# First release whose template speaks English (answer keys included).
ENGLISH_TEMPLATE = Version("0.4.0")
# First release whose sizes are plain words (`small`, not `ember`), its candidates included.
PLAIN_SIZES = Version("0.4.10rc1")
SAMPLE_SPEC_BY_FOLDER = {
    "test/unit": "frontend/test/unit/constants.spec.ts",
    "test/nuxt": "frontend/test/nuxt/app.nuxt.spec.ts",
}


def frozen_files(root: Path) -> list[str]:
    """Files frozen by an active waiver (an expired waiver freezes nothing)."""
    return [waiver.file for waiver in load(root).actives if waiver.file]


def deleted_skips(root: Path, source: str) -> list[str]:
    """Files the project owns (`_skip_if_exists`) and has deleted: Copier takes them for never
    written and would bring them back."""
    from ion_repo.pieces import template_config

    owned = template_config(source).get("_skip_if_exists", [])
    missing = [name for name in owned if not (root / name).exists()]
    if not missing:
        return []
    command = ["git", "log", "--no-renames", "--diff-filter=D", "--format=", "--name-only", "--"]
    history = subprocess.run(
        [*command, *missing], cwd=root, check=True, capture_output=True, text=True
    )
    return sorted(set(history.stdout.split()))


def unread_samples(root: Path) -> list[str]:
    """The template's sample specs that the project's own Vitest config does not read: laid beside
    it, they run nowhere and break the type check, their libraries not being installed."""
    config = root / "frontend" / "vitest.config.ts"
    if not config.is_file():
        return []
    read = config.read_text()
    return [
        sample
        for folder, sample in SAMPLE_SPEC_BY_FOLDER.items()
        if folder not in read and not (root / sample).exists()
    ]


def report_frozen_drift(root: Path, source: str, previous: str, current: str) -> None:
    """What ion-repo changed, from `previous` to `current`, in the files the repo froze."""
    frozen = frozen_files(root)
    if not frozen or not previous or previous == current:
        return
    from copier.errors import CopierError

    answers = {k: v for k, v in read_answers(root).items() if not k.startswith("_")}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            before = _render(source, previous, answers_for(previous, answers), Path(tmp) / "before")
            after = _render(source, current, answers_for(current, answers), Path(tmp) / "after")
            diffs = {f: _diff(before / f, after / f, f) for f in frozen}
    except (CopierError, OSError) as error:  # OSError: revision not found (git)
        ui.note(f"Frozen files: cannot compare the versions of ion-repo ({error}).")
        return
    changed = {f: d for f, d in diffs.items() if d}
    if not changed:
        return
    ui.panel(
        f"ion-repo changed frozen files ({waivers_path(root).name}): {previous} → {current}",
        [f"- {f}" for f in changed]
        + ["Carry over what fits, or lift the waiver to take the template again."],
    )
    for diff in changed.values():
        print("\n".join(diff[:DIFF_LINES]))
        if len(diff) > DIFF_LINES:
            print(f"… and {len(diff) - DIFF_LINES} more line(s)")


def answers_for(ref: str, answers: dict[str, object]) -> dict[str, object]:
    """The answers as the template at `ref` names them: French before kiln 0.4.0, the sizes
    after the fire before 0.4.10."""
    version = release_version(ref)
    if version is not None and version < ENGLISH_TEMPLATE:
        return renames.legacy_answers(answers)
    if version is not None and version < PLAIN_SIZES:
        return renames.fire_size(answers)
    return answers


def _render(source: str, ref: str, answers: dict[str, object], destination: Path) -> Path:
    from ion_repo import engine

    engine.copy(
        source,
        destination,
        data=answers,
        vcs_ref=ref,
        defaults=True,
        quiet=True,
        unsafe=False,
    )
    return destination


def _diff(before: Path, after: Path, name: str) -> list[str]:
    old, new = (p.read_text().splitlines() if p.exists() else [] for p in (before, after))
    return list(
        difflib.unified_diff(
            old, new, f"ion-repo {name} (before)", f"ion-repo {name} (after)", lineterm=""
        )
    )
