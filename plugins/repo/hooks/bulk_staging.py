"""Whether a `git add` or `git commit` stages files nobody named: `git add -A`, `--all`, `.`,
`git commit -a`, `--all`. "Commit only the task's files", made mechanical by branch_guard.py.
"""

import re
import shlex

REDIRECTION = re.compile(r"\d*(?:&>|[<>])")
# Options of `git commit` whose value may be the next word, which is then not an option.
COMMIT_VALUES = {
    "--message",
    "--file",
    "--reuse-message",
    "--reedit-message",
    "--template",
    "--author",
    "--date",
    "--trailer",
    "--fixup",
    "--squash",
    "--cleanup",
    "--pathspec-from-file",
}
# Short ones take the rest of their group as value; these also the next word when nothing is left,
SHORT_SEPARATE = "mFCct"
# these only an attached one (`-uall`).
SHORT_ATTACHED = "uS"


def words(args: str) -> list[str]:
    """The arguments of a subcommand, unquoted, without its redirections."""
    try:
        tokens = shlex.split(args)
    except ValueError:
        return []
    kept: list[str] = []
    skip = False
    for token in tokens:
        if skip:
            skip = False
        elif match := REDIRECTION.match(token):
            skip = match.end() == len(token)
        elif token := token.rstrip(")"):
            kept.append(token)
    return kept


def adds_in_bulk(args: list[str]) -> bool:
    """`-p`, `-i` and `-n` pick or only show; `-A` beside a path stages that path alone."""
    options: list[str] = []
    paths: list[str] = []
    for index, arg in enumerate(args):
        if arg == "--":
            paths += args[index + 1 :]
            break
        (options if arg.startswith("-") else paths).append(arg)
    short = "".join(o[1:] for o in options if not o.startswith("--"))
    if set("pin") & set(short) or {"--patch", "--interactive", "--dry-run"} & set(options):
        return False
    if "-u" in options or "--update" in options:
        return False
    if any(path in (".", "./") for path in paths):
        return True
    return ("A" in short or "--all" in options) and not paths


def commits_in_bulk(args: list[str]) -> bool:
    rest = iter(args)
    for arg in rest:
        if arg == "--":
            break
        if arg == "--all":
            return True
        if arg in COMMIT_VALUES:
            next(rest, None)
        elif arg.startswith("-") and not arg.startswith("--"):
            for position, flag in enumerate(arg[1:], 2):
                if flag == "a":
                    return True
                if flag in SHORT_SEPARATE + SHORT_ATTACHED:
                    if flag in SHORT_SEPARATE and position == len(arg):
                        next(rest, None)
                    break
    return False


def stages_in_bulk(verb: str, args: str) -> bool:
    judge = {"add": adds_in_bulk, "commit": commits_in_bulk}.get(verb)
    return bool(judge) and judge(words(args))
