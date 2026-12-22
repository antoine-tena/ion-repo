"""`ion repo modernize run`: the roadmap worked unattended, one gap, one pull request
(ion-repo#T-74).

Headless Claude Code takes the items of `ion repo score --roadmap` one at a time (never a fleet),
each in its own worktree and branch from the integration branch, within a time budget per item and
per night said before anything starts. Nothing is taken on its word: the script checks the commit,
the score (the rule passes, not waived) and `ion repo check --tests` itself, then pushes the branch
and opens a pull request, the files out of scope named in it. Never merged. Each item's cost goes to
the modernize log, and a report is left for the morning.
"""

import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from ion_score import ui
from ion_score.score import FAILED, WAIVED, Finding, Report

from ion_repo import check, worktree
from ion_repo.fleet import WORKTREES_DIR, integration_branch
from ion_repo.modernize import guard, headless, log, standard
from ion_repo.modernize.report import Night, Outcome, format_report, write_report
from ion_repo.shell import KilnError, repo_root

DEFAULT_ITEM_MINUTES = 20
DEFAULT_NIGHT_MINUTES = 120
# The Pro quota's guard: a night never asks for more than a few hours of one session.
MAX_NIGHT_MINUTES = 180
# Items that ended before the base was checked.
NO_SESSION = frozenset({"skipped", "already_closed", "error"})


def confirm() -> None:
    """Three ok typed at a terminal before any unattended session starts."""
    from ion_repo.eval_skills import confirm as three_ok

    three_ok("modernize run")


def branch_name(rule: str) -> str:
    return f"{guard.BRANCH_PREFIX}{rule.lower()}"


def is_on_github_settings(item: Finding) -> bool:
    return not item.locations and "/settings/" in item.detail


def closed(report: Report, rule: str) -> bool:
    """The gap left the score by being met, not by a waiver."""
    found = standard.finding_of(report, rule)
    return found is None or found.status not in (FAILED, WAIVED)


def run(
    cwd: Path,
    *,
    item_minutes: int = DEFAULT_ITEM_MINUTES,
    night_minutes: int = DEFAULT_NIGHT_MINUTES,
    rule: str | None = None,
    model: str = headless.DEFAULT_MODEL,
    report_path: Path | None = None,
    dry_run: bool = False,
    clock: Callable[[], float] = time.monotonic,
) -> Night:
    _validate_budget(item_minutes, night_minutes, model)
    root = standard.main_tree(repo_root(cwd))
    base = integration_branch(root)
    items = standard.score_at(root, _base_ref(root, base)).roadmap()
    night = Night(root.name, item_minutes, night_minutes)
    night.by_hand = [item.rule for item in items if is_on_github_settings(item)]
    items = [item for item in items if not is_on_github_settings(item)]
    if rule is not None:
        wanted = standard.known_rule(rule).id
        items = [item for item in items if item.rule == wanted]
        if not items:
            raise KilnError(f"{wanted}: not an open item of the roadmap on {base}")
    night.planned = [item.rule for item in items]
    _say_plan(night, items, base, model)
    if not items or dry_run:
        return night
    _require(root)
    confirm()
    # A branch whose pull request was merged and deleted on GitHub no longer holds its item back.
    subprocess.run(
        ["git", "fetch", "-q", "--prune", "origin"], cwd=root, capture_output=True, check=False
    )

    path = report_path or (
        log.state_dir() / "reports" / f"{root.name}-{time.strftime('%Y-%m-%d-%H%M')}.md"
    )
    deadline = clock() + night_minutes * 60
    base_checked = False
    for index, item in enumerate(items):
        seconds_left = int(deadline - clock())
        if seconds_left < 60:
            night.deferred = night.planned[index:]
            break
        started = clock()
        try:
            outcome = _work(
                root,
                item,
                base,
                model=model,
                timeout_s=min(item_minutes * 60, seconds_left),
                check_base=not base_checked,
            )
        except (KilnError, OSError, subprocess.CalledProcessError) as error:
            outcome = Outcome(
                item.rule, item.title, "error", branch_name(item.rule), detail=str(error)
            )
        outcome = replace(outcome, seconds=clock() - started)
        base_checked = base_checked or outcome.status not in NO_SESSION
        night.outcomes.append(outcome)
        if outcome.ends_night:
            night.deferred = night.planned[index + 1 :]
        write_report(path, night)  # after each item: a night cut short still says what it did
        if outcome.ends_night:
            break
    write_report(path, night)
    print(format_report(night))
    ui.note(f"Report: {path}")
    return night


