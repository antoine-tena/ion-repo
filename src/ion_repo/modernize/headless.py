"""One headless Claude Code session on one roadmap item: its prompt, its permissions, its cost."""

import json
import os
import signal
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ion_score.score import Finding

from ion_repo.modernize import log
from ion_repo.shell import KilnError

DEFAULT_MODEL = "sonnet"
MODELS = ("sonnet", "opus")
PATTERN_MARK = "PATTERN:"
# The only tools there are: no subagent (never a fleet), no web.
TOOLS = "Bash,Read,Edit,Write,Glob,Grep"
# What the session may run without asking; anything else is refused, nobody being there to say
# yes. No file tool: in the worktree reading is free and `acceptEdits` lets it edit, while a bare
# `Edit` or `Read` here would open every file of the machine.
ALLOWED_TOOLS = (
    "Bash(ion repo standard:*)", "Bash(ion repo score:*)", "Bash(ion repo check:*)",
    "Bash(git status:*)", "Bash(git diff:*)", "Bash(git log:*)", "Bash(git show:*)",
    "Bash(git add:*)", "Bash(git commit:*)", "Bash(git mv:*)", "Bash(git rm:*)",
    "Bash(uv run pytest:*)", "Bash(uv run ruff:*)", "Bash(uv run mypy:*)",
    "Bash(pnpm test:*)", "Bash(pnpm lint:*)", "Bash(pnpm typecheck:*)",
)  # fmt: skip
# Refused even where the project's settings would allow them.
FORBIDDEN_TOOLS = (
    "Bash(git push:*)", "Bash(git merge:*)", "Bash(git switch:*)", "Bash(git checkout:*)",
    "Bash(git reset:*)", "Bash(git commit --no-verify:*)", "Bash(git commit -n:*)",
    "Bash(git add -f:*)", "Bash(git add --force:*)", "Bash(gh:*)", "Bash(ion repo waive:*)",
    # Issues are public writes: never without a person (`ion repo score` is otherwise allowed).
    "Bash(ion repo score *--write-issues*)", "Bash(glab:*)",
)  # fmt: skip


@dataclass(frozen=True)
class Session:
    """What a headless session answered and cost."""

    text: str
    tokens: int = 0


def build_prompt(item: Finding, branch: str, base: str, patterns: tuple[str, ...]) -> str:
    """All a headless session needs on one item: it cannot ask."""
    places = "\n".join(f"- {place}" for place in item.locations) or "- (ion repo score --rule)"
    detail = f"\nDetail: {item.detail}" if item.detail else ""
    known = (
        "\nWays this rule was closed before; if yours is one of them, reuse its words: "
        + "; ".join(f'"{pattern}"' for pattern in patterns)
        if patterns
        else ""
    )
    confirm_note = (
        "\nThese places are candidates, the detector is approximate: change only the real ones. "
        "Never dismiss one with a waiver, that needs the user's yes; say which are false "
        "positives and why instead."
        if item.confirm
        else ""
    )
    return (
        f"You work unattended on the branch `{branch}` (from `{base}`), in its own worktree.\n"
        f"Close one gap of the Ion standard: `{item.rule}`, {item.title}.\n"
        f"Why: {item.why}{detail}\nPlaces:\n{places}{confirm_note}\n\n"
        f"1. Read `ion repo standard {item.rule}`, then only these places, what they call or "
        "import, and their tests.\n"
        "2. Code with no test that runs it: first a test pinning what it does today, committed "
        "alone.\n"
        "3. Make the smallest change that closes the gap, keep to these places and their tests. "
        "A product decision (behaviour a user sees, data, an API, a name): change nothing, say "
        "what is to decide.\n"
        f"4. `ion repo score --rule {item.rule}` and `ion repo check --tests` must pass.\n"
        f"5. Commit on `{branch}` (`refactor:` or `fix:`, `{item.rule}` in the body). Leave "
        "nothing uncommitted. Never push, merge, switch branch or edit waivers.toml.\n"
        f"End your answer with one line `{PATTERN_MARK} <the technique in a few words, no path "
        f"nor name of this project>`.{known}"
    )


def claude_command(prompt: str, model: str) -> list[str]:
    return [
        "claude", "-p", prompt,
        "--model", model,
        "--output-format", "json",
        "--permission-mode", "acceptEdits",
        # The person's settings are left out: their allow rules would widen the list below.
        "--setting-sources", "project",
        "--strict-mcp-config",
        "--tools", TOOLS,
        "--allowedTools", ",".join(ALLOWED_TOOLS),
        "--disallowedTools", ",".join(FORBIDDEN_TOOLS),
    ]  # fmt: skip


def launch_claude(tree: Path, prompt: str, *, model: str, timeout_s: int) -> Session:
    """One headless session, its whole process group stopped with it (tests or servers it
    started). Output goes to files: a child left behind cannot keep a pipe open and hang us."""
    with tempfile.TemporaryFile("w+") as out, tempfile.TemporaryFile("w+") as err:
        process = subprocess.Popen(
            claude_command(prompt, model),
            cwd=tree,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            text=True,
            start_new_session=True,
        )
        try:
            code = process.wait(timeout=timeout_s)
        finally:
            _stop_group(process)
        out.seek(0)
        err.seek(0)
        return read_session(code, out.read(), err.read())


def _stop_group(process: subprocess.Popen[str]) -> None:
    for signum in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, signum)
            process.wait(timeout=10)
        except ProcessLookupError:
            return
        except subprocess.TimeoutExpired:
            continue


def read_session(code: int, output: str, errors: str) -> Session:
    """The JSON result of `claude -p --output-format json`; raises when the session failed."""
    try:
        data = json.loads(output)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        data = {"result": output}
    text = str(data.get("result") or "")
    if code != 0 or data.get("is_error"):
        said = text.strip() or errors.strip() or f"exit code {code}"
        raise KilnError(f"claude: {said.splitlines()[-1][:300]}")
    return Session(text, log.tokens_of(data.get("usage")))


def pattern_of(text: str) -> str:
    """The `PATTERN:` line of an answer, "" when missing or not fit to be logged."""
    for line in reversed(text.splitlines()):
        if line.strip().startswith(PATTERN_MARK):
            try:
                return log.clean_pattern(line.strip().removeprefix(PATTERN_MARK))
            except KilnError:
                return ""
    return ""
