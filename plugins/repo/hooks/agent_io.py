"""What a hook receives from Claude Code, Codex or agy, read one way, and each answered in its
own format. Codex and agy run these scripts too, from the same `hooks.json`.

- Claude Code and Codex: `tool_name` and `tool_input` (Codex adds `turn_id`; its `apply_patch`
  carries the paths inside the patch). A refusal is exit 2 with the reason on stderr.
- agy: `toolCall.name` and `toolCall.args`. A refusal is read only on exit 0, as
  `{"decision": "deny"}`: any other exit lets the call through. Its JSON refuses unknown fields.
"""

import json
import os
import re
import sys
from typing import Any, NamedTuple, NoReturn

CLAUDE, CODEX, AGY = "claude", "codex", "agy"
PATCH_PATH = re.compile(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+?)\s*$", re.M)


class Call(NamedTuple):
    agent: str
    command: str  # of a shell call
    paths: list[str]  # files the call writes
    cwd: str
    result: str  # what agy's tool returned, after it ran
    session_id: str = ""
    transcript_path: str = ""
    agent_id: str = ""  # set inside a Claude Code subagent


def agent_of(payload: dict[str, Any]) -> str:
    if "toolCall" in payload or "hookEventName" in payload:
        return AGY
    return CODEX if "turn_id" in payload else CLAUDE


def parse(payload: dict[str, Any]) -> Call:
    agent = agent_of(payload)
    cwd = payload.get("cwd") or "."
    if agent == AGY:
        args = (payload.get("toolCall") or {}).get("args") or {}
        cwd = args.get("Cwd") or cwd
        path = args.get("Path") or args.get("TargetFile") or ""
        command = args.get("CommandLine") or ""
        return Call(agent, command, [path] if path else [], cwd, str(payload.get("result") or ""))
    tool_input = payload.get("tool_input") or {}
    command = tool_input.get("command") or ""
    if payload.get("tool_name") == "apply_patch":
        paths = [os.path.join(cwd, path) for path in PATCH_PATH.findall(command)]
    else:
        path = tool_input.get("file_path") or ""
        paths = [path] if path else []
    return Call(
        agent,
        command,
        paths,
        cwd,
        "",
        str(payload.get("session_id") or ""),
        str(payload.get("transcript_path") or ""),
        str(payload.get("agent_id") or ""),
    )


def read() -> Call:
    return parse(json.load(sys.stdin))


def refuse(call: Call, reason: str) -> NoReturn:
    """Before the tool runs: the call does not happen."""
    if call.agent == AGY:
        print(json.dumps({"decision": "deny", "reason": reason}, ensure_ascii=False))
        sys.exit(0)
    print(reason, file=sys.stderr)
    sys.exit(2)


def report(call: Call, text: str) -> NoReturn:
    """After the tool ran: `text` reaches the agent. agy only lets a hook rewrite the result."""
    if call.agent == AGY:
        answer = {"overwriteResult": f"{call.result}\n\n{text}".strip()}
        print(json.dumps(answer, ensure_ascii=False))
        sys.exit(0)
    print(text, file=sys.stderr)
    sys.exit(2)


def session_context(payload: dict[str, Any], text: str, title: str = "") -> str:
    """The answer of a SessionStart hook that adds `text` to the session, and names it `title`
    (Claude Code only)."""
    if agent_of(payload) == AGY:
        answer: dict[str, Any] = {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}
    else:
        hook_output = {"hookEventName": "SessionStart", "additionalContext": text}
        if title:
            hook_output["sessionTitle"] = title
        answer = {"hookSpecificOutput": hook_output}
    return json.dumps(answer, ensure_ascii=False)