def _validate_budget(item_minutes: int, night_minutes: int, model: str) -> None:
    if item_minutes <= 0:
        raise KilnError("--item-minutes must be positive")
    if not 0 < night_minutes <= MAX_NIGHT_MINUTES:
        raise KilnError(
            f"--night-minutes must be between 1 and {MAX_NIGHT_MINUTES} (the Pro quota's guard)"
        )
    if item_minutes > night_minutes:
        raise KilnError("--item-minutes cannot exceed --night-minutes")
    if model not in headless.MODELS:
        raise KilnError(f"unknown model {model!r}: {' or '.join(headless.MODELS)}")


def _require(root: Path) -> None:
    """What would waste the night, checked before the three ok."""
    for tool in ("claude", "gh"):
        if shutil.which(tool) is None:
            raise KilnError(f"`{tool}` is needed by ion repo modernize run")
    if "origin" not in standard.git(root, "remote").split():
        raise KilnError("no origin remote: there is nowhere to open a pull request")
    if not check.has_checks(root):
        raise KilnError(
            "ion repo check --tests finds nothing to run here: no pull request could be proven"
        )


def _say_plan(night: Night, items: list[Finding], base: str, model: str) -> None:
    print(
        f"{night.repo}: {len(items)} roadmap item(s) from {base}, one at a time, "
        "a pull request each, never merged"
    )
    print(
        f"Budget: {night.item_minutes} min of session per item, {night.night_minutes} min for the "
        f"night (model: {model}, on your Pro quota)"
    )
    for number, item in enumerate(items, 1):
        mark = "  (to confirm)" if item.confirm else ""
        print(f"  {number}. {item.rule}  {item.title}{mark}")
    if night.by_hand:
        print(f"Left to you, GitHub settings: {', '.join(night.by_hand)}")


def _base_ref(root: Path, base: str) -> str:
    for ref in (f"origin/{base}", base):
        if _exists(root, ref):
            return ref
    return "HEAD"


def _exists(root: Path, ref: str) -> bool:
    command = ["git", "rev-parse", "--verify", "-q", ref]
    return subprocess.run(command, cwd=root, capture_output=True, check=False).returncode == 0


def _earlier_work(root: Path, branch: str, base_ref: str) -> str:
    """Why an earlier run's branch is left alone, "" when there is none. An empty leftover, every
    commit of it already in the base, is deleted."""
    if _exists(root, f"refs/remotes/origin/{branch}"):
        return "its branch is on origin already: merge or close its pull request"
    if (left := root / WORKTREES_DIR / branch.replace("/", "-")).exists():
        return f"an earlier run left its worktree, {left}: look at it, then remove it"
    if not _exists(root, f"refs/heads/{branch}"):
        return ""
    if standard.git(root, "rev-list", "--count", f"{base_ref}..{branch}") != "0":
        return "its branch holds an earlier run's commits: merge or delete it"
    standard.git(root, "branch", "-D", branch)
    return ""


def _work(
    root: Path, item: Finding, base: str, *, model: str, timeout_s: int, check_base: bool
) -> Outcome:
    branch = branch_name(item.rule)

    def done(
        status: str,
        detail: str = "",
        *,
        tokens: int = 0,
        pr_url: str = "",
        flagged: tuple[str, ...] = (),
        ends_night: bool = False,
    ) -> Outcome:
        return Outcome(
            item.rule,
            item.title,
            status,
            branch,
            tokens=tokens,
            detail=detail,
            pr_url=pr_url,
            flagged=flagged,
            ends_night=ends_night,
        )

    if reason := _earlier_work(root, branch, _base_ref(root, base)):
        return done("skipped", reason)
    tree = worktree.create_worktree(root, branch)
    start = standard.git(tree, "rev-parse", "HEAD")
    before = standard.score_at(tree, start)
    found = standard.finding_of(before, item.rule)
    if found is None or found.status != FAILED:
        _discard(root, tree, branch, start)
        return done("already_closed", f"the gap is not open on {base}")
    # Red before any change, no item could ever be proven: stop before spending the quota.
    if check_base and (failed := check.run_checks(tree, with_tests=True)):
        _discard(root, tree, branch, start)
        return done("base_red", f"already red on {base}: {', '.join(failed)}", ends_night=True)

    patterns = tuple(entry.pattern for entry in log.load() if entry.rule == item.rule)
    prompt = headless.build_prompt(
        found, branch, base, tuple(dict.fromkeys(filter(None, patterns)))
    )
    try:
        session = headless.launch_claude(tree, prompt, model=model, timeout_s=timeout_s)
    except subprocess.TimeoutExpired:
        return done("timed_out", f"over {timeout_s // 60} min, left in {tree}")
    except KilnError as error:
        # Out of quota, logged out, an unknown flag: the next item would fail the same way.
        return done("claude_failed", str(error), ends_night=True)

    status, detail = _verify(tree, branch, start, item.rule)
    scopes: list[guard.CommitScope] = []
    url = ""
    proven = status == "proven"
    if proven:
        scopes = guard.review(tree, base=start, rule=item.rule)
        try:
            url, status = _open_pull_request(tree, base, branch, item, scopes), "pr_opened"
        except KilnError as error:
            status, detail = "pr_failed", str(error)
    _log_cost(root, tree, item.rule, session, before, closed_it=proven)
    if status in ("pr_opened", "no_changes"):
        _discard(root, tree, branch, start)
    else:
        detail = f"{detail}, left in {tree}"
    return done(
        status,
        detail,
        tokens=session.tokens,
        pr_url=url,
        flagged=tuple(guard.flagged_lines(scopes)),
    )


