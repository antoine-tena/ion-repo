"""ion-repo: Claude Code's workshop. Generates a project, tunes its settings and keeps it up to
date."""

import argparse
import datetime
import os
import re
import shlex
import sys
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn, TextIO, cast

from ion_score import ui

from ion_repo import banner, renames, repo_update, telemetry, tool_update
from ion_repo.config import load_config
from ion_repo.shell import KilnError, repo_root
from ion_repo.versions import installed_version

if TYPE_CHECKING:
    from ion_repo import new

EXIT_FAILURE = 1
EXIT_INTERRUPTED = 130  # 128 + SIGINT, as shells report it
PROJECT_NAME = re.compile(r"[a-z][a-z0-9-]*")
SIZES = ("tiny", "small", "medium", "large")
PROJECT_TYPES = ("app", "api", "site", "dashboard", "analysis", "cli", "desktop")
BACKENDS = ("django", "fastapi", "data", "cli", "java", "none")
FRONTENDS = ("nuxt", "next", "astro", "vite-react", "tauri", "streamlit", "dash", "none")
LANGUAGES = ("en", "fr")


# Home screen: commands by section; the role of each comes from its argparse help.
COMMAND_GROUPS = (
    ("Project", ("new", "adopt", "install", "publish", "update", "set", "tickets", "waive")),
    (
        "Day to day",
        (
            "dev",
            "open",
            "check",
            "test",
            "preview",
            "clones",
            "ci",
            "contract",
            "doctor",
            "backlog",
            "session",
            "worktree",
            "cleanup",
            "pause",
            "token",
            "frame",
            "eval-skills",
            "completion",
        ),
    ),
    ("The Ion standard", ("standard", "score", "fix", "modernize", "bot")),
    ("All repos", ("status", "update --all", "version")),
)
FLEET_UPDATE_ROLE = "update every ion-repo repo, merged straight away"
EXAMPLES = (
    "ion repo new atelier --size small --backend fastapi",
    "ion repo update --major",
    "ion repo set podman=true",
    "ion repo set --global             # this machine's settings",
)
# Kept as an alias for older docs and skills.
COMMAND_ALIASES = {"grid": "standard"}
# French names of kiln 0.3, still accepted with a warning until the next minor release.
LEGACY_COMMANDS = {"contrat": "contract"}
LEGACY_OPTIONS = {
    "ci": {
        "--sauter": "--skip",
        "--sans-pousser": "--no-push",
        "--garder": "--keep",
        "--statut": "--status",
    },
    "set": {"--poste": "--global"},
    # Copier's raw questionnaire, before ion-repo#T-184.
    "new": {"--all-questions": "--tailored"},
}
NO_RECAP_COMMANDS = frozenset(
    {
        "dev",
        "ci",
        "status",
        "doctor",
        "version",
        "waive",
        "standard",
        "score",
        "fix",
        "pause",
        "token",
        "worktree",
        "cleanup",
        "open",
        "frame",
        "eval-skills",
        "modernize",
        "bot",
        "clones",
        "preview",
        "test",
    }
)
HELP_FLAGS: tuple[list[str], ...] = ([], ["-h"], ["--help"])


class _VersionAction(argparse.Action):
    """`--version` (`-V` as uv and ruff have it, `-v` as typed by habit), computed only when
    asked: `installed_version()` runs git on an install from a folder, a cost the other commands
    need not pay."""

    def __init__(self, option_strings: Sequence[str], dest: str, **_: object) -> None:
        super().__init__(option_strings, dest, nargs=0, help="show the version of ion-repo")

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: object,
        option_string: str | None = None,
    ) -> NoReturn:
        print(installed_version())
        parser.exit()


class _KilnParser(argparse.ArgumentParser):
    """A command's `--help` drawn like the home screen (banner, sections) instead of argparse's
    plain text, its usage short as uv has it (`ion repo new [options] [directory]`)."""

    def print_help(self, file: object = None) -> None:
        self.color = False  # Python 3.14 paints argparse's help, which ours paints itself
        formatter = self._get_formatter()
        groups: list[banner.OptionGroup] = []
        for title, positional in (("Arguments", True), ("Options", False)):
            options = [
                (formatter._format_action_invocation(action), _sentence(formatter, action))
                for action in self._actions
                if bool(action.option_strings) != positional
                and not isinstance(action, argparse._HelpAction)
                and action.help != argparse.SUPPRESS
            ]
            if options:
                groups.append((title, options))
        positionals = [
            formatter._format_args(action, formatter._get_default_metavar_for_positional(action))
            for action in self._actions
            if not action.option_strings
        ]
        usage = " ".join([self.prog, "[options]", *positionals])
        banner.show_command_help(_sentence(formatter, self), usage, groups)


def _sentence(formatter: argparse.HelpFormatter, source: object) -> str:
    if isinstance(source, argparse.Action):
        text = formatter._expand_help(source) if source.help else ""
    else:
        text = getattr(source, "description", None) or ""
    return text[:1].upper() + text[1:]


def modernize(arguments: Sequence[str]) -> list[str]:
    """The arguments with aliases and kiln 0.3 names replaced by today's."""
    modern = list(arguments)
    if modern and modern[0] in COMMAND_ALIASES:
        modern[0] = COMMAND_ALIASES[modern[0]]
    elif modern and modern[0] in LEGACY_COMMANDS:
        modern[0] = _flag_legacy(modern[0], LEGACY_COMMANDS[modern[0]])
    options = LEGACY_OPTIONS.get(modern[0], {}) if modern else {}
    for index, argument in enumerate(modern[1:], start=1):
        name, equals, value = argument.partition("=")
        if name in options:
            modern[index] = _flag_legacy(name, options[name]) + equals + value
    return modern


def _flag_legacy(old: str, new: str) -> str:
    print(
        f"ion-repo: `{old}` is now `{new}`; the old name goes away at the next minor release.",
        file=sys.stderr,
    )
    return new


