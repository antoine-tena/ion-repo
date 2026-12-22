"""`ion repo set` outside a repo (or `ion repo set --machine`): the settings of this machine.

They live in `~/.config/ion-repo/config.toml`: system, default GitHub owner and team of `ion repo
new`, code directory of `ion repo status` and `ion repo update --all`, release channel, Claude
Code's status line and its palette, whether Claude's commits say Claude helped, the coding agents
the person uses, the repos `ion repo update --all` leaves alone, the language, whether the person
codes and their profile (`ion repo set profile` asks it). Keys and values of before kiln 0.4.0
(`canal=interne`) are still accepted.
"""

import sys
from dataclasses import replace
from pathlib import Path

from ion_score import ui

from ion_repo import profile, renames
from ion_repo.agents import CLAUDE_ALONE, described, parse_agents
from ion_repo.config import (
    AGENTS,
    CHANNELS,
    DEFAULT_PALETTE,
    DEFAULT_STATUSLINE,
    DEFAULT_UPDATE_PACE,
    DISCLOSE_TRAILERS,
    EDGE_CHANNEL,
    STATUSLINE_CHOICES,
    STATUSLINE_PALETTES,
    SYSTEMS,
    TELEMETRY_CHOICES,
    TELEMETRY_OFF,
    TRAILER_CHOICES,
    UPDATE_PACES,
    UserConfig,
    config_path,
    load_config,
    save_config,
)
from ion_repo.shell import KilnError
from ion_repo.statusline import apply_statusline_choice
from ion_repo.trailers import apply_trailers_choice
from ion_repo.versions import edge_install_command

LANGUAGES = ("en", "fr")
MACHINE_KEYS = (
    "system",
    "owner",
    "team",
    "code_dir",
    "channel",
    "statusline",
    "statusline_palette",
    "ai_trailers",
    "agents",
    "telemetry",
    "update_reminders",
    "frozen_repos",
    "language",
    "developer",
    "profile",
    "reference_repo",
)
PROFILE_KEY = "profile"
TRUTHS = {"true": True, "yes": True, "false": False, "no": False}


def show_machine(config: UserConfig) -> None:
    statusline = config.statusline or DEFAULT_STATUSLINE
    values = {
        "system": config.system or "(asked at the first ion repo install)",
        "owner": config.owner or "(none)",
        "team": ", ".join(config.team) or "(none)",
        "code_dir": str(config.code_dir),
        "channel": (
            f"{config.channel} (public: promoted releases, soaked and CI-verified; "
            "beta: release candidates too, CI-verified but not yet soaked; "
            "edge: ion-repo's develop live from the checkout, linter-checked only)"
        ),
        "statusline": f"{statusline} ({' / '.join(STATUSLINE_CHOICES)})",
        "statusline_palette": (
            f"{config.statusline_palette or DEFAULT_PALETTE} ({' / '.join(STATUSLINE_PALETTES)})"
        ),
        "ai_trailers": (
            f"{config.ai_trailers or DISCLOSE_TRAILERS} (disclose: Claude's commits and pull "
            "requests say Claude helped; never: they don't)"
        ),
        "agents": (
            f"{described(CLAUDE_ALONE if config.agents is None else config.agents)} "
            f"({' / '.join(AGENTS)}, several with commas, or none: the instructions new repos get)"
        ),
        "telemetry": (
            f"{config.telemetry or TELEMETRY_OFF} (on / off; anonymous command counts, "
            "ION_REPO_NO_TELEMETRY=1 and CI=true never send)"
        ),
        "update_reminders": (
            f"{config.update_reminders or DEFAULT_UPDATE_PACE} ({' / '.join(UPDATE_PACES)}: how "
            "often session start may ask to update)"
        ),
        "frozen_repos": (
            f"{', '.join(config.frozen_repos) or '(none)'} (left alone by ion repo update --all)"
        ),
        "language": f"{config.language or '(asked at the first ion repo new)'}",
        "developer": {None: "(asked with the profile)", True: "yes", False: "no"}[config.developer],
        "profile": profile.show_levels(profile.levels_of(config)) or "(none: ion repo set profile)",
        "reference_repo": (
            str(config.reference_repo)
            if config.reference_repo
            else "(none) (measured at ion repo version cut)"
        ),
    }
    width = max(len(key) for key in MACHINE_KEYS)
    print(ui.paint(f"Machine settings ({config_path()})", bold=True))
    for key in MACHINE_KEYS:
        print(f"{ui.paint(f'{key:<{width}}', ui.STONE)}  {values[key]}")
    print()
    ui.note("Change: ion repo set key=value [key=value…] (e.g. ion repo set team=alice,bob).")
    ui.note("A repo's settings: go into the repo, then ion repo set.")


