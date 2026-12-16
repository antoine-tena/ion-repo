"""Hidden token paste prompt, local secret generation, and piping to external tools."""

import getpass
import os
import re
import secrets
import shlex
import subprocess
import sys
from pathlib import Path

from ion_score import ui

from ion_repo.shell import KilnError, capture

_SERVICE_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]*")
_MAX_MASK_DOTS = 24
_COMMAND_PREFIXES = (
    "read ",
    "cd ",
    "printf ",
    "echo ",
    "secrets ",
    "export ",
    "chmod ",
    "unset ",
    "mkdir ",
    "rm ",
    "cat ",
    "gh ",
    "wrangler ",
    "ion ",
    "ion-repo ",
    "sudo ",
    "curl ",
)


def run_token(
    root: Path,
    service: str,
    *,
    to_command: str | None = None,
    generate_length: int | None = None,
) -> None:
    """Prompt for or generate a secret for `service`, saving it or piping it to `to_command`."""
    if not _SERVICE_NAME.fullmatch(service):
        raise KilnError(f"invalid service name: {service}")
    if generate_length is not None and generate_length < 1:
        raise KilnError("generated secret length must be at least 1.")

    secret = (
        _generate_secret(service, generate_length)
        if generate_length is not None
        else _prompt_secret(service)
    )

    should_save = to_command is None or generate_length is not None
    if should_save:
        _save_token(root, service, secret)

    if to_command is not None:
        command_name = _pipe_secret(to_command, secret)
        if should_save:
            ui.success(f"Token saved in .{service}/token and sent to {command_name}")
        else:
            ui.success(f"Token sent to {command_name}")
        return

    ui.success(f"Token saved in .{service}/token")


def _generate_secret(service: str, length: int) -> str:
    ui.step(f"Generate {service} secret")
    secret = secrets.token_urlsafe(length)[:length]
    ui.note(f"  Generated {len(secret)}-char secret (not shown).")
    return secret


def _prompt_secret(service: str) -> str:
    if not sys.stdin.isatty():
        raise KilnError(
            "stdin is not a terminal: run this command in your own terminal, "
            "not through Claude Code's !."
        )
    ui.step(f"{service} token")
    ui.note("  Hidden input; paste and press Enter.")
    try:
        raw = getpass.getpass("  > ")
    except EOFError:
        raise KilnError("empty paste: nothing saved.") from None

    stripped = raw.strip()
    if not stripped:
        raise KilnError("empty paste: nothing saved.")
    if raw != stripped:
        ui.note("  Trimmed surrounding whitespace.")
    if "\n" in stripped or "\r" in stripped:
        raise KilnError(
            "paste contains multiple lines (looks like a command block, not a token): "
            "nothing saved."
        )
    if _looks_like_command(stripped):
        raise KilnError("paste looks like a shell command, not a token: nothing saved.")

    mask = "•" * min(len(stripped), _MAX_MASK_DOTS)
    ui.write_line(
        f"  {ui.paint(mask, ui.STONE_LIGHT)} {ui.paint(f'({len(stripped)} chars)', dim=True)}"
    )
    return stripped


def _looks_like_command(value: str) -> bool:
    return value.startswith(_COMMAND_PREFIXES) or " && " in value


def _main_repo_and_common_dir(root: Path) -> tuple[Path, Path]:
    common = Path(capture(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], root))
    main_root = common.parent if common.name == ".git" else root
    return main_root, common


def _save_token(root: Path, service: str, secret: str) -> None:
    main_root, common_dir = _main_repo_and_common_dir(root)
    _ensure_git_excluded(common_dir, service)
    service_dir = main_root / f".{service}"
    service_dir.mkdir(parents=True, exist_ok=True)
    token_path = service_dir / "token"
    fd = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, secret.encode("utf-8"))
    finally:
        os.close(fd)
    os.chmod(token_path, 0o600)


def _ensure_git_excluded(common_dir: Path, service: str) -> None:
    exclude_file = common_dir / "info" / "exclude"
    if not exclude_file.parent.is_dir():
        return
    entry = f".{service}/"
    existing = exclude_file.read_text(encoding="utf-8") if exclude_file.is_file() else ""
    lines = existing.splitlines()
    if entry in lines or f".{service}" in lines:
        return
    prefix = "\n" if existing and not existing.endswith("\n") else ""
    exclude_file.write_text(f"{existing}{prefix}{entry}\n", encoding="utf-8")


def _pipe_secret(to_command: str, secret: str) -> str:
    try:
        args = shlex.split(to_command)
    except ValueError as error:
        raise KilnError(f"invalid --to command: {error}") from None
    if not args:
        raise KilnError("--to command cannot be empty.")
    try:
        result = subprocess.run(args, input=secret, text=True, check=False)
    except FileNotFoundError:
        raise KilnError(f"command not found: {args[0]}") from None
    if result.returncode != 0:
        raise KilnError(f"command failed (exit {result.returncode}): {args[0]}")
    return args[0]
