#!/usr/bin/env python3
"""PreToolUse (Bash): refuses bulk staging (bulk_staging.py), a `git commit` on a main branch
(main, master, and develop or the repo's `protected_branches` in its stead), a `Claude-Session:`
line (a link nobody else can open), and a `Co-Authored-By: Claude` line on a machine set to
`ion repo set ai_trailers=never`:
once pushed to the integration branch, it cannot be erased.

Two exceptions: the commit that creates the repo (no commit anywhere yet), the one `ion repo new`
makes on main; the commit that concludes a merge in progress (MERGE_HEAD present), for example
after resolving a conflict of `git merge --no-ff`.

A repo where commits go straight to the main branch opts out with
`git config ion-repo.branch-guard false` (`kiln.branch-guard false` before ion-repo 0.4.15,
`garde-branche.desactive true` before kiln 0.4).
"""

import contextlib
import os
import re
import subprocess
import tomllib
from pathlib import Path

import agent_io
import bulk_staging
import shell_parts

PROTECTED_BRANCHES = {"main", "master"}
INTEGRATION_BRANCHES = {"develop"}
ANSWERS_FILE = ".copier-answers.yml"
LIST_ITEM = re.compile(r"\s*-\s*(\S+)")


def answered_branches(directory: str) -> set[str] | None:
    """The repo's `protected_branches` (`ion repo set protected_branches=dev,…`), read without a
    YAML parser: a block list (`- dev`) or a flow one (`[dev, prerelease]`); None when unset."""
    root = subprocess.run(
        ["git", "-C", directory, "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        timeout=5,
    ).stdout.strip()
    try:
        lines = Path(root, ANSWERS_FILE).read_text().splitlines()
    except OSError:
        return None
    branches: set[str] = set()
    for index, line in enumerate(lines):
        key, _, inline = line.partition(":")
        if key != "protected_branches":
            continue
        if inline.strip():
            return {name.strip(" '\"") for name in inline.strip(" []").split(",") if name.strip()}
        for item in lines[index + 1 :]:
            match = LIST_ITEM.fullmatch(item)
            if not match:
                break
            branches.add(match.group(1).strip("'\""))
        return branches
    return None


def git_config(directory: str, key: str) -> str:
    return subprocess.run(
        ["git", "-C", directory, "config", "--get", key],
        capture_output=True,
        text=True,
        timeout=5,
    ).stdout.strip()


def trailers_choice() -> str:
    """The machine's `ai_trailers` (ion-repo's `config.toml`), `disclose` by default."""
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    path = base / "ion-repo/config.toml"
    if not path.exists():
        path = base / "kiln/config.toml"  # its place before ion-repo 0.4.14
    with contextlib.suppress(OSError, ValueError, KeyError):
        return str(tomllib.loads(path.read_text())["ai_trailers"])
    return "disclose"


call = agent_io.read()
cmd, cwd = call.command, call.cwd


def opted_out(directory: str) -> bool:
    return "false" in (
        git_config(directory, "ion-repo.branch-guard"),
        git_config(directory, "kiln.branch-guard"),  # before ion-repo 0.4.15
    ) or (git_config(directory, "garde-branche.desactive") == "true")


# Each subcommand (shell_parts.py: cut outside quotes and heredocs) is read in order: a `cd`
# changes the current directory until the subshell it is in closes (`pushd` until its `popd` too), a
# `git [-C dir] switch|checkout` changes the branch of its directory, a
# `git [-C dir] commit` at the head of a subcommand is checked in its directory, on the branch
# reached by then. The text "git commit" in an echo or a message does not count.
WORD = r"""(?:"[^"]*"|'[^']*'|[^\s"';()])+"""  # quoted or not: cd "a b", user.name="A B"
CREATE = {"switch": ("-c", "-C", "--create", "--force-create"), "checkout": ("-b", "-B")}


def switched_to(verb: str, args: list[str]) -> str | None:
    """The branch a `git switch|checkout` lands on, None when it cannot be told."""
    for i, arg in enumerate(args):
        for flag in CREATE[verb]:
            if arg == flag or (flag.startswith("--") and arg.startswith(flag + "=")):
                value = arg.partition("=")[2] or (args[i + 1] if i + 1 < len(args) else "")
                return value.strip("'\"") or None
            # bundled short flags: -qc feat, -cfeat
            if len(flag) == 2 and re.fullmatch(rf"-[a-zA-Z]*{flag[1]}\S*", arg):
                rest = arg[arg.index(flag[1]) + 1 :]
                return (rest or (args[i + 1] if i + 1 < len(args) else "")).strip("'\"") or None
    if verb == "switch":
        names = [a for a in args if not a.startswith("-")]
        if names and "--detach" not in args and "-d" not in args:
            return names[0].strip("'\"")
    return None


def unquoted(word: str) -> str:
    return re.sub(r"[\"']", "", word)


targets = []
bulk: list[str] = []  # the folders where a subcommand stages files nobody named
branches: dict[str, str | None] = {}
subshells: list[str] = []  # the folder to come back to when each one closes
pushed: list[str] = []  # the same for each pushd
for part in shell_parts.split(cmd):
    part = part.strip()
    bare = re.sub(r"'[^']*'|\"[^\"]*\"", "", part)
    opened = bare.count("(") - bare.count(")")
    subshells += [cwd] * opened
    part = re.sub(r"^(?:\w+=)?\$?\(", "", part).lstrip("( ")
    if m := re.match(rf"(cd|pushd)\s+(?:--\s+)?({WORD})", part):
        if m.group(1) == "pushd":
            pushed.append(cwd)
        cwd = os.path.join(cwd, os.path.expanduser(unquoted(m.group(2))))
    elif re.match(r"popd\b", part) and pushed:
        cwd = pushed.pop()
    elif m := re.match(
        rf"git((?:\s+-[cC]\s+{WORD})*)\s+(add|commit|switch|checkout)\b(?!-)(.*)", part, re.S
    ):
        c = re.findall(rf"-C\s+({WORD})", m.group(1))
        where = os.path.realpath(os.path.join(cwd, *map(unquoted, c)) if c else cwd)
        if bulk_staging.stages_in_bulk(m.group(2), m.group(3)):
            bulk.append(where)
        if m.group(2) == "commit":
            targets.append((where, branches.get(where)))
        elif m.group(2) != "add":
            branches[where] = switched_to(m.group(2), m.group(3).split())
    for _ in range(-opened):
        if subshells:
            cwd = subshells.pop()

# The message is in the command (-m, heredoc) or in a file (-F, --file).
SESSION = r"claude-session:"
SIGNATURE = re.compile(
    SESSION if trailers_choice() != "never" else rf"co-authored-by:\s*claude|{SESSION}", re.I
)
if targets:
    message = cmd
    for path in re.findall(r"(?:-F\s*|--file[=\s])(\S+)", cmd):
        with contextlib.suppress(OSError):
            message += Path(cwd, path.strip("'\"")).read_text()
    if SIGNATURE.search(message):
        agent_io.refuse(
            call,
            "Commit refused: no Claude-Session: in a commit message, and no "
            "Co-Authored-By: Claude on this machine (ion repo set ai_trailers=never). Remove them.",
        )

if any(not opted_out(where) for where in bulk if os.path.isdir(where)):
    agent_io.refuse(
        call,
        "Refused: no bulk staging (git add -A, --all or ., git commit -a or --all). "
        "Stage only the task's files and name the files: git add <path>…",
    )

for target, switched in targets:
    try:
        branch = (
            switched
            or subprocess.run(
                ["git", "-C", target, "branch", "--show-current"],
                capture_output=True,
                text=True,
                timeout=5,
            ).stdout.strip()
        )
    except Exception:
        continue
    is_merging = (
        subprocess.run(
            ["git", "-C", target, "rev-parse", "-q", "--verify", "MERGE_HEAD"],
            capture_output=True,
            timeout=5,
        ).returncode
        == 0
    )
    is_first = not subprocess.run(
        ["git", "-C", target, "rev-list", "-n", "1", "--all"],
        capture_output=True,
        text=True,
        timeout=5,
    ).stdout.strip()
    answered = answered_branches(target)
    integration = answered or INTEGRATION_BRANCHES
    is_protected = branch in PROTECTED_BRANCHES | integration
    if is_protected and not opted_out(target) and not is_merging and not is_first:
        agent_io.refuse(
            call, f"Commit refused: never commit on {branch}. Create a branch (worktree) first."
        )
