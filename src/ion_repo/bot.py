"""`ion repo bot`: ion-repo-bot's weekly run (ion-repo#T-59), "Dependabot for your methods".

On the branch `ion-repo/bot`, started again from the last commit at each run: in an ion-repo repo
`ion repo update` first (the template, then the converters after it), then `ion repo fix`, each
commit proven. What it brings becomes the body of one pull request kept up to date by the reusable
workflow `bot.yml`: the score before and after, and the why of each commit. Nothing when nothing
changed. The user's tree is never touched: everything happens in throwaway worktrees.
"""

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from ion_score import fix, score, ui

from ion_repo.shell import KilnError
from ion_repo.stack import ANSWERS_FILE

BRANCH = "ion-repo/bot"
# What ion-repo-bot commits: a branch holding anything else is a person's work, never reset.
BOT_SUBJECT = re.compile(r"^(fix\([A-Z0-9-]+\)|chore\(ion-repo\)): ")
GRID_URL = "https://github.com/antoine-tena/ion-repo/blob/develop/docs/reference.md"
UPDATE_SUBJECT = "chore(ion-repo): ion-repo update to {version}"
WORKFLOWS = ".github/workflows/"


@dataclass
class Proposal:
    before: int | None
    after: int | None
    commits: list[tuple[str, str]] = field(default_factory=list)  # subject, body
    notes: list[str] = field(default_factory=list)
    rebuilt: bool = False  # commits left out: each one's points no longer add up

    @property
    def changed(self) -> bool:
        return bool(self.commits)


def run(root: Path, *, update: bool = True, workflows: bool = True) -> Proposal:
    """`workflows`: commits may write `.github/workflows/`; without it (`GITHUB_TOKEN` may not
    push them) they are left out and named."""
    root = Path(fix.git(root, "rev-parse", "--show-toplevel").strip())
    _start_branch(root)
    before = _score_of(root, "HEAD")
    notes = _update(root) if update and (root / ANSWERS_FILE).exists() else []
    fix.fix(root, on=BRANCH)
    left_out = [] if workflows else _without_workflows(root)
    notes += left_out
    log = fix.git(root, "log", "--reverse", "--format=%s%x1f%b%x1e", f"HEAD..{BRANCH}")
    commits = [
        (subject.strip(), body.strip())
        for entry in log.split("\x1e")
        if entry.strip()
        for subject, _, body in [entry.partition("\x1f")]
    ]
    if not commits:
        fix.git(root, "branch", "-D", BRANCH)
        ui.note("ion-repo-bot: nothing to propose, the repo is as ion-repo would make it.")
        return Proposal(before, before, [], notes)
    return Proposal(before, _score_of(root, BRANCH), commits, notes, rebuilt=bool(left_out))


def _start_branch(root: Path) -> None:
    """`ion-repo/bot` from the last commit; refused when a person committed on it."""
    if fix.git(root, "branch", "--list", BRANCH).strip():
        subjects = fix.git(root, "log", "--format=%s", f"HEAD..{BRANCH}").splitlines()
        foreign = [subject for subject in subjects if not BOT_SUBJECT.match(subject)]
        if foreign:
            raise KilnError(
                f"{BRANCH} holds commits ion-repo-bot did not write ({foreign[0]}): "
                "merge or delete the branch, ion-repo-bot then starts it again"
            )
    fix.git(root, "branch", "-f", BRANCH, "HEAD")