def _size(value: str) -> str:
    """A size; its name after the fire, before kiln 0.4.10 (`ember`), still read and flagged."""
    return _flag_legacy(value, renames.SIZES[value]) if value in renames.SIZES else value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ion repo", description=__doc__)
    parser.add_argument("-V", "-v", "--version", action=_VersionAction)
    parser.add_argument(
        "--plain",
        action="store_true",
        help="plain output: no color, no spinner, no box drawing, words instead of symbols",
    )
    commands = parser.add_subparsers(dest="command", parser_class=_KilnParser)
    _add_new_command(commands)
    adopt_parser = commands.add_parser("adopt", help="bring an existing repo under ion-repo")
    adopt_parser.add_argument(
        "--size", type=_size, choices=SIZES, help="size of the project (default: small)"
    )
    adopt_parser.add_argument("--template", help="template source (path or git URL)")
    adopt_parser.add_argument(
        "--agents",
        type=lambda names: names.split(","),
        metavar="AGENTS",
        help="agents to lay the instructions for: claude, codex, cursor, gemini, copilot, or none",
    )
    install_parser = commands.add_parser("install", help="set up this machine after a clone")
    install_parser.add_argument(
        "--machine",
        action="store_true",
        help="ion-repo for the whole machine (command, Claude plugin, settings), even from a repo",
    )
    commands.add_parser("publish", help="create the private GitHub repo and protect its branches")
    _add_update_command(commands)
    _add_dev_command(commands)
    test_parser = commands.add_parser("test", help="run the project's tests")
    test_parser.add_argument(
        "--changed", action="store_true", help="only the tests the edits touch"
    )
    check_parser = commands.add_parser("check", help="run the project's checks")
    check_parser.add_argument(
        "--tests", action="store_true", help="the test suites too (the release runs them)"
    )
    check_parser.add_argument(
        "--all", action="store_true", help="the whole repo, not only the branch's changes"
    )
    check_parser.add_argument(
        "--site", metavar="SLUG", help="fleet repo: the checks of this site alone"
    )
    check_parser.add_argument(
        "--json", action="store_true", help="with --site: the report alone, as JSON"
    )
    preview_parser = commands.add_parser(
        "preview", help="fleet repo: upload one site as a preview of its Worker"
    )
    preview_parser.add_argument("--site", metavar="SLUG", required=True, help="the site")
    preview_parser.add_argument(
        "--json", action="store_true", help='the answer alone: {"slug": ..., "address": ...}'
    )
    clones_parser = commands.add_parser(
        "clones", help="the duplicated code the branch brought, beside the original to reuse"
    )
    clones_scope = clones_parser.add_mutually_exclusive_group()
    clones_scope.add_argument(
        "--base", help="compare with this ref (default: where the branch left develop)"
    )
    clones_scope.add_argument(
        "--all", action="store_true", help="every duplicate of the repo, not only the branch's"
    )
    _add_ci_command(commands)
    commands.add_parser("contract", help="regenerate openapi.json and the frontend types")
    version_parser = commands.add_parser(
        "version", help="versions of ion-repo: public, candidates, next"
    )
    version_parser.add_argument(
        "action",
        nargs="?",
        choices=["cut", "promote"],
        help="cut: release branch, then candidate; promote: the candidate ready, made public",
    )
    version_parser.add_argument("number", nargs="?", help="promote: the version (vX.Y.Z)")
    version_parser.add_argument(
        "--urgent", action="store_true", help="promote: no soak nor repo, the CI green only"
    )
    version_step = version_parser.add_mutually_exclusive_group()
    version_step.add_argument(
        "--minor", action="store_true", help="the next one is a milestone: bump the minor"
    )
    version_step.add_argument(
        "--stable",
        action="store_true",
        help="leave 0.x for 1.0.0 (needs the `## v1.0.0` note stating the promise)",
    )
    doctor_parser = commands.add_parser(
        "doctor", help="diagnose this machine and the repo, with the fixes"
    )
    doctor_parser.add_argument(
        "--fix", action="store_true", help="apply the safe fixes, after one confirmation"
    )
    _add_standard_command(commands)
    _add_score_command(commands)
    _add_fix_command(commands)
    _add_modernize_command(commands)
    _add_bot_command(commands)
    _add_pause_command(commands)
    _add_token_command(commands)
    _add_worktree_command(commands)
    _add_cleanup_command(commands)
    _add_open_command(commands)
    _add_frame_command(commands)
    _add_eval_skills_command(commands)
    status_parser = commands.add_parser(
        "status", help="state of the ion-repo repos of the code folder"
    )
    status_parser.add_argument("--all", action="store_true", help="every repo (the default)")
    status_parser.add_argument(
        "--releases",
        action="store_true",
        help="what each repo has to release (ahead of main, tag, license, pypi, deploy, blockers)",
    )
    set_parser = commands.add_parser(
        "set", help="show or change the repo's settings (outside a repo: this machine's)"
    )
    set_parser.add_argument("assignments", nargs="*", metavar="key=value")
    set_parser.add_argument(
        "--global",
        dest="machine",
        action="store_true",
        help="this machine's settings, even from a repo",
    )
    tickets_parser = commands.add_parser(
        "tickets", help="write the repo's ticket IDs as <repo>#T-NN, shown before writing"
    )
    tickets_parser.add_argument("paths", nargs="*", help="more files to convert")
    tickets_parser.add_argument("--yes", action="store_true", help="write without asking")
    tickets_parser.add_argument("--dry-run", action="store_true", help="show, write nothing")
    _add_session_command(commands)
    _add_waive_command(commands)
    completion_parser = commands.add_parser(
        "completion", help="shell completion script (bash, zsh, or fish)"
    )
    completion_parser.add_argument(
        "shell",
        nargs="?",
        default="bash",
        choices=["bash", "zsh", "fish"],
        help="target shell (default: bash)",
    )
    for choice in commands._choices_actions:
        commands.choices[choice.dest].description = choice.help
    return parser


def _subcommand_completions() -> list[tuple[str, str, list[str], list[str]]]:
    """Return (name, description, sorted options, sorted positional choices) per command."""
    subparsers = next(
        action
        for action in build_parser()._actions
        if isinstance(action, argparse._SubParsersAction)
    )
    entries: list[tuple[str, str, list[str], list[str]]] = []
    for name, subparser in sorted(subparsers.choices.items()):
        options: set[str] = set()
        choices: set[str] = set()
        for action in subparser._actions:
            options.update(action.option_strings)
            if not action.option_strings and action.choices:
                choices.update(str(choice) for choice in action.choices)
        description = (subparser.description or "").replace("\n", " ").strip()
        entries.append((name, description, sorted(options), sorted(choices)))
    return entries


def generate_bash_completion() -> str:
    """Bash completion script drawn from the parser: commands, then their options and choices."""
    entries = _subcommand_completions()
    cases = []
    for name, _, options, choices in entries:
        words = " ".join(sorted([*options, *choices]))
        cases.append(
            f"        {name})\n"
            f'            COMPREPLY=( $(compgen -W "{words}" -- "$cur") )\n'
            f"            ;;"
        )
    commands = " ".join(name for name, _, _, _ in entries)
    return f"""# ion-repo bash completion: eval "$(ion-repo completion bash)"
_kiln_completion() {{
    local cur="${{COMP_WORDS[COMP_CWORD]}}"
    COMPREPLY=()
    if [[ $COMP_CWORD -eq 1 ]]; then
        COMPREPLY=( $(compgen -W "{commands}" -- "$cur") )
        return 0
    fi
    case "${{COMP_WORDS[1]}}" in
{"\n".join(cases)}
    esac
}}
complete -F _kiln_completion ion-repo kiln"""


