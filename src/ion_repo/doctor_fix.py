"""`ion repo doctor --fix`: the problems doctor can repair safely, applied after one confirmation.

Three of them: the git hooks or their runner missing, the Claude plugin not enabled, ion-repo
behind its latest release. Every other finding keeps its command. A finding is repairable when it
carries a `remedy`; nothing is applied outside a terminal, where nobody can confirm.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from typing import TYPE_CHECKING

from ion_score import ui

from ion_repo.install import ensure_hook_runner, install_git_hooks, install_machine
from ion_repo.shell import KilnError
from ion_repo.versions import install_source, upgrade_command

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from ion_repo.doctor import Finding


def hooks_remedy(root: Path) -> Callable[[], None] | None:
    """The runner when it is missing, then the hook of this repo."""
    if shutil.which("uv") is None:
        return None

    def install() -> None:
        ensure_hook_runner()
        install_git_hooks(root)

    return install


def runner_remedy() -> Callable[[], None] | None:
    return ensure_hook_runner if shutil.which("uv") else None


def plugin_remedy() -> Callable[[], None] | None:
    """`ion repo install --machine`, which needs Claude Code to install a plugin."""
    if shutil.which("uv") is None or shutil.which("claude") is None:
        return None
    return install_machine


def upgrade_remedy(latest: str) -> Callable[[], None] | None:
    """Not for a tool installed from a checkout: the upgrade would replace it."""
    if shutil.which("uv") is None or install_source() == "folder":
        return None
    command = upgrade_command(latest)

    def upgrade() -> None:
        if subprocess.run(command, shell=True, check=False).returncode != 0:
            raise KilnError(f"failed: {command}")

    return upgrade


def apply_fixes(findings: list[Finding]) -> None:
    """Lists what can be repaired, asks once, repairs; a failure does not stop the others."""
    # The update of ion-repo replaces the running tool: it comes last.
    repairable = sorted(
        (finding for finding in findings if finding.remedy),
        key=lambda finding: finding.label == "ion-repo",
    )
    print()
    if not repairable:
        ui.note("  Nothing doctor can fix itself: run the commands above.")
        return
    ui.note(f"  doctor can fix {len(repairable)} point(s):")
    for finding in repairable:
        print(f"    - {finding.label}: {finding.detail}")
    if not _confirmed():
        return
    failed = [finding.label for finding in repairable if not _applied(finding)]
    if failed:
        raise KilnError(f"not fixed: {', '.join(failed)}")
    ui.success("Fixed. Check it: ion repo doctor")


def _confirmed() -> bool:
    if not sys.stdin.isatty():
        ui.note("  Nothing changed: run it in a terminal to confirm.")
        return False
    try:
        answer = input("Apply them now? [y/N] ").strip().lower()
    except EOFError, KeyboardInterrupt:
        answer = ""
        print()
    if answer in ("y", "yes", "o", "oui"):
        return True
    ui.note("  Nothing changed.")
    return False


def _applied(finding: Finding) -> bool:
    try:
        if finding.remedy:
            finding.remedy()
    except (KilnError, OSError) as error:
        print(f"    {finding.label}: {error}")
        return False
    return True