def _without_workflows(root: Path) -> list[str]:
    """The branch rebuilt without the commits that write GitHub workflows (or depend on one)."""
    commits = fix.git(root, "rev-list", "--reverse", f"HEAD..{BRANCH}").split()
    touching = {
        commit
        for commit in commits
        if any(
            name.startswith(WORKFLOWS)
            for name in fix.git(
                root, "diff-tree", "--no-commit-id", "--name-only", "-r", commit
            ).splitlines()
        )
    }
    if not touching:
        return []
    left_out = []
    with fix.scratch_worktree(root, "--detach") as copy:
        for commit in commits:
            subject = fix.git(root, "log", "-1", "--format=%s", commit).strip()
            if commit in touching:
                left_out.append(subject)
                continue
            if subprocess.run(
                ["git", "cherry-pick", "--allow-empty", commit], cwd=copy, capture_output=True
            ).returncode:
                fix.git(copy, "cherry-pick", "--abort", check=False)
                left_out.append(f"{subject} (it builds on one left out)")
        fix.git(root, "branch", "-f", BRANCH, fix.git(copy, "rev-parse", "HEAD").strip())
    return [
        "Left out, they write GitHub workflows, which `GITHUB_TOKEN` may not push (a token with"
        " the *Workflows* permission in `ION_REPO_BOT_TOKEN` brings them): "
        + "; ".join(f"`{subject}`" for subject in left_out)
    ]


def _score_of(root: Path, ref: str) -> int | None:
    with fix.scratch_worktree(root, "--detach", ref=ref) as copy:
        return score.score_repo(copy).score


def _update(root: Path) -> list[str]:
    """`ion repo update` on the branch, committed as one commit; what stops it is said in the pull
    request, never half applied."""
    from ion_repo.update import conflicted_files, template_commit, update_project

    with fix.scratch_worktree(root, ref=BRANCH) as copy:
        try:
            update_project(
                copy,
                should_update_template=True,
                should_update_deps=False,
                allow_major=False,
                should_check=False,
            )
        except (KilnError, OSError, subprocess.CalledProcessError) as error:
            fix._reset(copy)
            return [f"`ion repo update` did not run: {error}"]
        if conflicted_files(copy):
            fix._reset(copy)
            return ["`ion repo update` leaves conflicts to resolve by hand: run it in a session"]
        if not fix.git(copy, "status", "--porcelain"):
            return []
        fix.git(copy, "add", "--all")
        subject = UPDATE_SUBJECT.format(version=template_commit(copy) or "the latest release")
        body = "The template's changes, then the converters of `ion repo fix` after it."
        fix.git(copy, "commit", "-q", "-m", subject, "-m", body)
    return []


def body(proposal: Proposal) -> str:
    """The pull request's description, in Markdown."""
    before, after = proposal.before, proposal.after
    delta = f" ({after - before:+d})" if before is not None and after is not None else ""
    lines = [
        f"## ion repo score: {before} → {after}{delta}",
        "",
        f"Each commit closes a rule of [the Ion standard]({GRID_URL}), proven: its rule passes"
        " again and no other rule turned red; the repo's own checks judged it where the commit says"
        " `Checked:`, none could where it says `unverified`.",
        "",
        "### Commits",
    ]
    for subject, text in proposal.commits:
        why = text.split("\n\n", 1)[0].replace("\n", " ")
        points = re.search(r"^Score: .*$", text, re.MULTILINE)
        shown = f" · {points.group(0)}" if points and not proposal.rebuilt else ""
        lines.append(f"- **{subject}**{shown}")
        if why and not why.startswith(("Score:", "Checked:", "unverified")):
            lines.append(f"  {why}")
    if proposal.notes:
        lines += ["", "### Left for a person", *(f"- {note}" for note in proposal.notes)]
    lines += [
        "",
        "Opened by ion-repo-bot (`ion repo bot`), started again from the default branch every run:"
        " merge it as a whole, or close it to skip this week.",
    ]
    return "\n".join(lines) + "\n"


def run_bot(
    root: Path, *, update: bool, body_path: Path | None, workflows: bool = True
) -> Proposal:
    proposal = run(root, update=update, workflows=workflows)
    if proposal.changed:
        text = body(proposal)
        if body_path is not None:
            body_path.write_text(text, encoding="utf-8")
        else:
            print(text)
    return proposal