def generate_zsh_completion() -> str:
    """Zsh completion script drawn from the parser: commands, then their options and choices."""
    entries = _subcommand_completions()
    command_lines = []
    cases = []
    for name, description, options, choices in entries:
        escaped_desc = description.replace("'", "'\\''")
        entry = f"'{name}:{escaped_desc}'" if escaped_desc else f"'{name}'"
        command_lines.append(f"            {entry}")
        words = " ".join(shlex.quote(word) for word in [*options, *choices])
        cases.append(f"        {name})\n            compadd -- {words}\n            ;;")
    return f"""#compdef ion-repo kiln
# ion-repo zsh completion: eval "$(ion-repo completion zsh)"
_ion_repo_completion() {{
    local -a commands
    if (( CURRENT == 2 )); then
        commands=(
{"\n".join(command_lines)}
        )
        _describe 'command' commands
        return
    fi
    case "${{words[2]}}" in
{"\n".join(cases)}
    esac
}}
# A fresh ~/.zshrc (macOS) has not started zsh's completion system yet.
if (( ! $+functions[compdef] )); then
    autoload -Uz compinit && compinit
fi
compdef _ion_repo_completion ion-repo kiln"""


def _escape_fish(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$")


def generate_fish_completion() -> str:
    """Fish completion script drawn from the parser: commands, then their options and choices."""
    entries = _subcommand_completions()
    lines = [
        "# ion-repo fish completion: ion-repo completion fish | source",
        "for cmd in ion-repo kiln",
        "    complete -c $cmd -e",
    ]
    for name, description, _, _ in entries:
        desc = _escape_fish(description)
        lines.append(f'    complete -c $cmd -f -n "__fish_use_subcommand" -a "{name}" -d "{desc}"')
    for name, _, options, choices in entries:
        cond = f"__fish_seen_subcommand_from {name}"
        for opt in options:
            if opt.startswith("--"):
                lines.append(f'    complete -c $cmd -n "{cond}" -l "{opt[2:]}"')
            elif opt.startswith("-") and len(opt) == 2:
                lines.append(f'    complete -c $cmd -n "{cond}" -s "{opt[1:]}"')
            elif opt.startswith("-"):
                lines.append(f'    complete -c $cmd -n "{cond}" -o "{opt[1:]}"')
        if choices:
            lines.append(f'    complete -c $cmd -n "{cond}" -a "{" ".join(choices)}"')
    lines.append("end")
    return "\n".join(lines)


def generate_completion(shell: str = "bash") -> str:
    """Shell completion script for bash, zsh, or fish."""
    generators = {
        "bash": generate_bash_completion,
        "zsh": generate_zsh_completion,
        "fish": generate_fish_completion,
    }
    return generators[shell]()


def _dispatch_version(arguments: argparse.Namespace, root: Path) -> None:
    if arguments.action == "cut":
        from ion_repo import shipping

        shipping.cut(root, milestone=arguments.minor, stable=arguments.stable)
    elif arguments.action == "promote":
        from ion_repo import shipping

        shipping.promote(root, arguments.number, arguments.urgent)
    else:
        from ion_repo import release

        release.show_release_status(root, milestone=arguments.minor, stable=arguments.stable)


# The options of the roadmap an ion-score after 0.1.2 brings.
PLANNED_ROADMAP = ("for_claude", "budget", "write_issues", "write_agents")
# Outputs of `score` that are not the report on screen: no banner above, no date after them.
NOT_THE_REPORT = ("json", "badge", "roadmap", "rule", *PLANNED_ROADMAP)


def _is_score_subset(arguments: argparse.Namespace) -> bool:
    return any(getattr(arguments, option, None) for option in NOT_THE_REPORT)


def _dispatch_score(arguments: argparse.Namespace) -> None:
    from ion_score import cli as score_cli

    from ion_repo.dev.menu import is_interactive
    from ion_repo.plain_roadmap import PlainOutput, checklist, without_claude

    root = arguments.path.resolve()
    out: TextIO = sys.stdout
    if root.is_dir() and not arguments.json and without_claude(root):
        asks_more = any(getattr(arguments, option, None) for option in PLANNED_ROADMAP)
        if arguments.roadmap and not (
            arguments.rule or arguments.against or arguments.write or asks_more
        ):
            from ion_score.score import score_repo

            print("\n".join(checklist(score_repo(root))))
            return
        out = cast(TextIO, PlainOutput(sys.stdout))
    is_report = not _is_score_subset(arguments)
    # The report made to be screenshotted: the ion above the score, at a terminal only.
    if is_report and not arguments.against and root.is_dir() and ui.is_styled():
        from ion_repo.banner import show_banner

        show_banner("score", root)
    # Only a person at a terminal says yes: a script or a Claude session is never asked.
    score_cli.run_score(arguments, input if is_interactive() else None, out)
    if is_report:
        from ion_repo import quality_sheet

        print(ui.paint(quality_sheet.grid_date_line(), ui.STONE))


def _add_standard_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    from ion_score import cli as score_cli

    score_cli.add_grid_arguments(
        commands.add_parser(
            "standard", help="the Ion standard: the rules ion-repo holds as the best, with sources"
        )
    )


def _add_score_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    from ion_score import cli as score_cli

    score_cli.add_score_arguments(
        commands.add_parser(
            "score",
            help="any repo measured against the Ion standard, in seconds, no token",
        )
    )


def _add_fix_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    from ion_score import cli as score_cli

    score_cli.add_fix_arguments(
        commands.add_parser(
            "fix", help="close by script every gap a script can close, on a branch, with proof"
        )
    )


def _add_modernize_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    from ion_repo.modernize import commands as modernize_commands

    modernize_commands.add_arguments(
        commands.add_parser(
            "modernize",
            help="the roadmap's gaps: worked unattended, kept in scope, their cost measured",
        )
    )


def _add_bot_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    bot_parser = commands.add_parser(
        "bot",
        help=(
            "ion-repo-bot's run: ion repo update and ion repo fix on ion-repo/bot,"
            " for one pull request"
        ),
    )
    bot_parser.add_argument(
        "path", type=Path, nargs="?", default=Path(), help="the repo (default: here)"
    )
    bot_parser.add_argument("--no-update", action="store_true", help="ion repo fix only")
    bot_parser.add_argument("--body", type=Path, help="write the pull request's body there")
    bot_parser.add_argument(
        "--no-workflows",
        action="store_true",
        help="leave out what writes .github/workflows/ (GITHUB_TOKEN may not push it)",
    )


def _add_pause_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    pause_parser = commands.add_parser(
        "pause", help="keep this Claude Code session's place, listed at the next start"
    )
    pause_parser.add_argument(
        "name", nargs="?", default="", help="the session in a few words (none: names proposed)"
    )
    pause_parser.add_argument("--next", default="", help="the next step")


def _add_token_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    token_parser = commands.add_parser(
        "token", help="paste a secret hidden (or generate one) into .<service>/token or a tool"
    )
    token_parser.add_argument("service", help="the service name (e.g. pypi, cloudflare)")
    token_parser.add_argument(
        "--to",
        dest="to_command",
        metavar="COMMAND",
        help="pipe the secret into this command's stdin without writing it to disk",
    )
    token_parser.add_argument(
        "--generate",
        nargs="?",
        const=32,
        default=None,
        type=int,
        metavar="LENGTH",
        help="generate a random secret (default 32 chars), save it and optionally push with --to",
    )


def _run_worktree(arguments: argparse.Namespace) -> None:
    from ion_repo import worktree, worktree_batch, worktree_list

    if arguments.merge or arguments.delete:
        act = worktree_batch.merge_batch if arguments.merge else worktree_batch.delete_batch
        if not act(Path.cwd(), arguments.merge or arguments.delete):
            sys.exit(1)
    elif arguments.branch:
        worktree.create_worktree(Path.cwd(), arguments.branch)
    else:
        worktree_list.list_worktrees(Path.cwd(), as_json=arguments.json)


def _add_worktree_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    worktree_parser = commands.add_parser(
        "worktree", help="create a work branch in a ready worktree; see, merge or remove several"
    )
    worktree_parser.add_argument(
        "branch", nargs="?", help="branch to start (e.g. feat/my-feature); without it, the list"
    )
    batch = worktree_parser.add_mutually_exclusive_group()
    batch.add_argument("--merge", nargs="+", metavar="BRANCH", help="merge these, push, clean up")
    batch.add_argument("--delete", nargs="+", metavar="BRANCH", help="remove these worktrees")
    worktree_parser.add_argument("--json", action="store_true", help="output the list as JSON")


def _add_cleanup_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    cleanup_parser = commands.add_parser(
        "cleanup", help="classify worktrees and branches, remove safe ones, or undo"
    )
    cleanup_parser.add_argument(
        "--dry-run", action="store_true", help="classify without removing anything"
    )
    cleanup_parser.add_argument(
        "--undo",
        action="store_true",
        help="restore worktrees and branches removed by the last cleanup",
    )
    cleanup_parser.add_argument("--json", action="store_true", help="output the report as JSON")


def _add_open_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    open_parser = commands.add_parser(
        "open", help="open a page, file or folder on the person's desktop (WSL included)"
    )
    open_parser.add_argument("target", help="URL, file or folder to open")
    open_parser.add_argument(
        "--with", dest="browser", metavar="BROWSER", help="open in a named browser (e.g. firefox)"
    )


def _add_frame_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    frame_parser = commands.add_parser(
        "frame", help="print the two rules that frame an Ion tool's skill answer"
    )
    frame_parser.add_argument(
        "tool", help="the Ion tool: its word or its plugin (repo, ion-learn, grog...)"
    )
    frame_parser.add_argument("skill", help="its skill (summary, merge...)")
    frame_parser.add_argument(
        "--width", type=int, help="the rules' width (default: the terminal's, less 6)"
    )


def _add_session_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    backlog_parser = commands.add_parser(
        "backlog", help="the map of docs/backlog/: production, each release's tickets, the rest"
    )
    backlog_parser.add_argument(
        "--release", help="one release only, by its name or version (`v3.2.0`)"
    )
    backlog_parser.add_argument(
        "--archive",
        action="store_true",
        help="move the closed tickets of past months from done.md to done/YYYY-MM.md",
    )
    session_parser = commands.add_parser(
        "session", help="the line that opens a Claude Code session on backlog tickets"
    )
    session_parser.add_argument(
        "tickets", nargs="+", help="ticket IDs (T-12, 12, <repo>#T-12), or `move [<id> <repo>]`"
    )
    session_parser.add_argument(
        "--effort",
        choices=("low", "medium", "high", "xhigh", "max"),
        help="instead of the tickets' (their Session field, else their size)",
    )
    session_parser.add_argument(
        "--note", action="append", default=[], help="a line added to the prompt (repeatable)"
    )
    session_parser.add_argument(
        "--subagent",
        action="store_true",
        help="print the brief for the `ticket` subagent (one ticket) instead of a line to paste",
    )
    session_parser.add_argument(
        "--agy",
        action="store_true",
        help="print the line that opens Antigravity CLI (`agy`) instead of Claude Code's",
    )
    session_parser.add_argument(
        "--undo",
        action="store_true",
        help="move: undo the last session move from the journal",
    )


def _add_eval_skills_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    eval_parser = commands.add_parser(
        "eval-skills", help="check that the repo plugin's skills fire (asks three ok first)"
    )
    eval_parser.add_argument(
        "--skill",
        action="append",
        default=[],
        help="a skill to test, repeatable (default: those changed against develop)",
    )
    eval_parser.add_argument(
        "--all", dest="every", action="store_true", help="every case of plugins/repo/evals/"
    )
    eval_parser.add_argument(
        "--max-cost-usd", type=float, default=2.0, help="cost ceiling of the run (default: 2)"
    )
    eval_parser.add_argument(
        "--dry-run", action="store_true", help="show the cases and the command, start nothing"
    )


def _add_waive_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    waive_parser = commands.add_parser(
        "waive", help="waive a rule of ion-repo, or freeze a file (no argument: list)"
    )
    waive_parser.add_argument(
        "target", nargs="?", metavar="RULE|file", help="rule identifier, or generated file"
    )
    waive_parser.add_argument("--reason", default="", help="why (required)")
    waive_parser.add_argument("--paths", nargs="+", default=[], help="git patterns covered")
    waive_parser.add_argument(
        "--renew", action="store_true", help="renew: next step, reason asked again, paths kept"
    )
    waive_parser.add_argument("--permanent", action="store_true", help="waiver with no deadline")
    waive_parser.add_argument("--upstream", default="", help="issue or PR opened on ion-repo")


def _add_new_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    new_parser = commands.add_parser("new", help="generate a complete new project")
    new_parser.add_argument(
        "directory", type=Path, nargs="?", help="project folder (otherwise asked: project name)"
    )
    new_parser.add_argument("--name", help="short name (default: folder name)")
    new_parser.add_argument("--title", help="displayed title")
    new_parser.add_argument("--description", help="one sentence about the project")
    new_parser.add_argument("--owner", help="owning GitHub account")
    new_parser.add_argument("--team", help="comma-separated GitHub logins")
    new_parser.add_argument("--size", type=_size, choices=SIZES, help="size of the project")
    new_parser.add_argument(
        "--type", dest="project_type", choices=PROJECT_TYPES, help="what you are building"
    )
    new_parser.add_argument("--backend", choices=BACKENDS, help="backend (otherwise suggested)")
    new_parser.add_argument("--frontend", choices=FRONTENDS, help="frontend (otherwise suggested)")
    new_parser.add_argument("--podman", action="store_true", help="podman containers")
    new_parser.add_argument(
        "--fleet",
        action="store_true",
        help="one repo for many Astro sites (core/, sites/<slug>/)",
    )
    new_parser.add_argument(
        "--vps", metavar="USER@HOST", help="deploy to this server (Django + podman)"
    )
    new_parser.add_argument("--goal", help="north star of docs/backlog/")
    new_parser.add_argument("--language", choices=LANGUAGES, help="language of the team (en, fr)")
    new_parser.add_argument(
        "--agents",
        type=lambda names: names.split(","),
        metavar="AGENTS",
        help="agents to lay the instructions for: claude, codex, cursor, gemini, copilot, or none",
    )
    new_parser.add_argument("--prod-url", help="health probe of production (status line)")
    new_parser.add_argument(
        "--no-github",
        action="store_true",
        help="do not create the GitHub repo (created by default)",
    )
    new_parser.add_argument("--no-install", action="store_true", help="install nothing")
    new_parser.add_argument("--template", help="template source (path or git URL)")
    new_parser.add_argument(
        "--tailored",
        action="store_true",
        help="every question: your profile, the project, its risks, ion-repo's settings",
    )
    new_parser.add_argument(
        "--defaults",
        action="store_true",
        help="take the default for every unanswered question (including pieces)",
    )
    new_parser.add_argument(
        "--data",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="answer a question without asking (key=value or <tool>.<question>=value)",
    )


def _add_ci_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    ci_parser = commands.add_parser("ci", help="replay a commit's CI on this machine")
    ci_parser.add_argument(
        "revision", nargs="?", default="HEAD", help="commit (default: HEAD), or 'status'"
    )
    ci_parser.add_argument(
        "--skip", action="append", default=[], metavar="JOB", help="job of ci.yml to leave out"
    )
    ci_parser.add_argument("--no-push", action="store_true", help="keep the note local")
    ci_parser.add_argument("--keep", action="store_true", help="keep the commit's worktree")
    ci_parser.add_argument(
        "--cold", action="store_true", help="ignore the tool caches kept between runs"
    )
    ci_parser.add_argument("--status", action="store_true", help="verdict only, no replay")
    ci_parser.add_argument(
        "--fix",
        action="store_true",
        help="red: Claude Code fixes it on a new branch, after you typed ok three times",
    )
    ci_parser.add_argument(
        "--attempts", type=int, metavar="N", help="--fix: at most N attempts (default: 3)"
    )
    ci_parser.add_argument(
        "--budget", type=float, metavar="USD", help="--fix: at most this many dollars (default: 2)"
    )


def _add_dev_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    dev_parser = commands.add_parser("dev", help="run the project locally")
    dev_parser.add_argument(
        "action",
        nargs="?",
        choices=["status", "logs", "stop"],
        help="what runs in the background: its state, its output, or stop it",
    )
    dev_parser.add_argument("service", nargs="?", help="logs: this process only")
    dev_parser.add_argument(
        "--foreground", action="store_true", help="in this terminal, until Ctrl+C"
    )
    dev_parser.add_argument(
        "--only", type=lambda names: names.split(","), help="these processes only (django,nuxt)"
    )
    dev_parser.add_argument("-f", "--follow", action="store_true", help="logs: keep following")
    dev_parser.add_argument(
        "--containers", action="store_true", help="the whole stack in podman or docker"
    )
    dev_parser.add_argument(
        "--all", action="store_true", help="status: every worktree of this repo"
    )
    dev_parser.add_argument(
        "--others", action="store_true", help="stop: every other worktree of this repo"
    )
    dev_parser.add_argument("--port", action="append", help="choose a port (PORT or SERVICE=PORT)")


def _check_dev_arguments(arguments: argparse.Namespace) -> None:
    if arguments.action != "logs" and (arguments.service or arguments.follow):
        raise KilnError("a service and --follow go with ion repo dev logs")
    if arguments.all and arguments.action != "status":
        raise KilnError("--all goes with ion repo dev status")
    if arguments.others and arguments.action != "stop":
        raise KilnError("--others goes with ion repo dev stop")
    starting = arguments.foreground or arguments.containers or arguments.only or arguments.port
    if arguments.action is not None and starting:
        options = "--foreground, --only, --port and --containers"
        raise KilnError(f"{options} start the project, not ion repo dev {arguments.action}")
    if arguments.containers and (arguments.only or arguments.port):
        raise KilnError("--containers runs the whole stack: no --only or --port")


def _add_update_command(commands: argparse._SubParsersAction[_KilnParser]) -> None:
    update_parser = commands.add_parser("update", help="update the template and dependencies")
    update_parser.add_argument("--no-template", action="store_true", help="keep the architecture")
    update_parser.add_argument("--no-deps", action="store_true", help="keep the dependencies")
    update_parser.add_argument("--major", action="store_true", help="major versions included")
    update_parser.add_argument(
        "--all", action="store_true", help="every ion-repo repo, merged straight away"
    )
    update_parser.add_argument(
        "--rehearse",
        action="store_true",
        help="play the update on a throwaway clone first, the repo left untouched",
    )
    update_parser.add_argument(
        "--prepare",
        action="store_true",
        help="with --all: prepare every repo on its branch, report, then merge clean ones on a yes",
    )
    update_parser.add_argument(
        "--yes",
        action="store_true",
        help="with --all --prepare: merge clean repos without asking",
    )
    update_parser.add_argument(
        "--verbose",
        action="store_true",
        help="with --all: every command's output shown, not one line per repo",
    )


def _new_project_request(arguments: argparse.Namespace) -> new.NewProjectRequest:
    from ion_repo import new

    directory = arguments.directory or Path(arguments.name or _ask_project_name())
    answers: dict[str, object] = {"name": arguments.name or directory.name}
    if arguments.title:
        answers["title"] = arguments.title
    if arguments.description:
        answers["description"] = arguments.description
    for key, value in (
        ("size", arguments.size),
        ("project_type", arguments.project_type),
        ("backend", arguments.backend),
        ("frontend", arguments.frontend),
    ):
        if value:
            answers[key] = value
    if arguments.backend == arguments.frontend == "none":
        # A repo without code is a Claude Code plugin: the only way the template takes it.
        answers["claude_plugin"] = True
        answers.setdefault("plugin_root", True)
    if arguments.podman:
        answers["podman"] = True
    if arguments.fleet:
        # A fleet is Astro without a backend: nothing left to ask about the stack.
        answers.update({"fleet": True, "frontend": "astro", "backend": "none"})
        answers.setdefault("project_type", "site")
    if arguments.vps:
        answers.update(deploy="vps", vps_host=arguments.vps)
    if arguments.goal:
        answers["north_star"] = arguments.goal
    if arguments.language:
        answers["language"] = arguments.language
    if arguments.prod_url:
        answers["prod_health_url"] = arguments.prod_url
    if arguments.owner:
        answers["owner"] = arguments.owner
    if arguments.team:
        answers["team"] = [login.strip() for login in arguments.team.split(",")]
    piece_answers: dict[str, dict[str, object]] = {}
    if arguments.data:
        from ion_repo import renames, settings

        template_data, piece_data = settings.split_assignments(arguments.data)
        for item in template_data:
            key, separator, raw_value = item.partition("=")
            if not separator or not key:
                raise KilnError(f'"{item}": expected key=value or <tool>.<question>=value')
            answers[renames.ANSWER_KEYS.get(key, key)] = settings._scalar(raw_value)
        if piece_data:
            piece_answers = settings.parse_piece_assignments(piece_data)
    _answer_agents(answers, arguments)
    from ion_repo import interview

    plan = interview.interview(answers, tailored=arguments.tailored, defaults=arguments.defaults)
    return new.NewProjectRequest(
        destination=directory,
        answers=plan.answers,
        template=arguments.template,
        should_install=not arguments.no_install,
        should_publish=not arguments.no_github,
        defaults=arguments.defaults,
        piece_answers=piece_answers,
        context=plan.context,
        is_open_source=plan.is_open_source,
    )


def _answer_agents(answers: dict[str, object], arguments: argparse.Namespace) -> None:
    """The agents of the new repo: said here, otherwise the machine's (asked the first time).
    Claude Code alone, the template's default, is left unsaid."""
    from ion_repo import interview
    from ion_repo.agents import CLAUDE_ALONE, agents_in, ensure_agents, parse_agents

    if arguments.agents is not None:
        agents = parse_agents(arguments.agents)
    elif "agents" in answers:  # --data agents=[codex]
        agents = agents_in(answers)
    else:
        config = load_config()
        # Options that say all ask nothing, in a terminal too (`interview`).
        is_silent = arguments.defaults or (interview.says_all(answers) and not arguments.tailored)
        chosen = (config if is_silent else ensure_agents(config)).agents
        agents = CLAUDE_ALONE if chosen is None else chosen
    answers.pop("agents", None)
    if agents != CLAUDE_ALONE:
        answers["agents"] = list(agents)


def _adopts_instead(arguments: argparse.Namespace) -> bool:
    """A folder that already holds code: `ion repo adopt` offered, in a terminal, before any
    question. Elsewhere `ion repo new` refuses the folder, as it always did."""
    directory: Path | None = arguments.directory
    if directory is None or arguments.defaults or not sys.stdin.isatty():
        return False
    if not directory.is_dir() or not any(directory.iterdir()):
        return False
    if not (directory / ".git").exists():
        raise KilnError(
            f"{directory} already holds files: commit them in a git repo, then ion repo adopt there"
        )
    from ion_repo import adopt
    from ion_repo.prompting import Prompter

    question = f"{directory} already holds code. Bring it to ion-repo's level (ion repo adopt)?"
    if not Prompter().confirm(question, default=True):
        raise KilnError(f"{directory} already exists and is not empty")
    size = arguments.size or adopt.DEFAULT_SIZE
    adopt.adopt_project(directory.resolve(), size=size, template=arguments.template)
    return True


def _ask_project_name() -> str:
    """`ion repo new` without a folder: the name is asked, the project lands in the current
    folder."""
    if not sys.stdin.isatty():
        raise KilnError("ion repo new <folder>: the project folder is required outside a terminal")
    while True:
        name = input("Project name (lowercase, digits, dashes): ").strip()
        if PROJECT_NAME.fullmatch(name):
            return name
        print("Lowercase letters, digits and dashes only, starting with a letter.")


BANNER_ACTIONS = {
    "new": "new project",
    "adopt": "adoption",
    "install": "install",
    "update": "update",
    "status": "state of the repos",
    "doctor": "diagnosis",
}


def dispatch(arguments: argparse.Namespace) -> list[str]:
    """Runs the command; each module is imported on demand (copier, pulled by `new` and
    `update`, costs 0.4 s on its own, which `status`, `doctor` or `--version` need not pay).
    Returns the next steps to show after the recap, if any."""
    if arguments.command == "completion":
        print(generate_completion(arguments.shell))
        return []
    _show_banner(arguments)
    if arguments.command == "new":
        from ion_repo import new

        if _adopts_instead(arguments):
            return []
        request = _new_project_request(arguments)
        return new.next_steps(request, new.create_project(request))
    if arguments.command == "doctor":
        from ion_repo import doctor

        doctor.run_doctor(Path.cwd(), fix=arguments.fix)
    elif arguments.command == "standard":
        from ion_score import cli as score_cli

        score_cli.run_grid(arguments, sys.stdout)
    elif arguments.command == "score":
        _dispatch_score(arguments)
    elif arguments.command == "fix":
        from ion_score import cli as score_cli

        score_cli.run_fix(arguments)
    elif arguments.command == "modernize":
        from ion_repo.modernize import commands as modernize_commands

        modernize_commands.dispatch(arguments)
    elif arguments.command == "bot":
        from ion_repo import bot

        bot.run_bot(
            arguments.path.resolve(),
            update=not arguments.no_update,
            body_path=arguments.body,
            workflows=not arguments.no_workflows,
        )
    elif arguments.command == "pause":
        from ion_repo import pause

        pause.pause(Path.cwd(), arguments.name, arguments.next)
    elif arguments.command == "worktree":
        _run_worktree(arguments)
    elif arguments.command == "cleanup":
        from ion_repo import cleanup

        cleanup.cleanup(
            Path.cwd(),
            dry_run=arguments.dry_run,
            undo=arguments.undo,
            as_json=arguments.json,
        )
    elif arguments.command == "open":
        from ion_repo import desktop

        desktop.open_target(arguments.target, browser=arguments.browser)
    elif arguments.command == "frame":
        from ion_repo import frame

        frame.frame(arguments.tool, arguments.skill, arguments.width)
    elif arguments.command == "eval-skills":
        from ion_repo import eval_skills

        eval_skills.eval_skills(
            Path.cwd(),
            arguments.skill,
            every=arguments.every,
            max_cost_usd=arguments.max_cost_usd,
            dry_run=arguments.dry_run,
        )
    elif arguments.command == "version":
        _dispatch_version(arguments, repo_root(Path.cwd()))
    elif arguments.command == "update" and arguments.prepare and not arguments.all:
        raise KilnError("--prepare goes with --all")
    elif (
        arguments.command == "update"
        and arguments.yes
        and not (arguments.all and arguments.prepare)
    ):
        raise KilnError("--yes goes with --all --prepare")
    elif arguments.command == "status" or (arguments.command == "update" and arguments.all):
        _dispatch_fleet(arguments)
    elif arguments.command == "install" and (arguments.machine or not _is_in_repo()):
        from ion_repo import install

        install.install_machine()
    elif arguments.command == "set" and (
        arguments.machine or not _is_in_repo() or _machine_keys_only(arguments.assignments)
    ):
        from ion_repo import machine

        machine.run_machine(arguments.assignments)
    elif arguments.command == "session" and arguments.tickets[0] == "move":
        from ion_repo import session_move

        session_move.run(Path.cwd(), arguments.tickets[1:], undo=arguments.undo)
    else:
        _dispatch_in_repo(arguments, _repo_root_or_hint())
    return []


def _dispatch_in_repo(arguments: argparse.Namespace, root: Path) -> None:
    """Commands that work in the current repo."""
    command = arguments.command
    if command == "adopt":
        from ion_repo import adopt
        from ion_repo.agents import ensure_agents

        if arguments.agents is None:
            ensure_agents(load_config())
        adopt.adopt_project(
            root,
            size=arguments.size or adopt.DEFAULT_SIZE,
            template=arguments.template,
            agents=arguments.agents,
        )
    elif command == "install":
        from ion_repo import install

        install.install_project(root)
    elif command == "publish":
        from ion_repo import new

        new.publish_project(root)
    elif command == "update" and arguments.rehearse:
        from ion_repo import rehearsal

        rehearsal.rehearse_project(
            root, should_update_deps=not arguments.no_deps, allow_major=arguments.major
        )
    elif command == "update":
        from ion_repo import update

        update.update_project(
            root,
            should_update_template=not arguments.no_template,
            should_update_deps=not arguments.no_deps,
            allow_major=arguments.major,
        )
    elif command == "dev":
        from ion_repo import dev

        _check_dev_arguments(arguments)
        dev.run_dev(
            root,
            arguments.action,
            in_containers=arguments.containers,
            foreground=arguments.foreground,
            only=arguments.only,
            follow=arguments.follow,
            service=arguments.service,
            all_worktrees=arguments.all,
            others=arguments.others,
            port=arguments.port,
        )
    elif command == "check":
        _dispatch_check(root, arguments)
    elif command == "test":
        from ion_repo import changed_tests

        changed_tests.run_tests(root, changed_only=arguments.changed)
    elif command == "preview":
        from ion_repo import sites

        sites.preview_site(root, arguments.site, as_json=arguments.json)
    elif command == "clones":
        from ion_repo import clones

        clones.clones(root, arguments.base, whole_repo=arguments.all)
    elif command == "ci":
        _dispatch_ci(root, arguments)
    elif command == "contract":
        from ion_repo import contract
        from ion_repo.stack import load_stack

        contract.generate_api_contract(root, load_stack(root))
    elif command == "waive":
        _dispatch_waive(root, arguments)
    elif command == "tickets":
        from ion_repo.dev.menu import is_interactive
        from ion_repo.tickets import migrate

        migrate(
            root,
            also=arguments.paths,
            assume_yes=arguments.yes,
            dry_run=arguments.dry_run,
            ask=input if is_interactive() else None,
        )
    elif command == "backlog":
        from ion_repo import backlog_map, done_archive

        if arguments.archive:
            moved = done_archive.archive(root, datetime.date.today())
            print(
                f"Moved to docs/backlog/done/: {', '.join(moved)}." if moved else "Nothing to move."
            )
        else:
            print("\n".join(backlog_map.draw(root, arguments.release)))
    elif command == "session":
        from ion_repo import session

        session.session(
            root,
            arguments.tickets,
            arguments.effort,
            arguments.note,
            subagent=arguments.subagent,
            agy=arguments.agy,
        )
    elif command == "token":
        from ion_repo import token

        token.run_token(
            root,
            arguments.service,
            to_command=arguments.to_command,
            generate_length=arguments.generate,
        )
    elif command == "set":
        from ion_repo import settings

        if arguments.assignments:
            settings.apply_settings(root, arguments.assignments)
        else:
            settings.show_settings(root)


def _machine_keys_only(assignments: list[str]) -> bool:
    from ion_repo import machine

    return machine.only_machine_keys(assignments)


def _is_in_repo() -> bool:
    try:
        repo_root(Path.cwd())
    except KilnError:
        return False
    return True


def _repo_root_or_hint() -> Path:
    """Root of the current repo; outside one, the error says where to go and what to run here."""
    try:
        return repo_root(Path.cwd())
    except KilnError:
        from ion_repo import fleet

        code_dir = load_config().code_dir
        names = (
            [str(repo.root.relative_to(code_dir)) for repo in fleet.find_repos(code_dir)]
            if code_dir.is_dir()
            else []
        )
        repos_line = f" ion-repo repos in {code_dir}: {', '.join(names)}." if names else ""
        raise KilnError(
            f"{Path.cwd()} is not in a repo: go into one first (cd <repo>).{repos_line} "
            "From here: ion repo status, ion repo update --all, ion repo set (this machine's "
            "settings), "
            "ion repo install (ion-repo for this machine), ion repo new."
        ) from None


def _show_banner(arguments: argparse.Namespace) -> None:
    """Banner of the long commands; the fleet's repos are in the code folder."""
    action = BANNER_ACTIONS.get(arguments.command)
    # A JSON report is read by a program: nothing but it on standard output.
    if action is None or (arguments.command == "check" and arguments.json):
        return
    if (
        arguments.command in ("new", "status", "doctor")
        or getattr(arguments, "all", False)
        or (arguments.command == "install" and (arguments.machine or not _is_in_repo()))
    ):
        banner.show_banner(action if arguments.command != "update" else "update of the repos")
        return
    banner.show_banner(action, _repo_root_or_hint())


def _dispatch_check(root: Path, arguments: argparse.Namespace) -> None:
    from ion_repo import check, sites

    if arguments.json and not arguments.site:
        raise KilnError("--json goes with --site")
    if arguments.site is None:
        check.check_project(root, arguments.tests, arguments.all)
        return
    if arguments.tests or arguments.all:
        raise KilnError("--site checks one site: no --tests, no --all")
    sites.check_site(root, arguments.site, as_json=arguments.json)


def _dispatch_ci(root: Path, arguments: argparse.Namespace) -> None:
    from ion_repo import ci

    if arguments.fix:
        _dispatch_ci_fix(root, arguments)
        return
    if arguments.attempts is not None or arguments.budget is not None:
        raise KilnError("--attempts and --budget go with --fix")
    if arguments.status:
        if not ci.show_verdict(root, arguments.revision):
            sys.exit(EXIT_FAILURE)
        return
    if arguments.revision == "status":
        if not ci.show_running_status(root):
            sys.exit(EXIT_FAILURE)
        return
    skipped_jobs = frozenset(arguments.skip)
    ci.require_known_jobs(root, skipped_jobs)
    verdict = ci.run_local_ci(
        root,
        arguments.revision,
        skipped_jobs,
        should_push=not arguments.no_push,
        should_keep=arguments.keep,
        is_cold=arguments.cold,
    )
    print("\n" + verdict.render(), end="")
    if not verdict.is_success:
        sys.exit(EXIT_FAILURE)


def _dispatch_ci_fix(root: Path, arguments: argparse.Namespace) -> None:
    from ion_repo import ci
    from ion_repo.ci import fix

    if arguments.status or arguments.revision == "status" or arguments.keep:
        raise KilnError("--fix replays the CI: no status, no --keep")
    skipped_jobs = frozenset(arguments.skip)
    ci.require_known_jobs(root, skipped_jobs)
    bounds = fix.Attempts(
        fix.DEFAULT_ATTEMPTS if arguments.attempts is None else arguments.attempts,
        fix.DEFAULT_BUDGET_USD if arguments.budget is None else arguments.budget,
        skipped_jobs,
        arguments.cold,
    )
    if not fix.fix_ci(root, arguments.revision, bounds, should_push=not arguments.no_push):
        sys.exit(EXIT_FAILURE)


def _dispatch_waive(root: Path, arguments: argparse.Namespace) -> None:
    from ion_repo import waive

    if arguments.target is None:
        waive.show_waivers(root)
        return
    waive.waive(
        root,
        waive.WaiveRequest(
            target=arguments.target,
            reason=arguments.reason,
            paths=tuple(arguments.paths),
            renew=arguments.renew,
            permanent=arguments.permanent,
            upstream=arguments.upstream,
        ),
    )


def _dispatch_fleet(arguments: argparse.Namespace) -> None:
    from ion_repo import fleet, fleet_releases
    from ion_repo.dev.menu import is_interactive

    code_dir = load_config().code_dir
    fleet.require_code_dir(code_dir)
    if arguments.command == "status":
        if arguments.releases:
            fleet_releases.show_releases(code_dir)
        else:
            fleet.show_status(code_dir)
    else:
        if arguments.rehearse and arguments.prepare:
            raise KilnError("--rehearse and --prepare do not go together")
        fleet.update_all(
            code_dir,
            allow_major=arguments.major,
            rehearse=arguments.rehearse,
            prepare=arguments.prepare,
            assume_yes=arguments.yes,
            verbose=arguments.verbose,
            ask=input if is_interactive() else None,
        )


def show_home(parser: argparse.ArgumentParser) -> None:
    roles = {"update --all": FLEET_UPDATE_ROLE}
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            roles |= {choice.dest: choice.help or "" for choice in action._choices_actions}
    banner.show_home(
        [
            (title, [(name, roles[name][:1].upper() + roles[name][1:]) for name in names])
            for title, names in COMMAND_GROUPS
        ],
        EXAMPLES,
    )


def _strip_plain(arguments: Sequence[str]) -> tuple[list[str], bool]:
    """Extracts `--plain` anywhere before `--` so it works before or after a subcommand."""
    cleaned: list[str] = []
    plain = False
    after_separator = False
    for arg in arguments:
        if arg == "--":
            after_separator = True
        if not after_separator and arg == "--plain":
            plain = True
            continue
        cleaned.append(arg)
    return cleaned, plain


@contextmanager
def _plain_mode(enabled: bool) -> Iterator[None]:
    if not enabled:
        yield
        return
    had_no_color = "NO_COLOR" in os.environ
    previous = os.environ.get("NO_COLOR")
    os.environ["NO_COLOR"] = "1"
    try:
        yield
    finally:
        if had_no_color and previous is not None:
            os.environ["NO_COLOR"] = previous
        elif not had_no_color:
            os.environ.pop("NO_COLOR", None)


def main() -> None:
    raw_args, plain = _strip_plain(sys.argv[1:])
    with _plain_mode(plain):
        try:
            parser = build_parser()
            if raw_args in HELP_FLAGS:
                show_home(parser)
                return
            arguments = parser.parse_args(modernize(raw_args))
            if not _is_report(arguments):
                telemetry.ensure_telemetry(load_config())
            started = time.monotonic()
            try:
                with telemetry.recorded(arguments.command):
                    steps = dispatch(arguments)
            except KilnError:
                _recap(arguments, started, succeeded=False)
                raise
            _recap(arguments, started, succeeded=True)
            if steps:
                ui.panel("Next steps", steps)
            if not _is_report(arguments):
                tool_update.offer(arguments.command)
                repo_update.offer(arguments.command)
        except KilnError as error:
            if ui.is_styled(sys.stderr):
                ui.error(str(error))
            else:
                ui.write_line(f"ion-repo: {error}", sys.stderr)
            sys.exit(EXIT_FAILURE)
        except KeyboardInterrupt:
            # Ctrl-C: the cleanups already ran on the way out (copies, containers), no traceback.
            print()
            ui.note("Interrupted.")
            sys.exit(EXIT_INTERRUPTED)


def _is_report(arguments: argparse.Namespace) -> bool:
    """A JSON answer read by a program: nothing else on standard output."""
    # `fix` has `--json` only from the ion-score that brings it: absent, not asked.
    reporting = ("check", "preview", "fix", "score")
    return arguments.command in reporting and getattr(arguments, "json", False)


def _recap(arguments: argparse.Namespace, started: float, *, succeeded: bool) -> None:
    """Recap of the commands with steps; `dev` runs until stopped, `ci` has its verdict."""
    if arguments.command not in NO_RECAP_COMMANDS and not _is_report(arguments):
        ui.recap(arguments.command, started, succeeded=succeeded)
