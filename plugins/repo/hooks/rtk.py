#!/usr/bin/env python3
"""PreToolUse (Bash): routes the command through rtk, which condenses its output (tests, lint,
git, builds) before it enters the context.

Without rtk in the PATH, the hook does nothing. The rewrite comes from `rtk hook claude`, minus
its permission decision (`allow`): the rewritten command goes through the usual permissions,
like the original. A repo opts out with `git config ion-repo.rtk false` (`kiln.rtk false` before
ion-repo 0.4.15, `rtk.desactive true` before kiln 0.4).

Claude Code only. Codex applies a rewrite only along with `allow`, and its rules then read the
rewritten command: one that forbids `git log` lets `rtk git log` through (measured on 0.177.4).
The hook says nothing there, nor in agy.

In a worktree of `.claude/worktrees/`, git commands stay as typed: Claude Code's worktree
isolation refuses any git it cannot read as targeting the worktree, and `rtk git …` is one.

In auto mode, and in plan mode which can use its classifier, commands stay as typed too: the
server-side classifier reviews a call before the hooks run, so a rewritten input gets no
verdict and nothing runs, along with the other calls of the same answer.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import agent_io

raw = sys.stdin.read()
payload = json.loads(raw)
cwd = payload.get("cwd") or "."

if (
    agent_io.agent_of(payload) != agent_io.CLAUDE
    or payload.get("permission_mode") in ("auto", "plan")
    or not shutil.which("rtk")
):
    sys.exit(0)


def git_flag(key: str) -> str:
    return subprocess.run(
        ["git", "-C", cwd, "config", "--get", "--type=bool", key],
        capture_output=True,
        text=True,
    ).stdout.strip()


# `kiln.rtk` before ion-repo 0.4.15, `rtk.desactive` before kiln 0.4.
if (
    "false" in (git_flag("ion-repo.rtk"), git_flag("kiln.rtk"))
    or git_flag("rtk.desactive") == "true"
):
    sys.exit(0)

rewrite = subprocess.run(["rtk", "hook", "claude"], input=raw, capture_output=True, text=True)
try:
    output = json.loads(rewrite.stdout)
except json.JSONDecodeError:
    sys.exit(0)
specific = output.get("hookSpecificOutput") or {}
if "updatedInput" not in specific:
    sys.exit(0)
RTK_GIT = re.compile(r"\brtk\s+git\b")
in_claude_worktree = "/.claude/worktrees/" in Path(cwd).resolve().as_posix() + "/"
if in_claude_worktree and RTK_GIT.search(str(specific["updatedInput"].get("command", ""))):
    sys.exit(0)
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
