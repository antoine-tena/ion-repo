"""Opt-in anonymous command telemetry for ion-repo (PostHog Cloud EU).

Asked once (at install or the first interactive command), defaulting to "no", and only once there is
a project to send to (`DEFAULT_API_KEY`). Never sends when
`ION_REPO_NO_TELEMETRY=1` or `CI=true` is set, or when `telemetry` is not `"on"` in
`~/.config/ion-repo/config.toml`. Sends only: ion-repo's version, command name, outcome, duration
in milliseconds, OS family, and stack (`backend+frontend`) — never a path, repo name, file content,
or user identity (each event carries a fresh random UUID).
"""

import contextlib
import json
import os
import platform
import sys
import time
import urllib.request
import uuid
from collections.abc import Iterator, Mapping
from dataclasses import replace
from pathlib import Path

from ion_score import ui

from ion_repo.config import (
    TELEMETRY_CHOICES,
    TELEMETRY_OFF,
    TELEMETRY_ON,
    UserConfig,
    config_path,
    detect_system,
    load_config,
    save_config,
)
from ion_repo.shell import KilnError, repo_root
from ion_repo.stack import load_stack
from ion_repo.versions import installed_version

DEFAULT_ENDPOINT = "https://eu.i.posthog.com/capture/"
# The write-only key of the PostHog EU project. Empty: the project does not exist yet, so nothing
# is asked and nothing can be sent. Before a key goes here, the project discards client IPs.
DEFAULT_API_KEY = ""

NO_TELEMETRY_ENV = "ION_REPO_NO_TELEMETRY"
CI_ENV = "CI"
ENDPOINT_ENV = "ION_REPO_TELEMETRY_ENDPOINT"
API_KEY_ENV = "ION_REPO_TELEMETRY_KEY"

_TRUTHY = frozenset({"1", "true", "yes"})
_YES_ANSWERS = frozenset({"y", "yes", "on"})
SEND_TIMEOUT_SECONDS = 1.0


def is_disabled_by_env(env: Mapping[str, str] | None = None) -> bool:
    """True when `ION_REPO_NO_TELEMETRY=1` or `CI=true` (or truthy) forbids sending."""
    source = os.environ if env is None else env
    for name in (NO_TELEMETRY_ENV, CI_ENV):
        if source.get(name, "").strip().lower() in _TRUTHY:
            return True
    return False


def telemetry_endpoint(env: Mapping[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    return source.get(ENDPOINT_ENV, "").strip() or DEFAULT_ENDPOINT


def telemetry_api_key(env: Mapping[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    return source.get(API_KEY_ENV, "").strip() or DEFAULT_API_KEY


def has_terminal() -> bool:
    """A person reads the question: not a script, nor a command whose output is captured."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def ask_telemetry() -> str:
    """The question; anything but a yes is a no (`off`)."""
    prompt = (
        "Send anonymous command counts to help improve ion-repo "
        "(command, outcome, duration, OS, stack; no paths or names)? [y/N]: "
    )
    try:
        answer = input(prompt).strip().lower()
    except EOFError:
        return TELEMETRY_OFF
    return TELEMETRY_ON if answer in _YES_ANSWERS else TELEMETRY_OFF


def ensure_telemetry(config: UserConfig) -> UserConfig:
    """Ask once at install or first interactive command, then keep the answer in machine config."""
    if config.telemetry in TELEMETRY_CHOICES or is_disabled_by_env() or not telemetry_api_key():
        return config
    if not has_terminal():
        return config
    updated = replace(config, telemetry=ask_telemetry())
    save_config(updated)
    ui.note(
        f"Telemetry: {updated.telemetry} (saved in {config_path()}; ion repo set telemetry=on|off)."
    )
    return updated


def os_family(config: UserConfig | None = None) -> str:
    if config is not None and config.system:
        return config.system
    if platform.system() == "Windows":
        return "windows"
    return detect_system()


def current_stack(cwd: Path | None = None) -> str:
    """`backend+frontend` of the current repo, or `"none"` outside one. Never a path or name."""
    try:
        stack = load_stack(repo_root(cwd or Path.cwd()))
    except KilnError, OSError:
        return "none"
    return f"{stack.backend}+{stack.frontend}"


def build_event(
    command: str,
    *,
    outcome: str,
    duration_ms: int,
    config: UserConfig | None = None,
    stack: str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Build the PostHog `/capture/` payload with strictly non-identifying fields."""
    return {
        "api_key": telemetry_api_key(env),
        "event": "ion_repo_command",
        "distinct_id": str(uuid.uuid4()),
        "properties": {
            "version": installed_version().split()[0],
            "command": command,
            "outcome": outcome,
            "duration_ms": max(0, int(duration_ms)),
            "os": os_family(config),
            "stack": stack if stack is not None else current_stack(),
            # PostHog would otherwise add the place its caller's IP address suggests.
            "$geoip_disable": True,
        },
    }


def send_event(
    event: dict[str, object],
    *,
    endpoint: str | None = None,
    timeout: float = SEND_TIMEOUT_SECONDS,
) -> bool:
    """POST the event as JSON; silently returns False on missing key or any network error."""
    if not event.get("api_key"):
        return False
    target = endpoint or telemetry_endpoint()
    payload = json.dumps(event).encode("utf-8")
    request = urllib.request.Request(
        target,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return 200 <= int(getattr(response, "status", 200)) < 300
    except Exception:
        return False


def record_command(
    command: str,
    *,
    started: float,
    outcome: str,
    config: UserConfig | None = None,
) -> bool:
    """Record a finished command if telemetry is explicitly opted in and not disabled by env."""
    if is_disabled_by_env():
        return False
    current = load_config() if config is None else config
    if current.telemetry != TELEMETRY_ON:
        return False
    duration_ms = int((time.monotonic() - started) * 1000)
    event = build_event(command, outcome=outcome, duration_ms=duration_ms, config=current)
    return send_event(event)


@contextlib.contextmanager
def recorded(command: str) -> Iterator[None]:
    """Counts the command it runs, with how it ended; the settings are read after it, so that
    `ion repo set telemetry=off` is not itself sent."""
    started, outcome = time.monotonic(), "error"
    try:
        yield
        outcome = "ok"
    except KeyboardInterrupt:
        outcome = "interrupted"
        raise
    except SystemExit as stop:
        outcome = "error" if stop.code else "ok"
        raise
    finally:
        record_command(command, started=started, outcome=outcome)
