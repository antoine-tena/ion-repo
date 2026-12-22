"""What modernize tells ion-repo, with the user's yes, the circuit of `ion repo score`'s gaps
(ion-repo#T-38): the exact line shown first, nothing else sent, never code, a path or a private
name; a prefilled issue link without `gh`.

Two things leave: a converter proposal for a fix made twice (ion-repo#T-137), and the tally of a
"to confirm" rule's places, confirmed or dismissed (ion-repo#T-204, O12).
"""

import json
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from ion_score import facts, gap_report, ui
from ion_score.versions import installed_version

from ion_repo import palette
from ion_repo.modernize import log, standard
from ion_repo.shell import KilnError

LABEL_CONSENT_KEY = "ion-repo.report-labels"  # in the repo's local git config
NEVER = "never"
# Facts that say how the repo is worked, not what it is made of.
NOT_STACKS = frozenset({"agent", "github"})

Ask = Callable[[str], str]


class State(TypedDict):
    """What `propose` remembers between runs."""

    never: bool
    proposed: list[str]


@dataclass(frozen=True)
class Sent:
    message: str
    reached: bool  # False: only a link to open was given


def propose(ask: Ask | None, *, yes: bool = False) -> list[Sent]:
    """One issue per converter candidate not proposed yet; a 👍 when it is already open."""
    state_file = log.state_dir() / "proposals.json"
    state = _read_state(state_file)
    pending = [c for c in log.candidates(log.load()) if c.key not in state["proposed"]]
    if not pending:
        ui.note("No converter to propose: no new fix has been made the same way twice.")
        return []
    if state["never"]:
        ui.note("Converter proposals are off on this machine (you answered never).")
        return []
    answer = _consent([candidate_line(c) for c in pending], ask, yes, "for good")
    if answer == NEVER:
        _write_state(state_file, {**state, "never": True})
    if answer != "yes":
        return []
    outcomes = []
    for candidate in pending:
        outcome = _send(
            f"Converter proposal: {candidate.rule} ({candidate.pattern})",
            f"{candidate_line(candidate)}\n\nProposed by `ion repo modernize propose` "
            f"(ion-repo {installed_version()}), with the user's yes. Written once with its tests, "
            "the converter saves this fix in every repo.",
            on_open="react",
        )
        ui.success(outcome.message)
        outcomes.append(outcome)
        state["proposed"].append(candidate.key)
        _write_state(state_file, state)
    return outcomes


def candidate_line(candidate: log.Candidate) -> str:
    spent = f", {candidate.tokens_spent} tokens" if candidate.tokens_spent else ""
    return (
        f'{candidate.rule}: "{candidate.pattern}" (fixed {candidate.occurrences} times in '
        f"{candidate.repo_count} repo(s), {candidate.points_won} point(s){spent})"
    )


def label_line(root: Path, rule: str, confirmed: int, dismissed: int) -> str:
    """The tally of one rule's places, with the public names of the repo's stacks."""
    found = standard.known_rule(rule)
    if found.detectable != "approximate":
        raise KilnError(f"{found.id}: its places are exact, there is nothing to confirm")
    if confirmed < 0 or dismissed < 0 or confirmed + dismissed == 0:
        raise KilnError("how many places: --confirmed N and --dismissed N")
    stacks = sorted(facts.read_repo(root).facts - NOT_STACKS)
    suffix = f" (stack: {', '.join(stacks)})" if stacks else ""
    return f"label: {found.id} = {confirmed} confirmed, {dismissed} false positive{suffix}"


def verdict(
    root: Path, rule: str, confirmed: int, dismissed: int, ask: Ask | None, *, yes: bool = False
) -> Sent | None:
    """One `Grid label: <RULE>` issue per rule; each tally a comment on it."""
    line = label_line(root, rule, confirmed, dismissed)
    if _never_labels(root):
        ui.note("Labels are off for this repo (you answered never).")
        return None
    answer = _consent([line], ask, yes, "for this repo")
    if answer == NEVER:
        subprocess.run(["git", "config", LABEL_CONSENT_KEY, NEVER], cwd=root, check=False)
    if answer != "yes":
        return None
    outcome = _send(
        f"Grid label: {standard.known_rule(rule).id}",
        f"{line}\n\nSent by `ion repo modernize verdict` (ion-repo {installed_version()}), "
        "with the user's yes.",
        on_open="comment",
    )
    ui.success(outcome.message)
    return outcome


def _never_labels(root: Path) -> bool:
    found = subprocess.run(
        ["git", "config", "--get", LABEL_CONSENT_KEY],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return found.stdout.strip() == NEVER


def _consent(lines: list[str], ask: Ask | None, yes: bool, never_scope: str) -> str:
    """The answer: yes, no or NEVER. Without a terminal nothing leaves: the lines are shown,
    to be sent with `--yes` once the person has said yes to them."""
    ui.write_line(
        f"\n  {ui.paint('Tell ion-repo?', palette.TITLE, bold=True)} This only would leave:"
    )
    for line in lines:
        ui.write_line(ui.paint(f"    {line}", ui.STONE_LIGHT))
    if yes:
        return "yes"
    if ask is None:
        ui.note("Nothing sent. Once the user has said yes to these lines: the same with --yes.")
        return "no"
    reply = ask(f"  [y]es, [n]ot now, ne[v]er {never_scope}: ").strip().lower()
    if reply.startswith("v"):
        return NEVER
    return "yes" if reply.startswith("y") else "no"


def _send(title: str, body: str, *, on_open: str) -> Sent:
    """Opens the issue, or adds to the open one of the same title (`react` or `comment`)."""
    link = Sent(f"{title}: open {gap_report.issue_link(title, body)}", reached=False)
    if shutil.which("gh") is None:
        return link
    repo = gap_report.ION_REPO_REPO
    found = _gh(
        "issue", "list", "-R", repo, "--state", "open",
        "--search", f'in:title "{title}"', "--json", "number,title",
    )  # fmt: skip
    if found.returncode != 0:
        return link
    try:
        same = [i["number"] for i in json.loads(found.stdout or "[]") if i["title"] == title]
    except ValueError, KeyError, TypeError:
        return link
    if not same:
        created = _gh("issue", "create", "-R", repo, "--title", title, "--body", body)
        if created.returncode != 0:
            return link
        return Sent(f"{title}: {created.stdout.strip()}", reached=True)
    number = same[0]
    if on_open == "comment":
        added = _gh("issue", "comment", str(number), "-R", repo, "--body", body)
    else:
        reactions = f"repos/{repo}/issues/{number}/reactions"
        added = _gh("api", "-X", "POST", reactions, "-f", "content=+1")
    if added.returncode != 0:
        return link
    return Sent(f"{title}: added to #{number}", reached=True)


def _gh(*args: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["gh", *args],
            capture_output=True,
            text=True,
            timeout=gap_report.GH_TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(["gh", *args], 1, "", "timeout")


def _read_state(path: Path) -> State:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {"never": bool(data["never"]), "proposed": list(data["proposed"])}
    except OSError, ValueError, KeyError, TypeError:
        return {"never": False, "proposed": []}


def _write_state(path: Path, state: State) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
