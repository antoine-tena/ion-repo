"""ion-repo's settings for this machine: `~/.config/ion-repo/config.toml`.

The system (Linux, WSL, macOS) is asked once, at the first install; the GitHub owner, the team
and the code directory give their defaults to `ion repo new` and `ion repo update --all`. Keys and
values written before kiln 0.4.0 (`canal = "interne"`, `statusline = "sobre"`) are still read, and
the file of before ion-repo 0.4.14 (`~/.config/kiln/config.toml`) moves to its new place at the
first read.
"""

import contextlib
import os
import platform
import sys
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from ion_repo import renames

CONFIG_DIR_VARIABLE = "XDG_CONFIG_HOME"
CONFIG_RELATIVE_PATH = Path("ion-repo") / "config.toml"
LEGACY_CONFIG_RELATIVE_PATH = Path("kiln") / "config.toml"  # before ion-repo 0.4.14
DEFAULT_CODE_DIR = Path.home() / "code"

SYSTEMS = ("linux", "wsl", "macos")
# Release channel: `public` (promoted releases), `beta` (candidates included) or `edge`
# (the tool runs ion-repo's `develop`, read live from the checkout of the code directory).
PUBLIC_CHANNEL, BETA_CHANNEL, EDGE_CHANNEL = "public", "beta", "edge"
CHANNELS = (PUBLIC_CHANNEL, BETA_CHANNEL, EDGE_CHANNEL)
# Written with the settings since `beta` means the candidates: without this key, a file's `beta` is
# the one of before ion-repo 0.4.18, today's `edge` (ion-repo#T-356).
CHANNEL_NAMES_KEY, CHANNEL_NAMES = "channel_names", 2
# Claude Code's status line: an ion-repo style, none, or the user's own (`custom`).
STATUSLINE_STYLES = ("plain", "band", "classic", "classic-band")
NO_STATUSLINE, CUSTOM_STATUSLINE = "none", "custom"
STATUSLINE_CHOICES = (*STATUSLINE_STYLES, NO_STATUSLINE, CUSTOM_STATUSLINE)
DEFAULT_STATUSLINE = "plain"
# Its colors: the Ion logo's, ion-repo's former stone and fire, the chat's (the person's and
# Claude's, after Claude Code's theme), one hue, or a palette the terminal world knows; each in a
# dark and a light version, after Claude Code's theme.
STATUSLINE_PALETTES = (
    "ion",
    "stone-fire",
    "chat",
    # One hue each, all well to urgent from the least to the most striking.
    "red",
    "orange",
    "yellow",
    "green",
    "teal",
    "blue",
    "violet",
    "pink",
    "solarized",
    "nord",
    "dracula",
    "gruvbox",
    "catppuccin",
    "tokyo-night",
    "forest",
    "mono",
    "one-dark",
    "monokai",
    "everforest",
    "kanagawa",
    "rose-pine",
    "github-dark",
    "ayu",
    "material",
    "slate",
    "zenburn",
)
DEFAULT_PALETTE = "ion"
# Whether Claude's commits and pull requests say Claude helped (`Co-Authored-By: Claude`):
# disclosed by default, as the AI policies of several large open-source projects ask.
DISCLOSE_TRAILERS, NO_TRAILERS = "disclose", "never"
TRAILER_CHOICES = (DISCLOSE_TRAILERS, NO_TRAILERS)
# The coding agents ion-repo lays instructions for (`agents.py`).
CLAUDE = "claude"
AGENTS = (CLAUDE, "codex", "cursor", "gemini", "copilot")
TELEMETRY_ON, TELEMETRY_OFF = "on", "off"
TELEMETRY_CHOICES = (TELEMETRY_ON, TELEMETRY_OFF)
# How often session start may ask again whether to update: the question is spaced, never the
# updates (ion-repo#T-45).
UPDATE_PACES = ("each", "daily", "weekly")
DEFAULT_UPDATE_PACE = "weekly"
SYSTEM_LABELS = {"linux": "Linux", "wsl": "Windows (WSL)", "macos": "macOS"}


