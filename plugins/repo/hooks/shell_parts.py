"""A shell command cut into its subcommands, for the hooks that read them: at `;`, `&`, `|` and
newlines, never inside quotes. Comments and heredoc bodies are dropped: they are text, not
commands. One character after the other, without a regex that could backtrack.
"""

import re

# `<<EOF`, `<<-'EOF'`, `<<"EOF"`: a delimiter starts with a letter, so `1<<2` is not one.
HEREDOC = re.compile(r"""<<(-?)[ \t]*\\?(["']?)([A-Za-z_][\w-]*)\2""")


def after_heredocs(cmd: str, start: int, pending: list[tuple[str, str]]) -> int:
    """Where the command resumes after the bodies of the pending heredocs, read from `start`."""
    for dash, delimiter in pending:
        while start < len(cmd):
            end = cmd.find("\n", start)
            end = len(cmd) if end < 0 else end
            line = cmd[start:end]
            start = end + 1
            if (line.lstrip("\t") if dash else line) == delimiter:
                break
    pending.clear()
    return start


def split(cmd: str) -> list[str]:
    parts: list[str] = []
    part: list[str] = []
    opened: list[str] = []  # `"` and `(` not closed yet: `$(…)` in quotes has quotes of its own
    pending: list[tuple[str, str]] = []  # heredocs whose body starts at the next newline
    i = 0
    while i < len(cmd):
        char = cmd[i]
        quoted = bool(opened) and opened[-1] == '"'
        taken = 1
        if char == "\\":
            taken = 2
            if cmd[i : i + 2] == "\\\n":  # the line goes on
                i += 2
                continue
        elif char == '"':
            if quoted:
                opened.pop()
            else:
                opened.append('"')
        elif cmd[i : i + 2] == "$(":
            opened.append("(")
            taken = 2
        elif not quoted:
            if char == "'":
                end = cmd.find("'", i + 1)
                taken = (len(cmd) if end < 0 else end + 1) - i
            elif char == "(":
                opened.append("(")
            elif char == ")" and opened:
                opened.pop()
            elif char == "#" and (i == 0 or cmd[i - 1] in " \t\n;&|("):
                end = cmd.find("\n", i)
                i = len(cmd) if end < 0 else end
                continue
            elif cmd[i : i + 3] == "<<<":
                taken = 3
            elif match := HEREDOC.match(cmd, i):
                pending.append((match.group(1), match.group(3)))
                taken = match.end() - i
            elif char in ";|\n" or (
                char == "&" and cmd[i - 1 : i] not in (">", "<") and cmd[i + 1 : i + 2] != ">"
            ):
                if '"' not in opened:
                    parts.append("".join(part))
                    part = []
                    i = after_heredocs(cmd, i + 1, pending) if char == "\n" else i + 1
                    continue
                if char == "\n" and pending:
                    part.append(char)
                    i = after_heredocs(cmd, i + 1, pending)
                    continue
        part.append(cmd[i : i + taken])
        i += taken
    parts.append("".join(part))
    return parts