def machine_key(name: str) -> str:
    """Today's key of `name`, `update-reminders` read as `update_reminders`."""
    key = name.replace("-", "_")
    return renames.MACHINE_KEYS.get(key, key)


def only_machine_keys(assignments: list[str]) -> bool:
    """Keys that only exist for the machine (`statusline=…`, `channel=…`): `ion repo set` in a repo
    applies them to the machine rather than refusing them."""
    from ion_repo.settings import SETTABLE_KEYS

    keys = [machine_key(k) for k, _, _ in (a.partition("=") for a in assignments)]
    return bool(keys) and all(k in MACHINE_KEYS and k not in SETTABLE_KEYS for k in keys)


def apply_machine(config: UserConfig, assignments: list[str]) -> UserConfig:
    """The new machine settings, once each `key=value` is checked."""
    updated = config
    for assignment in assignments:
        old_key, separator, value = assignment.partition("=")
        key = machine_key(old_key)
        value = renames.machine_value(key, value.strip())
        if not separator or key not in MACHINE_KEYS:
            raise KilnError(
                f'"{assignment}": expected key=value, machine keys: {", ".join(MACHINE_KEYS)}'
            )
        if key == "system":
            if value not in SYSTEMS:
                raise KilnError(f"system: {', '.join(SYSTEMS)}")
            updated = replace(updated, system=value)
        elif key == "owner":
            updated = replace(updated, owner=value or None)
        elif key == "team":
            updated = replace(updated, team=_listed(value))
        elif key == "agents":
            updated = replace(updated, agents=parse_agents(_listed(value)))
        elif key == "frozen_repos":
            updated = replace(updated, frozen_repos=_listed(value))
        elif key == "language":
            if value not in LANGUAGES:
                raise KilnError(f"language: {', '.join(LANGUAGES)}")
            updated = replace(updated, language=value)
        elif key == "developer":
            if value not in TRUTHS:
                raise KilnError("developer: yes, no")
            updated = replace(updated, developer=TRUTHS[value])
        elif key == PROFILE_KEY:
            updated = replace(updated, profile=profile.parse_levels(value) if value else None)
        elif key == "reference_repo":
            updated = replace(updated, reference_repo=Path(value).expanduser() if value else None)
        elif key == "channel":
            if value not in CHANNELS:
                raise KilnError(f"channel: {', '.join(CHANNELS)}")
            updated = replace(updated, channel=value)
        elif key == "update_reminders":
            if value not in UPDATE_PACES:
                raise KilnError(f"update_reminders: {', '.join(UPDATE_PACES)}")
            updated = replace(updated, update_reminders=value)
        elif key == "statusline":
            if value not in STATUSLINE_CHOICES:
                raise KilnError(f"statusline: {', '.join(STATUSLINE_CHOICES)}")
            updated = replace(updated, statusline=value)
        elif key == "statusline_palette":
            if value not in STATUSLINE_PALETTES:
                raise KilnError(f"statusline_palette: {', '.join(STATUSLINE_PALETTES)}")
            updated = replace(updated, statusline_palette=value)
        elif key == "ai_trailers":
            if value not in TRAILER_CHOICES:
                raise KilnError(f"ai_trailers: {', '.join(TRAILER_CHOICES)}")
            updated = replace(updated, ai_trailers=value)
        elif key == "telemetry":
            if value not in TELEMETRY_CHOICES:
                raise KilnError(f"telemetry: {', '.join(TELEMETRY_CHOICES)}")
            updated = replace(updated, telemetry=value)
        else:
            updated = replace(updated, code_dir=Path(value).expanduser())
    return updated


def _listed(value: str) -> tuple[str, ...]:
    """`alice,bob` or `[alice, bob]` as a list; empty clears it."""
    return tuple(item.strip() for item in value.strip("[]").split(",") if item.strip())


def run_machine(assignments: list[str]) -> None:
    config = load_config()
    if assignments == [PROFILE_KEY]:
        if not sys.stdin.isatty():
            raise KilnError("outside a terminal: ion repo set profile=python:well,vue:learn")
        config = profile.ask_profile(config)
    elif assignments:
        previous = config
        config = apply_machine(config, assignments)
        save_config(config)
        # Named even at the same value: the command in Claude Code's settings may have gone stale.
        if config.statusline and any(item.split("=")[0] == "statusline" for item in assignments):
            ui.note(apply_statusline_choice(config.statusline))
        if config.ai_trailers and config.ai_trailers != previous.ai_trailers:
            ui.note(apply_trailers_choice(config.ai_trailers))
        if (config.developer, config.profile) != (previous.developer, previous.profile):
            ui.note(profile.write_rule(config))
        if config.channel == EDGE_CHANNEL != previous.channel:
            command = edge_install_command(config.code_dir)
            ui.note(f"Edge channel: make the tool ion-repo's develop now: {command}")
    show_machine(config)