@dataclass(frozen=True)
class UserConfig:
    system: str | None = None
    owner: str | None = None
    team: tuple[str, ...] = ()
    code_dir: Path = DEFAULT_CODE_DIR
    channel: str = PUBLIC_CHANNEL
    statusline: str | None = None  # None: not chosen yet (ion repo install sets it)
    statusline_palette: str | None = None  # None: not chosen yet (ion repo install asks)
    ai_trailers: str | None = None  # None: not chosen yet (ion repo install asks)
    # None: not chosen yet (ion repo install asks), Claude Code; empty: no agent
    agents: tuple[str, ...] | None = None
    telemetry: str | None = None  # None: not asked yet; "on" or "off" (opt-in)
    update_reminders: str | None = None  # None: weekly
    # Repos of the code folder `ion repo update --all` leaves as they are (a witness repo kept at an
    # old release on purpose), by their path in it.
    frozen_repos: tuple[str, ...] = ()
    # Reference repo measured read-only and after `ion repo fix` at `ion repo version cut`.
    reference_repo: Path | None = None
    # What `ion repo new` asks once per machine: the language of the person's repos, whether they
    # code, and what they know, box to level (`profile.py`; None: never asked, empty: declined).
    language: str | None = None
    developer: bool | None = None
    profile: tuple[tuple[str, str], ...] | None = None


def config_dir() -> Path:
    base_dir = os.environ.get(CONFIG_DIR_VARIABLE)
    return Path(base_dir) if base_dir else Path.home() / ".config"


def config_path() -> Path:
    return config_dir() / CONFIG_RELATIVE_PATH


def move_legacy_config() -> None:
    """The file of before ion-repo 0.4.14 moved to today's place, unless one is there already."""
    legacy, path = config_dir() / LEGACY_CONFIG_RELATIVE_PATH, config_path()
    if legacy.is_file() and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        legacy.replace(path)
        with contextlib.suppress(OSError):
            legacy.parent.rmdir()  # only when empty: the cache and state of kiln may still be there


def state_dir() -> Path:
    """ion-repo's state on this machine (`~/.local/state/ion-repo`), kiln's folder of before
    ion-repo 0.4.15 moved in at the first read, but for what is there already."""
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    current = base / "ion-repo"
    merge_dir(base / "kiln", current)
    return current


def merge_dir(legacy: Path, current: Path) -> None:
    if not legacy.is_dir() or legacy.is_symlink():
        return
    current.mkdir(parents=True, exist_ok=True)
    for entry in legacy.iterdir():
        target = current / entry.name
        if target.is_dir() and entry.is_dir():
            merge_dir(entry, target)
        elif not target.exists():
            with contextlib.suppress(OSError):
                entry.replace(target)
    with contextlib.suppress(OSError):
        legacy.rmdir()  # only when empty: a file of both places stays in the old one


def load_config() -> UserConfig:
    move_legacy_config()
    path = config_path()
    if not path.exists():
        return UserConfig()
    values = machine_settings(tomllib.loads(path.read_text()))
    team = values.get("team", [])
    statusline = values.get("statusline")
    palette = values.get("statusline_palette")
    frozen = values.get("frozen_repos", [])
    agents = values.get("agents")
    reference = values.get("reference_repo")
    developer = values.get("developer")
    profile = values.get("profile")
    return UserConfig(
        system=values.get("system"),
        owner=values.get("owner"),
        team=tuple(str(login) for login in team) if isinstance(team, list) else (),
        code_dir=Path(values.get("code_dir", str(DEFAULT_CODE_DIR))).expanduser(),
        channel=_channel(values),
        statusline=renames.machine_value("statusline", str(statusline)) if statusline else None,
        statusline_palette=renames.machine_value("statusline_palette", str(palette))
        if palette
        else None,
        ai_trailers=values.get("ai_trailers"),
        agents=tuple(a for a in AGENTS if a in agents) if isinstance(agents, list) else None,
        telemetry=values.get("telemetry") if values.get("telemetry") in TELEMETRY_CHOICES else None,
        update_reminders=values.get("update_reminders"),
        frozen_repos=tuple(str(repo) for repo in frozen) if isinstance(frozen, list) else (),
        reference_repo=Path(reference).expanduser() if reference else None,
        language=values.get("language"),
        developer=developer if isinstance(developer, bool) else None,
        profile=tuple((box, str(level)) for box, level in profile.items())
        if isinstance(profile, dict)
        else None,
    )


