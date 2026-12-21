"""The arguments of `ion repo modernize` and what each action runs."""

import argparse
import sys
from pathlib import Path

from ion_score import ui

from ion_repo.shell import KilnError, repo_root


def add_arguments(parser: argparse.ArgumentParser) -> None:
    actions = parser.add_subparsers(
        dest="action", help="run, log, stats (the default), propose, guard or verdict"
    )

    def action(name: str, sentence: str) -> argparse.ArgumentParser:
        return actions.add_parser(name, help=sentence, description=sentence)

    _add_run(action("run", "work the roadmap unattended (asks three ok first)"))

    log_parser = action("log", "log the gap a commit closed, its cost measured")
    log_parser.add_argument("--rule", required=True, help="the rule closed")
    log_parser.add_argument("--pattern", required=True, help="the technique in a few words")
    log_parser.add_argument("--commit", default="HEAD", help="the commit (default: HEAD)")
    log_parser.add_argument("--points-won", type=int, help="instead of the score's difference")
    log_parser.add_argument("--tokens-spent", type=int, help="instead of the transcript's count")

    stats = action("stats", "what each rule cost, and the fixes made twice")
    stats.add_argument("--rule", help="this rule only, with the patterns already logged")

    propose = action("propose", "propose a fix made twice as a converter")
    propose.add_argument("--yes", action="store_true", help="the user said yes to these lines")

    scope = action("guard", "flag what a modernize commit touches out of scope")
    scope.add_argument("--base", help="commits since there (default: the integration branch)")
    scope.add_argument("--rule", help="judge every commit against this rule")

    verdict = action("verdict", "tell ion-repo how 'to confirm' places turned out")
    verdict.add_argument("rule", help="the approximate rule")
    verdict.add_argument("--confirmed", type=int, default=0, help="places that were real gaps")
    verdict.add_argument("--dismissed", type=int, default=0, help="false positives")
    verdict.add_argument("--yes", action="store_true", help="the user said yes to this line")


def _add_run(parser: argparse.ArgumentParser) -> None:
    from ion_repo.modernize import headless, run

    parser.add_argument("path", type=Path, nargs="?", default=Path(), help="the repo")
    parser.add_argument(
        "--item-minutes",
        type=int,
        default=run.DEFAULT_ITEM_MINUTES,
        help=f"session time per item (default: {run.DEFAULT_ITEM_MINUTES})",
    )
    parser.add_argument(
        "--night-minutes",
        type=int,
        default=run.DEFAULT_NIGHT_MINUTES,
        help=f"time for the night (default: {run.DEFAULT_NIGHT_MINUTES}, "
        f"at most {run.MAX_NIGHT_MINUTES})",
    )
    parser.add_argument("--rule", help="this rule of the roadmap only")
    parser.add_argument(
        "--model",
        default=headless.DEFAULT_MODEL,
        choices=headless.MODELS,
        help=f"the model of the sessions (default: {headless.DEFAULT_MODEL})",
    )
    parser.add_argument("--report", type=Path, help="write the morning report there")
    parser.add_argument("--dry-run", action="store_true", help="the plan and budget, no session")


def dispatch(arguments: argparse.Namespace) -> None:
    ask = input if sys.stdin.isatty() and sys.stdout.isatty() else None
    action = arguments.action or "stats"
    if action == "run":
        from ion_repo.modernize import run

        run.run(
            arguments.path.resolve(),
            item_minutes=arguments.item_minutes,
            night_minutes=arguments.night_minutes,
            rule=arguments.rule,
            model=arguments.model,
            report_path=arguments.report,
            dry_run=arguments.dry_run,
        )
    elif action == "stats":
        show_stats(getattr(arguments, "rule", None))
    elif action == "propose":
        from ion_repo.modernize import upstream

        upstream.propose(ask, yes=arguments.yes)
    elif action == "log":
        _log(repo_root(Path.cwd()), arguments)
    elif action == "guard":
        from ion_repo.modernize import guard

        if count := guard.show(repo_root(Path.cwd()), arguments.base, arguments.rule):
            raise KilnError(f"{count} file(s) out of scope")
    else:
        from ion_repo.modernize import upstream

        upstream.verdict(
            repo_root(Path.cwd()),
            arguments.rule,
            arguments.confirmed,
            arguments.dismissed,
            ask,
            yes=arguments.yes,
        )


def _log(root: Path, arguments: argparse.Namespace) -> None:
    from ion_repo.modernize import log

    entry, new = log.record(
        root,
        arguments.rule,
        arguments.pattern,
        commit=arguments.commit,
        points_won=arguments.points_won,
        tokens_spent=arguments.tokens_spent,
    )
    if not new:
        ui.note(f"{entry.rule}: commit {entry.commit[:8]} is logged already.")
        return
    spent = f"{entry.tokens_spent} tokens" if entry.tokens_spent else "tokens unknown"
    ui.success(
        f"Logged {entry.rule}: {entry.points_won} point(s), {spent}, "
        f"{entry.items_left} item(s) left."
    )
    if any((c.rule, c.pattern) == (entry.rule, entry.pattern) for c in log.candidates(log.load())):
        ui.note("Fixed this way before: ion repo modernize propose, to make it a converter.")


def show_stats(rule: str | None = None) -> None:
    from ion_repo.modernize import log, standard, upstream

    entries = log.load()
    if rule:
        wanted = standard.known_rule(rule).id
        entries = [entry for entry in entries if entry.rule == wanted]
    if not entries:
        ui.note("No gap logged yet (ion repo modernize log, or run).")
        return
    lines = []
    for item in log.stats(entries):
        lines.append(
            f"- {item.rule}: {item.runs} run(s), {item.points_won} point(s), "
            f"{item.tokens_spent} tokens, {item.items_left} item(s) left, {item.repos} repo(s)"
        )
        lines += [f"    {pattern}" for pattern in item.patterns]
    ui.panel("What each rule cost", lines)
    if found := log.candidates(entries):
        ui.panel("Converter candidates", [f"- {upstream.candidate_line(c)}" for c in found])
