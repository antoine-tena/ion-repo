"""Verdict of `ion repo ci`, kept as a git note on the commit (`refs/notes/ci`) and pushed to
origin.

The first line is authoritative: `ion-repo ci: success` or `ion-repo ci: failure`. It is the one
`scripts/ops/lib/green-ci.sh` reads before allowing a deployment (the earlier `kiln ci: success`
and the French wording of kiln 0.3, `kiln ci : succès`, are still read). The next lines say when,
where, how long, and above all which jobs of `ci.yml` were not replayed.
"""

import socket
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from ion_repo.shell import KilnError

NOTES_REF = "refs/notes/ci"
REMOTE_COPY_REF = "refs/notes/ci-origin"
SUCCESS_LINE = "ion-repo ci: success"
FAILURE_LINE = "ion-repo ci: failure"
# Written before ion-repo 0.4.18 (and by kiln 0.3), still found on older commits.
LEGACY_SUCCESS_LINES = ("kiln ci: success", "kiln ci : succès")
SECONDS_PER_MINUTE = 60
# The repo's deployment gate (its name before kiln 0.4.0 second).
DEPLOY_GATES = ("scripts/ops/lib/green-ci.sh", "scripts/ops/lib/ci-verte.sh")


@dataclass(frozen=True)
class JobOutcome:
    name: str
    is_success: bool
    failed_step: str = ""
    duration_seconds: float | None = field(default=None, compare=False)
    kept_from: str = ""  # the commit whose green verdict stands, the job's files being the same
    is_informative: bool = False  # red or green, the verdict does not depend on it

    @property
    def is_blocking(self) -> bool:
        return not self.is_success and not self.is_informative


@dataclass(frozen=True)
class Verdict:
    sha: str
    outcomes: tuple[JobOutcome, ...]
    skipped: tuple[tuple[str, str], ...]
    started_at: datetime
    duration_seconds: float
    own_gaps: tuple[str, ...] = ()  # jobs of ion-repo's own workflows that could not be replayed

    @property
    def is_success(self) -> bool:
        is_replayed = bool(self.outcomes) and not self.own_gaps
        return is_replayed and not any(outcome.is_blocking for outcome in self.outcomes)

    def render(self) -> str:
        minutes, seconds = divmod(round(self.duration_seconds), SECONDS_PER_MINUTE)
        lines = [
            SUCCESS_LINE if self.is_success else FAILURE_LINE,
            f"commit: {self.sha}",
            f"date: {self.started_at.isoformat(timespec='seconds')}",
            f"machine: {socket.gethostname()}",
            f"duration: {minutes} min {seconds:02d} s",
            "jobs replayed: " + ", ".join(_outcome_text(outcome) for outcome in self.outcomes),
        ]
        if self.skipped:
            skipped_text = ", ".join(f"{name} ({reason})" for name, reason in self.skipped)
            lines.append(f"not replayed: {skipped_text}")
        return "\n".join(lines) + "\n"


def _format_duration(duration_seconds: float) -> str:
    minutes, seconds = divmod(round(duration_seconds), SECONDS_PER_MINUTE)
    if minutes:
        return f"{minutes} min {seconds:02d} s"
    return f"{seconds} s"


def _outcome_text(outcome: JobOutcome) -> str:
    if outcome.kept_from:
        return f"{outcome.name} ok (unchanged since {outcome.kept_from})"
    if outcome.is_success:
        base = f"{outcome.name} ok"
    else:
        base = f"{outcome.name} FAILED ({outcome.failed_step})"
        if outcome.is_informative:
            base = f"{base}, informative"
    if outcome.duration_seconds is None:
        return base
    return f"{base} ({_format_duration(outcome.duration_seconds)})"


def record_verdict(root: Path, verdict: Verdict, should_push: bool) -> None:
    """Puts the note on the commit, after taking in origin's notes, then pushes it."""
    _merge_remote_notes(root)
    note = _in_the_gate_s_words(root, verdict.render())
    _git(root, "notes", f"--ref={NOTES_REF}", "add", "-f", "-m", note, verdict.sha)
    if should_push:
        _git(root, "push", "-q", "origin", NOTES_REF)


def _in_the_gate_s_words(root: Path, note: str) -> str:
    """The note's first line under the name the repo's own deployment gate reads: one that
    `ion repo update` has not brought up yet accepts `kiln ci` only, and would refuse to deploy."""
    for gate in DEPLOY_GATES:
        script = root / gate
        if script.is_file() and "ion-repo ci: success" not in script.read_text(errors="replace"):
            return note.replace("ion-repo ci:", "kiln ci:", 1)
    return note


def read_verdict(root: Path, sha: str) -> str | None:
    """The `ion repo ci` note on this commit, origin included; None if it was never replayed."""
    _merge_remote_notes(root)
    completed = subprocess.run(
        ["git", "notes", f"--ref={NOTES_REF}", "show", sha],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.stdout if completed.returncode == 0 else None


def _merge_remote_notes(root: Path) -> None:
    """Takes in origin's notes; when a commit has one on both sides, the local one wins."""
    fetched = subprocess.run(
        ["git", "fetch", "-q", "origin", f"+{NOTES_REF}:{REMOTE_COPY_REF}"],
        cwd=root,
        capture_output=True,
        check=False,
    )
    if fetched.returncode == 0:
        _git(root, "notes", f"--ref={NOTES_REF}", "merge", "-q", "-s", "ours", REMOTE_COPY_REF)


def _git(root: Path, *arguments: str) -> None:
    completed = subprocess.run(
        ["git", *arguments], cwd=root, capture_output=True, text=True, check=False
    )
    if completed.returncode != 0:
        raise KilnError(f"`git {' '.join(arguments[:2])}` failed: {completed.stderr.strip()}")