def _verify(tree: Path, branch: str, start: str, rule: str) -> tuple[str, str]:
    """What the script sees of the session's work, whatever the session said."""
    if standard.git(tree, "branch", "--show-current") != branch:
        return "wrong_branch", "the session left its branch"
    changed = standard.git(tree, "diff", "--name-only", start, "HEAD").splitlines()
    dirty = standard.git(tree, "status", "--porcelain")
    if not changed and not dirty:
        return "no_changes", "nothing committed"
    if dirty:
        return "uncommitted", "changes left uncommitted"
    if any(Path(name).name in guard.WAIVER_FILES for name in changed):
        return "waived", "a waiver needs your yes: read it before anything leaves"
    report = standard.score_at(tree, "HEAD")
    if not closed(report, rule):
        return "gap_open", f"{rule} is not met: still open, or waived"
    if failed := check.run_checks(tree, with_tests=True):
        return "checks_failed", f"failed: {', '.join(failed)}"
    return "proven", ""


def _log_cost(
    root: Path,
    tree: Path,
    rule: str,
    session: headless.Session,
    before: Report,
    *,
    closed_it: bool,
) -> None:
    """O17: what the item cost, a failed one included; only a closed one can repeat."""
    head = standard.git(tree, "rev-parse", "HEAD")
    after = standard.score_at(tree, head)
    log.append(
        log.Entry(
            rule=rule,
            pattern=headless.pattern_of(session.text) if closed_it else "",
            repo=root.name,
            points_won=max(0, (after.score or 0) - (before.score or 0)) if closed_it else 0,
            tokens_spent=session.tokens,
            items_left=len(after.roadmap()),
            commit=head if closed_it else "",
            recorded_at=log.now(),
        )
    )


def _discard(root: Path, tree: Path, branch: str, start: str) -> None:
    """Removes a worktree that holds nothing more (never forced), and a branch with no commit."""
    removed = subprocess.run(
        ["git", "worktree", "remove", str(tree)], cwd=root, capture_output=True, check=False
    )
    if removed.returncode == 0 and standard.git(root, "rev-parse", branch) == start:
        standard.git(root, "branch", "-D", branch)


def _open_pull_request(
    tree: Path, base: str, branch: str, item: Finding, scopes: list[guard.CommitScope]
) -> str:
    standard.git(tree, "push", "-u", "origin", f"{branch}:{branch}")
    body = [
        f"Unattended roadmap item `{item.rule}`: {item.title}.",
        "",
        f"Why: {item.why}",
        "",
        f"Checked by the script: `ion repo score --rule {item.rule}` passes without a waiver, "
        "`ion repo check --tests` is green. Never merged automatically.",
    ]
    if flagged := guard.flagged_lines(scopes):
        body += ["", "**Beyond the rule's places and their tests, to check:**", ""]
        body += [f"- `{line}`" for line in flagged]
    body += [f"\nScope not judged: {s.unjudged}." for s in scopes if s.unjudged]
    created = subprocess.run(
        ["gh", "pr", "create", "--base", base, "--head", branch,
         "--title", f"chore(modernize): close {item.rule}", "--body", "\n".join(body)],
        cwd=tree,
        capture_output=True,
        text=True,
        check=False,
    )  # fmt: skip
    if created.returncode != 0:
        raise KilnError(f"pushed, but gh pr create failed: {created.stderr.strip()}")
    return created.stdout.strip().splitlines()[-1]