def _channel(values: dict[str, Any]) -> str:
    """The channel under today's names: `internal` is now `beta`, and the former `beta` `edge`."""
    written = str(values.get("channel", PUBLIC_CHANNEL))
    if written == BETA_CHANNEL and CHANNEL_NAMES_KEY not in values:
        return EDGE_CHANNEL
    return renames.machine_value("channel", written)


def machine_settings(values: dict[str, Any]) -> dict[str, Any]:
    """Settings under today's keys; a current key wins over its old name."""
    renamed = {renames.MACHINE_KEYS.get(key, key): value for key, value in values.items()}
    renamed.update({key: value for key, value in values.items() if key not in renames.MACHINE_KEYS})
    return renamed


def save_config(config: UserConfig) -> None:
    lines = ["# ion-repo's settings for this machine (created by ion repo install)."]
    if config.system:
        lines.append(f'system = "{config.system}"')
    if config.owner:
        lines.append(f'owner = "{config.owner}"')
    if config.team:
        lines.append("team = [" + ", ".join(f'"{login}"' for login in config.team) + "]")
    lines.append(f'code_dir = "{config.code_dir}"')
    if config.channel != PUBLIC_CHANNEL:
        lines.append(f'channel = "{config.channel}"')
        lines.append(f"{CHANNEL_NAMES_KEY} = {CHANNEL_NAMES}")
    if config.statusline:
        lines.append(f'statusline = "{config.statusline}"')
    if config.statusline_palette:
        lines.append(f'statusline_palette = "{config.statusline_palette}"')
    if config.ai_trailers:
        lines.append(f'ai_trailers = "{config.ai_trailers}"')
    if config.agents is not None:
        lines.append("agents = [" + ", ".join(f'"{agent}"' for agent in config.agents) + "]")
    if config.telemetry in TELEMETRY_CHOICES:
        lines.append(f'telemetry = "{config.telemetry}"')
    if config.update_reminders:
        lines.append(f'update_reminders = "{config.update_reminders}"')
    if config.frozen_repos:
        lines.append("frozen_repos = [" + ", ".join(f'"{r}"' for r in config.frozen_repos) + "]")
    if config.reference_repo:
        lines.append(f'reference_repo = "{config.reference_repo}"')
    if config.language:
        lines.append(f'language = "{config.language}"')
    if config.developer is not None:
        lines.append(f"developer = {str(config.developer).lower()}")
    if config.profile is not None:  # a table: last, after every plain key
        lines += ["", "[profile]", *(f'{box} = "{level}"' for box, level in config.profile)]
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")


def migrate_channel_setting() -> str | None:
    """Writes the channel under today's name; what changed, or None."""
    move_legacy_config()
    path = config_path()
    if not path.exists():
        return None
    written = machine_settings(tomllib.loads(path.read_text())).get("channel", PUBLIC_CHANNEL)
    config = load_config()
    if config.channel == written:
        return None
    save_config(config)
    return f"channel: {written} is now called {config.channel}"


def detect_system() -> str:
    if platform.system() == "Darwin":
        return "macos"
    proc_version = Path("/proc/version")
    if proc_version.exists() and "microsoft" in proc_version.read_text().lower():
        return "wsl"
    return "linux"


def ask_system(detected: str) -> str:
    """Asks for the system, the detected one by default; outside a terminal, keeps it."""
    if not sys.stdin.isatty():
        return detected
    choices = " / ".join(f"{key} ({SYSTEM_LABELS[key]})" for key in SYSTEMS)
    answer = input(f"System of this machine? {choices} [{detected}]: ").strip().lower()
    return answer if answer in SYSTEMS else detected


def ensure_system(config: UserConfig) -> UserConfig:
    """The machine's system, asked once then kept in the settings."""
    if config.system in SYSTEMS:
        return config
    updated = replace(config, system=ask_system(detect_system()))
    save_config(updated)
    print(f"System saved in {config_path()}: {updated.system}.")
    return updated
