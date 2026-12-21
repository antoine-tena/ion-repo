#!/usr/bin/env python3
"""PreToolUse (Bash): branch/trailer guard and rtk command rewrite in one Python process.

Combines `branch_guard.py` (refusing `git commit` on protected/integration branches, a
`Claude-Session:` line, or a `Co-Authored-By: Claude` line when `ai_trailers=never`) and
`rtk.py` (routing Claude Code commands through `rtk`, except in auto/plan mode or for `git` in
`.claude/worktrees/`), reading git config once per directory.
"""

import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import agent_io

PROTECTED_BRANCHES = {"main", "master"}
INTEGRATION_BRANCHES = {"develop"}
ANSWERS_FILE = ".copier-answers.yml"
LIST_ITEM = re.compile(r"\s*-\s*(\S+)")

WORD = r"""(?:"[^"]*"|'[^']*'|[^\s"';()])+"""  # quoted or not: cd "a b", user.name="A B"
CREATE = {"switch": ("-c", "-C", "--create", "--force-create"), "checkout": ("-b", "-B")}
SESSION = r"claude-session:"
RTK_GIT = re.compile(r"\brtk\s+git\b")
CONFIG_PATTERN = r"^(ion-repo|kiln)\.(rtk|branch-guard)$|^(rtk|garde-branche)\.desactive$"


def read_git_flags(directory: str, cache: dict[str, dict[str, str]]) -> dict[str, str]:
    """Read all ion-repo/kiln hook boolean flags for `directory` in one git call."""
    key = os.path.realpath(directory)
    if key not in cache:
        out = subprocess.run(
            ["git", "-C", key, "config", "--type=bool", "--get-regexp", CONFIG_PATTERN],
            capture_output=True,
            text=True,
            timeout=5,
        ).stdout
        flags: dict[str, str] = {}
        for line in out.splitlines():
            name, _, value = line.partition(" ")
            if name:
                flags[name.lower()] = value.strip()
        cache[key] = flags
    return cache[key]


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


def trailers_choice() -> str:
    """The machine's `ai_trailers` (ion-repo's `config.toml`), `disclose` by default."""
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    path = base / "ion-repo/config.toml"
    if not path.exists():
        path = base / "kiln/config.toml"  # its place before ion-repo 0.4.14
    with contextlib.suppress(OSError, ValueError, KeyError):
        return str(tomllib.loads(path.read_text())["ai_trailers"])
    return "disclose"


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


def check_branch_guard(call: agent_io.Call, flags_cache: dict[str, dict[str, str]]) -> None:
    """Refuse commits on protected branches or with forbidden AI trailers."""
    cmd, cwd = call.command, call.cwd
    targets = []
    branches: dict[str, str | None] = {}
    subshells: list[str] = []  # the folder to come back to when each one closes
    pushed: list[str] = []  # the same for each pushd
    for part in re.split(r"&&|\|\||[;|\n]", cmd):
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
        elif m := re.match(rf"git((?:\s+-[cC]\s+{WORD})*)\s+(commit|switch|checkout)\b(.*)", part):
            c = re.findall(rf"-C\s+({WORD})", m.group(1))
            where = os.path.realpath(os.path.join(cwd, *map(unquoted, c)) if c else cwd)
            if m.group(2) == "commit":
                targets.append((where, branches.get(where)))
            else:
                branches[where] = switched_to(m.group(2), m.group(3).split())
        for _ in range(-opened):
            if subshells:
                cwd = subshells.pop()

    if not targets:
        return

    # The message is in the command (-m, heredoc) or in a file (-F, --file).
    signature = re.compile(
        SESSION if trailers_choice() != "never" else rf"co-authored-by:\s*claude|{SESSION}",
        re.I,
    )
    message = cmd
    for path in re.findall(r"(?:-F\s*|--file[=\s])(\S+)", cmd):
        with contextlib.suppress(OSError):
            message += Path(cwd, path.strip("'\"")).read_text()
    if signature.search(message):
        agent_io.refuse(
            call,
            "Commit refused: no Claude-Session: in a commit message, and no "
            "Co-Authored-By: Claude on this machine (ion repo set ai_trailers=never). Remove them.",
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
        flags = read_git_flags(target, flags_cache)
        is_disabled = (
            flags.get("ion-repo.branch-guard") == "false"
            or flags.get("kiln.branch-guard") == "false"  # before ion-repo 0.4.15
            or flags.get("garde-branche.desactive") == "true"
        )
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
        if is_protected and not is_disabled and not is_merging and not is_first:
            agent_io.refuse(
                call, f"Commit refused: never commit on {branch}. Create a branch (worktree) first."
            )


def rewrite_rtk(
    raw: str, payload: dict[str, Any], cwd: str, flags_cache: dict[str, dict[str, str]]
) -> None:
    """Route Claude Code Bash commands through `rtk`, except in auto/plan mode or worktrees."""
    if (
        agent_io.agent_of(payload) != agent_io.CLAUDE
        or payload.get("permission_mode") in ("auto", "plan")
        or not shutil.which("rtk")
    ):
        return

    flags = read_git_flags(cwd, flags_cache)
    # `kiln.rtk` before ion-repo 0.4.15, `rtk.desactive` before kiln 0.4.
    if (
        flags.get("ion-repo.rtk") == "false"
        or flags.get("kiln.rtk") == "false"
        or flags.get("rtk.desactive") == "true"
    ):
        return

    rewrite = subprocess.run(["rtk", "hook", "claude"], input=raw, capture_output=True, text=True)
    try:
        output = json.loads(rewrite.stdout)
    except json.JSONDecodeError:
        return
    specific = output.get("hookSpecificOutput") or {}
    if "updatedInput" not in specific:
        return
    in_claude_worktree = "/.claude/worktrees/" in Path(cwd).resolve().as_posix() + "/"
    if in_claude_worktree and RTK_GIT.search(str(specific["updatedInput"].get("command", ""))):
        return
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "updatedInput": specific["updatedInput"],
                }
            }
        )
    )


def main(*, guard: bool = True, rtk: bool = True) -> None:
    raw = sys.stdin.read()
    payload = json.loads(raw)
    flags_cache: dict[str, dict[str, str]] = {}
    call = agent_io.parse(payload)
    if guard:
        check_branch_guard(call, flags_cache)
    if rtk:
        rewrite_rtk(raw, payload, call.cwd, flags_cache)


if __name__ == "__main__":
    main()
