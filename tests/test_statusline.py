"""Status line : le choix du poste (`ion repo set statusline=…`) et le script du plugin
`ion-repo`."""

import importlib.util
import itertools
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from ion_repo.config import (
    DEFAULT_PALETTE,
    STATUSLINE_PALETTES,
    UserConfig,
    config_path,
    load_config,
    save_config,
    state_dir,
)
from ion_repo.doctor import Level, workstation_findings
from ion_repo.machine import apply_machine, only_machine_keys, run_machine
from ion_repo.shell import KilnError
from ion_repo.statusline import (
    REFRESH_SECONDS,
    apply_statusline_choice,
    apply_statusline_settings,
    ensure_statusline,
    is_kiln_statusline,
)
from ion_repo.trailers import apply_trailers_choice, ensure_trailers

SCRIPT = Path(__file__).parent.parent / "plugins" / "repo" / "scripts" / "statusline.py"
OWN = {"type": "command", "command": "~/bin/ma-ligne.sh"}
CACHE = tempfile.mkdtemp(prefix="statusline-cache-")
X = "\u00d7"  # signe de multiplication des compteurs


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("statusline_script", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.__dict__["CACHE"] = CACHE  # never the machine's cache
    return module


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Un poste avec le catalogue ion-repo déclaré là où Claude Code le range."""
    monkeypatch.setenv("HOME", str(tmp_path))
    kiln = tmp_path / "kiln"
    (kiln / "plugins" / "repo" / "scripts").mkdir(parents=True)
    (kiln / "plugins" / "repo" / "scripts" / "statusline.py").write_text("")
    plugins = tmp_path / ".claude" / "plugins"
    plugins.mkdir(parents=True)
    (plugins / "known_marketplaces.json").write_text(
        json.dumps({"kiln": {"installLocation": str(kiln)}})
    )
    return tmp_path


def settings(home: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((home / ".claude" / "settings.json").read_text())
    return loaded


def test_machine_keys_set_in_a_repo_go_to_the_machine() -> None:
    # `ion repo set statusline=custom` in a repo was refused: only repo keys were known there (#47).
    assert only_machine_keys(["statusline=custom"])
    assert only_machine_keys(["channel=beta", "statusline=band"])
    assert not only_machine_keys(["team=a"])  # a repo key as well: the repo's
    assert not only_machine_keys(["statusline=band", "name=x"])
    assert not only_machine_keys([])


def test_frozen_repos_are_kept_by_the_machine_and_can_be_cleared() -> None:
    config = apply_machine(UserConfig(), ["frozen_repos=kiln-rehearsal, courses/old"])
    save_config(config)

    assert load_config().frozen_repos == ("kiln-rehearsal", "courses/old")
    assert only_machine_keys(["frozen_repos=kiln-rehearsal"])
    assert apply_machine(config, ["frozen_repos="]).frozen_repos == ()


def test_reference_repo_is_kept_by_the_machine_and_can_be_cleared() -> None:
    config = apply_machine(UserConfig(), ["reference_repo=/tmp/ref-repo"])
    save_config(config)

    assert load_config().reference_repo == Path("/tmp/ref-repo")
    assert only_machine_keys(["reference_repo=/tmp/ref-repo"])
    assert apply_machine(config, ["reference_repo="]).reference_repo is None


def test_the_settings_of_before_ion_repo_0_4_14_move_to_their_new_place() -> None:
    legacy = config_path().parent.parent / "kiln" / "config.toml"
    legacy.parent.mkdir(parents=True)
    legacy.write_text('statusline = "band"\n')

    assert load_config().statusline == "band"
    assert config_path().read_text() == 'statusline = "band"\n'
    assert not legacy.parent.exists()


def test_the_state_of_before_ion_repo_0_4_15_moves_to_its_new_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    (tmp_path / "kiln").mkdir()
    (tmp_path / "kiln" / "tool-update.json").write_text("{}")

    assert state_dir() == tmp_path / "ion-repo"
    assert (tmp_path / "ion-repo" / "tool-update.json").read_text() == "{}"
    assert not (tmp_path / "kiln").exists()


def test_statusline_choice_is_checked() -> None:
    assert apply_machine(UserConfig(), ["statusline=band"]).statusline == "band"
    with pytest.raises(KilnError, match="statusline"):
        apply_machine(UserConfig(), ["statusline=arc-en-ciel"])


def test_trailers_choice_is_checked() -> None:
    assert apply_machine(UserConfig(), ["ai_trailers=never"]).ai_trailers == "never"
    with pytest.raises(KilnError, match="ai_trailers"):
        apply_machine(UserConfig(), ["ai_trailers=sometimes"])


def test_never_empties_claudes_attribution_and_disclose_gives_it_back(home: Path) -> None:
    settings = home / ".claude" / "settings.json"
    settings.write_text(json.dumps({"model": "opus"}))

    apply_trailers_choice("never")
    assert json.loads(settings.read_text()) == {
        "model": "opus",
        "attribution": {"commit": "", "pr": ""},
    }
    apply_trailers_choice("disclose")
    assert json.loads(settings.read_text()) == {"model": "opus"}


def test_disclose_keeps_an_attribution_the_user_wrote(home: Path) -> None:
    settings = home / ".claude" / "settings.json"
    own = {"attribution": {"commit": "Assisted-by: Claude"}}
    settings.write_text(json.dumps(own))

    apply_trailers_choice("disclose")
    assert json.loads(settings.read_text()) == own


def test_choose_for_me_means_disclose(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "")

    assert ensure_trailers(UserConfig()).ai_trailers == "disclose"
    assert 'ai_trailers = "disclose"' in (home / ".config/ion-repo/config.toml").read_text()
    assert ensure_trailers(UserConfig(ai_trailers="never")).ai_trailers == "never"


def test_styles_named_before_kiln_0_4_are_still_accepted() -> None:
    assert apply_machine(UserConfig(), ["statusline=classique-fond"]).statusline == "classic-band"
    assert apply_machine(UserConfig(), ["statusline=perso"]).statusline == "custom"


def test_a_kiln_style_installs_the_script_and_keeps_other_settings(home: Path) -> None:
    (home / ".claude" / "settings.json").write_text(json.dumps({"model": "opus"}))

    apply_statusline_choice("plain")

    assert settings(home)["model"] == "opus"
    assert is_kiln_statusline(settings(home)["statusLine"])


def test_custom_never_touches_the_users_own_statusline(home: Path) -> None:
    (home / ".claude" / "settings.json").write_text(json.dumps({"statusLine": OWN}))

    apply_statusline_choice("custom")

    assert settings(home)["statusLine"] == OWN


def test_none_removes_the_statusline(home: Path) -> None:
    apply_statusline_choice("classic")
    apply_statusline_choice("none")

    assert "statusLine" not in settings(home)


def test_switching_styles_keeps_the_kiln_command(home: Path) -> None:
    (home / ".claude" / "settings.json").write_text(
        json.dumps(
            {
                "statusLine": {
                    "command": 'python3 "$HOME/ion-repo/plugins/base/scripts/statusline.py"'
                }
            }
        )
    )

    apply_statusline_choice("band")

    assert "$HOME" in settings(home)["statusLine"]["command"]  # écrite à la main, gardée


def test_the_kiln_statusline_reruns_on_a_timer(home: Path) -> None:
    # Claude Code ne relance le script qu'à ses événements : sans minuteur, git et la CI
    # lus en arrière-plan attendent le message suivant.
    (home / ".claude" / "settings.json").write_text(
        json.dumps(
            {
                "statusLine": {
                    "command": 'python3 "$HOME/ion-repo/plugins/repo/scripts/statusline.py"'
                }
            }
        )
    )

    apply_statusline_choice("plain")

    assert settings(home)["statusLine"]["refreshInterval"] == REFRESH_SECONDS


def test_a_set_up_machine_gets_the_timer_at_install(home: Path) -> None:
    (home / ".claude" / "settings.json").write_text(
        json.dumps(
            {
                "statusLine": {
                    "command": 'python3 "$HOME/ion-repo/plugins/base/scripts/statusline.py"'
                }
            }
        )
    )

    ensure_statusline(UserConfig(statusline="plain"))

    assert settings(home)["statusLine"]["refreshInterval"] == REFRESH_SECONDS


def test_the_script_runs_on_ion_repos_python_not_the_paths(home: Path) -> None:
    # Sur macOS, `python3` est en 3.9 ou 3.13 : le script, en 3.14, s'y arrête sur une erreur de
    # syntaxe et la ligne d'état reste vide.
    apply_statusline_choice("plain")

    assert settings(home)["statusLine"]["command"].startswith(f'"{sys.executable}" ')


STALE_COMMAND = 'python3 "$HOME/marketplaces/kiln/plugins/kiln/scripts/statusline.py"'


def test_setting_the_same_style_repairs_a_stale_command(home: Path) -> None:
    (home / ".claude" / "settings.json").write_text(
        json.dumps({"statusLine": {"command": STALE_COMMAND}})
    )
    save_config(UserConfig(statusline="plain"))

    run_machine(["statusline=plain"])

    command = settings(home)["statusLine"]["command"]
    assert command.startswith(f'"{sys.executable}" ')
    assert "plugins/repo/" in command


def test_the_doctor_flags_a_stale_command(home: Path) -> None:
    (home / ".claude" / "settings.json").write_text(
        json.dumps({"statusLine": {"command": STALE_COMMAND}})
    )

    found = workstation_findings(UserConfig(statusline="plain", system="linux"), None)

    line = next(finding for finding in found if finding.label == "status line")
    assert line.level is Level.WARN
    assert line.fix == "ion repo set statusline=plain"


def test_a_bare_python3_is_replaced_at_install(home: Path) -> None:
    (home / ".claude" / "settings.json").write_text(
        json.dumps(
            {
                "statusLine": {
                    "command": 'python3 "$HOME/ion-repo/plugins/repo/scripts/statusline.py"',
                    "refreshInterval": REFRESH_SECONDS,
                }
            }
        )
    )

    ensure_statusline(UserConfig(statusline="plain"))

    assert settings(home)["statusLine"]["command"] == (
        f'"{sys.executable}" "$HOME/ion-repo/plugins/repo/scripts/statusline.py"'
    )


def test_no_claude_code_leaves_the_status_line_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))

    assert ensure_statusline(UserConfig()) == UserConfig()
    assert not (tmp_path / ".claude").exists()


def test_overview_finds_the_repos_two_folders_down(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    script = load_script()
    for repo in (
        "annski",
        "family/ion-repo/ion-repo",
        "family/seal/seal",
        "_archive/old",
        "a/b/c/deep",
    ):
        (tmp_path / repo / ".git").mkdir(parents=True)
    monkeypatch.setattr(
        script, "git_state", lambda path: Path(path).relative_to(tmp_path).as_posix()
    )

    script.scan(str(tmp_path))

    assert json.loads(capsys.readouterr().out) == [
        "annski",
        "family/ion-repo/ion-repo",
        "family/seal/seal",
    ]


def test_secret_scan_ignores_rendered_examples(tmp_path: Path) -> None:
    script = load_script()
    for name in ("template/.env.example.jinja", ".env.sample", "backend/.env", ".stripe/token"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-f", "."], cwd=tmp_path, check=True)

    assert sorted(script.tracked_secrets(str(tmp_path))) == [".stripe/token", "backend/.env"]


def test_integration_branch_is_not_counted_as_unmerged(tmp_path: Path) -> None:
    script = load_script()
    remote, clone = tmp_path / "remote", tmp_path / "clone"
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", "-b", "develop", str(remote)], check=True)
    subprocess.run(
        [*git, "-C", str(remote), "commit", "-q", "--allow-empty", "-m", "a"], check=True
    )
    subprocess.run(["git", "clone", "-q", str(remote), str(clone)], check=True)
    subprocess.run([*git, "-C", str(clone), "commit", "-q", "--allow-empty", "-m", "b"], check=True)
    subprocess.run(["git", "-C", str(clone), "branch", "feat/x"], check=True)

    assert script.unmerged_branches(str(clone), "develop") == 1  # feat/x, pas develop


def sample(script: ModuleType) -> object:
    item, status = script.Item, script.Status()
    status.repo = [[item("demo", role="title"), item("⎇ develop")], [item("~2", 1)]]
    status.session = [[item("Opus", role="strong")], [item("ctx", 0, gauge=34.0, amount="136k")]]
    status.tasks = [[item("65 tasks"), item(f"urgent{X}10", 3), item(f"blocked{X}14", short="")]]
    status.env = [
        [item(f"uv{X}8")],
        [item("prod"), item("django ↓153", 2, "↓153")],
        [item(":3000 :8000")],
    ]
    return status


def session_items(script: ModuleType, payload: dict[str, Any]) -> dict[str, tuple[int, str, Any]]:
    """Session et usage de la status line, par texte : (niveau, quantité, jauge)."""
    status = script.Status()
    script.collect_session(status, payload, "")
    return {i.text: (i.level, i.amount, i.gauge) for g in status.session + status.usage for i in g}


def context(tokens: int) -> dict[str, Any]:
    usage = {
        "input_tokens": 10,
        "cache_creation_input_tokens": 990,
        "cache_read_input_tokens": tokens,
    }
    return {"context_window_size": 1_000_000, "used_percentage": 25, "current_usage": usage}


AT_400K, AT_900K = {"autoCompactWindow": "400k"}, {"autoCompactWindow": 900000}


@pytest.mark.parametrize(
    ("settings", "gauge"),
    [
        ({"settings.json": {"autoCompactWindow": 400000}}, 62.5),
        ({"settings.json": AT_900K, "settings.local.json": AT_400K}, 62.5),  # le local l'emporte
        ({"settings.json": {**AT_900K, "modelSettings": {"opus": AT_400K}}}, 62.5),  # /autocompact
        ({}, 25.0),
    ],
)
def test_context_in_tokens_its_gauge_full_at_the_compaction(
    settings: dict[str, Any], gauge: float, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("CLAUDE_CODE_AUTO_COMPACT_WINDOW", raising=False)
    (tmp_path / "repo" / ".claude").mkdir(parents=True)
    for name, content in settings.items():
        (tmp_path / "repo" / ".claude" / name).write_text(json.dumps(content), encoding="utf-8")
    payload = {
        "context_window": context(249_000),
        "workspace": {"project_dir": str(tmp_path / "repo")},
        "model": {"id": "opus"},
    }

    items = session_items(load_script(), payload)

    assert items["ctx"] == (2, "250k", gauge)  # 250k : chaque message coûte cher


def test_the_context_turns_red_once_the_cache_is_cold() -> None:
    script = load_script()

    def level(warm: bool) -> int:
        cache = {"hit_ratio": 0.9, "warm": warm}
        items = session_items(script, {"context_window": context(59_000), "prompt_cache": cache})
        return int(items["ctx"][0])

    assert (level(True), level(False)) == (0, 3)  # cache expiré : tout réécrit au message suivant


@pytest.mark.parametrize("style", ["plain", "band", "classic", "classic-band"])
@pytest.mark.parametrize("columns", [60, 90, 140])
def test_no_line_overflows(style: str, columns: int) -> None:
    script = load_script()

    lines = script.render(sample(script), style, columns)

    assert all(script.visible_width(line) <= columns for line in lines)


def test_signals_put_tasks_first_and_drop_grey_before_compacting_colour() -> None:
    script = load_script()

    signals = script.render(sample(script), "plain", 40)[2]
    plain = script.re.sub(r"\033\[[0-9;]*m", "", signals)

    assert plain.startswith(f"65 tasks urgent{X}10")  # le total reste devant ses sous-comptes
    assert "django ↓153" in plain or "↓153" in plain
    assert f"uv{X}8" not in plain  # le gris tombe en premier


BACKLOG = """# Backlog

## 🔴 Critical

### T-01 · Ship it
- **Type**: task
- **Status**: in progress — branch feat/ship, since 2026-10-16

## 🟡 Normal

### T-02 · Try an idea
- **Type**: idea
- **Status**: blocked — waiting for antoine

## ✅ Done

- **2026-10-15** · T-00 · Done already
"""

LEGACY = """# À faire

## 🔴 Critique

### AF-01 · Livrer
- **État** : à vérifier — en prod

## ✅ Fait

### AF-00 · Déjà fait
"""


def labels(group: list[Any]) -> list[str]:
    return [item.text for item in group]


def test_backlog_counts_open_tickets_and_their_status(tmp_path: Path) -> None:
    (tmp_path / "docs/backlog").mkdir(parents=True)
    (tmp_path / "docs/backlog/backlog.md").write_text(BACKLOG)
    (tmp_path / "docs/backlog/urgent.md").write_text("# Urgent\n\n- [ ] Pay — antoine\n")

    items = load_script().backlog_items(str(tmp_path))

    assert labels(items) == ["2 tasks", f"urgent{X}1", f"crit{X}1", f"doing{X}1", f"blocked{X}1"]


def test_backlog_still_reads_the_old_french_tracker(tmp_path: Path) -> None:
    (tmp_path / "docs/a-faire").mkdir(parents=True)
    (tmp_path / "docs/a-faire/a-faire.md").write_text(LEGACY)

    items = load_script().backlog_items(str(tmp_path))

    assert labels(items) == ["1 tasks", f"crit{X}1", f"review{X}1"]


def test_tickets_are_counted_in_both_forms(tmp_path: Path) -> None:
    """A repo not yet through `ion repo tickets` keeps its count, one that is too."""
    backlog = tmp_path / "docs/backlog/backlog.md"
    backlog.parent.mkdir(parents=True)
    backlog.write_text(
        "## 🔴 Critical\n\n### acme-shop#T-01 · New form\n- **Status**: todo\n\n"
        "## 🟡 Normal\n\n### T-02 · Old form\n- **Status**: todo\n"
    )

    items = load_script().backlog_items(str(tmp_path))

    assert labels(items) == ["2 tasks", f"crit{X}1"]


def test_backlog_counts_the_files_of_the_folder(tmp_path: Path) -> None:
    tickets = tmp_path / "docs/backlog/tickets"
    tickets.mkdir(parents=True)
    (tickets / "acme-T-01.md").write_text(
        "# acme#T-01 · Ship it\n- **Type**: task\n- **Priority**: 🔴 critical\n"
        "- **Status**: in progress — branch feat/ship, since 2026-10-16\n\n## Details\n"
        "- **Status**: todo\n"
    )
    (tickets / "acme-T-02.md").write_text(
        "# acme#T-02 · Try an idea\n- **Priority**: 🟡 normal\n"
        "- **Status**: blocked — waiting for antoine\n"
    )
    (tmp_path / "docs/backlog/urgent.md").write_text("# Urgent\n\n- [ ] Pay — antoine\n")

    items = load_script().backlog_items(str(tmp_path))

    assert labels(items) == ["2 tasks", f"urgent{X}1", f"crit{X}1", f"doing{X}1", f"blocked{X}1"]


def test_statusline_palette_is_a_machine_key() -> None:
    assert only_machine_keys(["statusline_palette=nord"])
    assert apply_machine(UserConfig(), ["statusline_palette=nord"]).statusline_palette == "nord"
    with pytest.raises(KilnError, match="statusline_palette"):
        apply_machine(UserConfig(), ["statusline_palette=arc-en-ciel"])


def test_the_chat_palette_takes_the_chat_colors_of_a_custom_theme(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`/repo:color` writes the person's color in a custom theme: the status line follows."""
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".claude/themes").mkdir(parents=True)
    (tmp_path / ".claude/settings.json").write_text('{"theme": "custom:mine"}')
    (tmp_path / ".claude/themes/mine.json").write_text(
        '{"name": "Mine", "base": "light", "overrides": {"professionalBlue": "#4ade80"}}'
    )
    script = load_script()

    assert script.claude_theme() == "light"
    overrides = script.custom_theme(script.theme_setting())["overrides"]
    light = script.chat_palette("light", overrides)["light"]
    assert light[3] == light[4] == (74, 222, 128)
    assert light[5] == (215, 119, 87)


def test_the_chat_palette_keeps_claude_codes_colors_without_a_custom_theme() -> None:
    script = load_script()

    dark = script.chat_palette("dark", {})["dark"]
    assert dark[3] == (106, 155, 204)
    assert script.chat_palette("dark-daltonized", {"claude": "ansi:red"})["dark"][5] == (
        255,
        153,
        51,
    )


NEW_PALETTES = {
    "one-dark": ("#abb2bf", "#e5c07b", "#d19a66", "#e06c75"),
    "monokai": ("#a6a28c", "#e6db74", "#fd971f", "#f92672"),
    "everforest": ("#9da9a0", "#dbbc7f", "#e69875", "#e67e80"),
    "kanagawa": ("#a6a69c", "#e6c384", "#ffa066", "#e82424"),
    "rose-pine": ("#908caa", "#f6c177", "#ea9a97", "#eb6f92"),
    "github-dark": ("#8b949e", "#d29922", "#db6d28", "#f85149"),
    "ayu": ("#acb6bf", "#e6b450", "#ff8f40", "#f07178"),
    "material": ("#b0bec5", "#ffcb6b", "#f78c6c", "#ff5370"),
    "slate": ("#94a3b8", "#fbbf24", "#fb923c", "#f87171"),
    "zenburn": ("#9fafaf", "#f0dfaf", "#dfaf8f", "#cc9393"),
}


@pytest.mark.parametrize("name", NEW_PALETTES)
def test_the_terminal_world_palettes_are_set_with_their_levels(name: str) -> None:
    """Les palettes connues du terminal se choisissent et gardent leurs niveaux, en sombre."""
    assert apply_machine(UserConfig(), [f"statusline_palette={name}"]).statusline_palette == name
    script = load_script()
    _, stone, _, _, glow, fire, ember, _, _ = script.PALETTES[name]["dark"]
    hexes = tuple("#{:02x}{:02x}{:02x}".format(*color) for color in (stone, glow, fire, ember))
    assert hexes == NEW_PALETTES[name]
    assert len(script.PALETTES[name]["light"]) == len(script.PALETTES[name]["dark"])


ONE_HUE = ["red", "orange", "yellow", "green", "teal", "blue", "violet", "pink"]


def oklch_of(color: tuple[int, int, int]) -> tuple[float, float, float]:
    """sRGB to OKLCH (Björn Ottosson's OKLab), to measure what the eye sees."""
    linear = [
        part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4
        for part in (channel / 255 for channel in color)
    ]
    red, green, blue = linear
    long_ = (0.4122214708 * red + 0.5363325363 * green + 0.0514459929 * blue) ** (1 / 3)
    medium = (0.2119034982 * red + 0.6806995451 * green + 0.1073969566 * blue) ** (1 / 3)
    short = (0.0883024619 * red + 0.2817188376 * green + 0.6299787005 * blue) ** (1 / 3)
    lightness = 0.2104542553 * long_ + 0.7936177850 * medium - 0.0040720468 * short
    a = 1.9779984951 * long_ - 2.4285922050 * medium + 0.4505937099 * short
    b = 0.0259040371 * long_ + 0.7827717662 * medium - 0.8086757660 * short
    return lightness, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


@pytest.mark.parametrize("shade", ["dark", "light"])
@pytest.mark.parametrize("name", ONE_HUE)
def test_a_one_hue_palette_tells_its_levels_apart_by_lightness(name: str, shade: str) -> None:
    """Une palette d'une seule teinte : un gris, puis la teinte de la moins à la plus frappante
    (sur fond sombre de la plus terne à la plus claire, sur fond clair de la plus pâle à la plus
    profonde), chaque niveau assez loin du suivant pour se lire d'un coup d'œil."""
    assert apply_machine(UserConfig(), [f"statusline_palette={name}"]).statusline_palette == name
    script = load_script()
    _, stone, _, _, glow, fire, ember, _, _ = script.PALETTES[name][shade]
    hue = script.HUES[name]
    assert oklch_of(stone)[1] < 0.03
    levels = [oklch_of(color) for color in (glow, fire, ember)]
    toward_urgent = 1 if shade == "dark" else -1  # brighter on a dark terminal, deeper on a light
    for (calmer, _, _), (sharper, _, _) in itertools.pairwise(levels):
        assert (sharper - calmer) * toward_urgent >= 0.1
    for _, chroma, angle in levels:
        assert chroma > 0.04
        assert min(abs(angle - hue), 360 - abs(angle - hue)) < 12


def test_the_old_rose_palette_is_read_as_pink() -> None:
    assert apply_machine(UserConfig(), ["statusline_palette=rose"]).statusline_palette == "pink"
    assert load_script().chosen_palette({"statusline_palette": "rose"}) == "pink"


def run_script(*arguments: str, home: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        capture_output=True,
        text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin", "XDG_CONFIG_HOME": str(home / "config")},
        cwd=home,
        stdin=subprocess.DEVNULL,
    )


@pytest.mark.parametrize("style", ["plain", "band", "classic", "classic-band"])
def test_a_preview_draws_a_whole_session_in_the_box_of_a_choice(tmp_path: Path, style: str) -> None:
    """L'aperçu d'un choix : une session d'exemple (pas `?`), sans couleurs, sans lire stdin, et
    jamais plus large que la boîte."""
    done = run_script("--preview", "--style", style, "--width", "40", home=tmp_path)

    assert done.returncode == 0, done.stderr
    assert "\033" not in done.stdout
    assert "Opus 5.5" in done.stdout
    assert all(len(line) <= 40 for line in done.stdout.splitlines())


def test_an_unknown_option_value_is_refused_rather_than_replaced(tmp_path: Path) -> None:
    """`--palette nope` montrait `stone-fire` sans rien dire : l'aperçu mentait."""
    done = run_script("--preview", "--palette", "nope", home=tmp_path)

    assert done.returncode == 2
    assert "invalid choice: 'nope'" in done.stderr
    assert "--preview" in run_script("--help", home=tmp_path).stdout


def test_a_line_too_wide_is_cut_with_an_ellipsis_its_colors_kept() -> None:
    script = load_script()
    line = "\033[1mion-repo\033[22m develop\033[0m"

    clipped = script.clip(line, 10)

    assert script.visible_width(clipped) == 10
    assert clipped == "\033[1mion-repo\033[22m …\033[0m"
    assert script.clip(line, 40) == line


def test_statusline_palette_accepts_chat() -> None:
    assert apply_machine(UserConfig(), ["statusline_palette=chat"]).statusline_palette == "chat"


def test_levels_give_each_palette_its_four_colors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Une palette se choisit à ses couleurs : son nom ne dit rien de ce qu'on verra."""
    monkeypatch.setenv("HOME", str(tmp_path))
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--levels", "--theme", "dark"],
        capture_output=True,
        text=True,
        check=True,
    )
    levels = json.loads(done.stdout)

    assert set(levels) == set(STATUSLINE_PALETTES)
    assert levels["ion"] == {
        "all well": "#8b92a3",
        "to watch": "#79dfff",
        "to handle": "#f79628",
        "urgent": "#e84842",
    }
    assert levels["stone-fire"] == {
        "all well": "#8c8c87",
        "to watch": "#ffe178",
        "to handle": "#f79628",
        "urgent": "#cd3223",
    }


def test_memo_computes_again_only_when_its_key_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = load_script()
    monkeypatch.setattr(script, "CACHE", str(tmp_path / "cache"))
    answers = iter([None, "a", "b"])

    def ask(key: str) -> object:
        return script.memo("name", key, lambda: next(answers))

    # a failure (None) is not kept; an answer stays until the key moves
    assert [ask("k1"), ask("k1"), ask("k1"), ask("k2")] == [None, "a", "a", "b"]


def test_the_repo_line_follows_commits_stashes_and_the_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = load_script()
    monkeypatch.setattr(script, "CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(script, "cached", lambda *args: "")
    repo = tmp_path / "demo"
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", "-b", "develop", str(repo)], check=True)
    (repo / "a").write_text("1")
    subprocess.run([*git, "add", "a"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "first"], check=True)

    def shown() -> tuple[str, str]:
        status = script.Status()
        script.collect_repo(status, str(repo), str(repo))
        return status.commit, " ".join(i.text for g in status.repo + status.env for i in g)

    assert shown()[0] == "first"
    (repo / "a").write_text("2")
    subprocess.run([*git, "stash"], check=True)
    assert f"stash{X}1" in shown()[1]
    (repo / ".env").write_text("")
    subprocess.run([*git, "add", "-f", ".env"], check=True)
    assert "secret tracked: .env" in shown()[1]
    subprocess.run([*git, "commit", "-q", "-m", "second"], check=True)
    subprocess.run([*git, "stash", "drop", "-q"], check=True)
    commit, line = shown()
    assert commit == "second"
    assert "stash" not in line


def fixture_repo(script: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repo with a branch, changes, a tracked .env and twelve tickets; the machine's figures
    and the background caches fixed, so that the line is the same on every run."""
    monkeypatch.setattr(script, "CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(script, "cached", lambda *args: "")
    monkeypatch.setattr(script, "claude_pids", lambda *args: [])
    real_read = script.read
    meminfo = "MemTotal: 1000 kB\nMemAvailable: 500 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n"
    monkeypatch.setattr(
        script, "read", lambda path: meminfo if path == "/proc/meminfo" else real_read(path)
    )
    monkeypatch.setattr(script.os, "getloadavg", lambda: (1.0, 1.0, 1.0))
    monkeypatch.setattr(script.os, "cpu_count", lambda: 8)
    repo = tmp_path / "demo"
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", "-b", "develop", str(repo)], check=True)
    (repo / "a").write_text("a")
    (repo / "b").write_text("b")
    subprocess.run([*git, "add", "a"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "first"], check=True)
    subprocess.run([*git, "switch", "-q", "-c", "feat/x"], check=True)
    tickets = repo / "docs" / "backlog" / "tickets"
    tickets.mkdir(parents=True)
    for n in range(12):
        status = "in progress" if n < 2 else "todo"
        priority = "🔴 critical" if n == 3 else "🟠 high"
        head = f"# demo#T-{n:02d} · Title\n- **Priority**: {priority}\n- **Status**: {status}"
        (tickets / f"demo-T-{n:02d}-x.md").write_text(f"{head}\n\nbody\n")
    (repo / "a").write_text("changed")
    (repo / ".env").write_text("")
    subprocess.run([*git, "add", "-f", ".env"], check=True)
    return repo


def drawn(script: ModuleType, repo: Path, style: str) -> str:
    session = {
        "workspace": {"current_dir": str(repo)},
        "model": {"id": "x", "display_name": "Opus"},
        "cost": {"total_duration_ms": 120000},
        "context_window": {"context_window_size": 1000000, "used_percentage": 20},
    }
    lines = script.render_session(session, style, 100)
    return "\n".join(re.sub(r"\x1b\[[0-9;]*m", "", line) for line in lines)


def test_the_line_of_a_repo_is_the_one_drawn_before_the_caches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Golden text drawn by the script of ion-repo 0.4.15, before the status line kept the
    worktrees, the settings and the tickets: the same state shows the same line, twice (the
    second run reads the caches)."""
    script = load_script()
    repo = fixture_repo(script, tmp_path, monkeypatch)
    plain = (
        "demo ⎇ feat/x │ +1 ~1 ?2 │ unpushed\n"
        "Opus │ ctx ▰▱▱▱▱▱ 20% │ 2m $0.00 +0/-0\n"
        f"12 tasks crit{X}1 doing{X}2 │ secret tracked: .env │ RAM 50% CPU 1.0/8"
    )
    classic = (
        "REPO     demo ⎇ feat/x │ +1 ~1 ?2 │ unpushed │ first\n"
        "SESSION  Opus │ ctx ▰▱▱▱▱▱ 20% │ 2m $0.00 +0/-0\n"
        f"TASKS    12 tasks crit{X}1 doing{X}2\n"
        "ENV      secret tracked: .env │ RAM 50% CPU 1.0/8"
    )

    for _ in range(2):
        assert drawn(script, repo, "plain") == plain
        assert drawn(script, repo, "classic") == classic


def test_the_worktrees_are_asked_again_when_one_is_added(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = load_script()
    repo = fixture_repo(script, tmp_path, monkeypatch)
    git = ["git", "-C", str(repo)]
    subprocess.run([*git, "branch", "other"], check=True)

    def worktrees() -> list[str]:
        common = script.git_dirs(str(repo))[2]
        paths: list[str] = script.worktree_paths(str(repo), common, "k")
        return paths

    assert worktrees() == [str(repo)]
    subprocess.run([*git, "worktree", "add", "-q", str(tmp_path / "wt"), "other"], check=True)
    assert worktrees() == [str(repo), str(tmp_path / "wt")]
    subprocess.run([*git, "worktree", "remove", "--force", str(tmp_path / "wt")], check=True)
    assert worktrees() == [str(repo)]


def test_the_repo_settings_follow_git_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = load_script()
    repo = fixture_repo(script, tmp_path, monkeypatch)
    git = ["git", "-C", str(repo)]

    def options() -> dict[str, str]:
        found: dict[str, str] = script.repo_options(str(repo), str(repo / ".git"), "k")
        return found

    assert options() == {}
    subprocess.run([*git, "config", "statusline.ci", "false"], check=True)
    assert options() == {"ci": "false"}
    subprocess.run([*git, "config", "statusline.prod-url", "u"], check=True)
    assert options() == {"ci": "false", "prod-url": "u"}


def test_the_ticket_files_are_read_again_when_one_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = load_script()
    repo = fixture_repo(script, tmp_path, monkeypatch)
    folder = repo / "docs" / "backlog" / "tickets"

    assert "## 🔴" in script.ticket_files_lines(str(folder))
    assert script.ticket_files_lines(str(folder)) == script.ticket_files_lines(str(folder))
    (folder / "demo-T-03-x.md").write_text(
        "# demo#T-03 · Title\n- **Priority**: 🟠 high\n- **Status**: blocked\n"
    )
    after = script.ticket_files_lines(str(folder))
    assert "## 🔴" not in after
    assert "- **Status**: blocked" in after
    (folder / "demo-T-99-y.md").write_text("# demo#T-99 · New\n")
    assert "### demo#T-99 · New" in script.ticket_files_lines(str(folder))


@pytest.mark.skipif(not Path("/proc").is_dir(), reason="scans /proc, Linux only")
def test_the_claude_processes_are_scanned_again_after_their_delay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = load_script()
    monkeypatch.setattr(script, "CACHE", str(tmp_path))
    mine = str(os.getpid())
    monkeypatch.setattr(script, "is_claude", lambda pid: pid in (mine, "1"))
    kept = tmp_path / "claude-pids"
    kept.write_text("1 4242")

    # fresh: the kept list, minus the processes that are not Claude any more
    assert script.claude_pids() == ["1"]
    # older than the delay: /proc is scanned (the test's own process stands for a Claude)
    old = time.time() - 120
    os.utime(kept, (old, old))
    assert mine in script.claude_pids()
    assert mine in kept.read_text().split()
    assert time.time() - kept.stat().st_mtime < 30


def test_the_status_line_shows_the_progress_of_a_running_ci(home: Path) -> None:
    script = load_script()
    cache = home / ".cache" / "ion-repo" / "ci"
    cache.mkdir(parents=True)
    progress = cache / "annski-1e83175b4ffa.progress"
    progress.write_text(json.dumps({"pid": os.getpid(), "sha": "0", "done": 21, "total": 50}))
    assert script.ci_progress("/code/annski") == 42
    progress.write_text(json.dumps({"pid": 2**22 + 1, "sha": "0", "done": 1, "total": 2}))
    assert script.ci_progress("/code/annski") is None  # its ion repo ci is dead
    other = cache / "annski-assets-1e83175b4ffa.progress"
    other.write_text(json.dumps({"pid": os.getpid(), "sha": "0", "done": 1, "total": 2}))
    progress.unlink()
    assert script.ci_progress("/code/annski") is None


def test_apply_statusline_settings_writes_local_for_local_ci(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)

    (repo / ".copier-answers.yml").write_text("ci_runner: local\nstatusline_ci: true\n")
    apply_statusline_settings(repo)
    value = subprocess.run(
        ["git", "-C", str(repo), "config", "--get", "statusline.ci"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert value == "local"

    (repo / ".copier-answers.yml").write_text("ci_runner: github\nstatusline_ci: true\n")
    apply_statusline_settings(repo)
    value = subprocess.run(
        ["git", "-C", str(repo), "config", "--get", "statusline.ci"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert value == "true"

    (repo / ".copier-answers.yml").write_text("ci_runner: local\nstatusline_ci: false\n")
    apply_statusline_settings(repo)
    value = subprocess.run(
        ["git", "-C", str(repo), "config", "--get", "statusline.ci"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert value == "false"


def test_statusline_shows_session_name_and_respects_rename(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = load_script()
    state = home / "state"
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    sessions = state / "ion-repo" / "sessions"
    sessions.mkdir(parents=True)
    (sessions / "sid-1.json").write_text(
        json.dumps({"id": "sid-1", "name": "shop#T-13: Cart", "manual": False}),
        encoding="utf-8",
    )
    assert script.session_name("sid-1") == "shop#T-13: Cart"

    transcript = home / "sid-1.jsonl"
    transcript.write_text(
        json.dumps({"type": "custom-title", "customTitle": "User title", "sessionId": "sid-1"})
        + "\n",
        encoding="utf-8",
    )
    assert script.session_name("sid-1", str(transcript)) == "User title"

    # Read from where the last redraw stopped: a later rename is seen, a line being written waits.
    again = json.dumps({"type": "custom-title", "customTitle": "Second title"})
    with transcript.open("a", encoding="utf-8") as file:
        file.write(again)
    assert script.session_name("sid-1", str(transcript)) == "User title"
    with transcript.open("a", encoding="utf-8") as file:
        file.write("\n")
    assert script.session_name("sid-1", str(transcript)) == "Second title"

    # Manual `ion repo pause` name wins over an older transcript title.
    (sessions / "sid-1.json").write_text(
        json.dumps({"id": "sid-1", "name": "Paused name", "manual": True}),
        encoding="utf-8",
    )
    assert script.session_name("sid-1", str(transcript)) == "Paused name"


def test_statusline_shows_cached_score_with_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import os

    script = load_script()
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(script.score_cache, "refresh_async", lambda *a, **kw: None)
    repo = tmp_path / "app"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    key = hashlib.sha1(os.path.realpath(repo).encode()).hexdigest()[:12]
    cache_file = tmp_path / "cache" / "ion-repo" / "score" / key
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text("78\n")

    status = script.Status()
    script.collect_repo(status, str(repo), str(repo))
    score_items = [item for group in status.env for item in group if item.text.startswith("score ")]
    assert len(score_items) == 1
    assert score_items[0].text == "score 78"
    assert score_items[0].level == 1


def test_update_converts_a_repo_still_saying_locale(tmp_path: Path) -> None:
    """`ion repo update` rewrites the French value older versions left (ion-repo#T-153)."""
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "statusline.ci", "locale"], check=True)
    (repo / ".copier-answers.yml").write_text("ci_runner: local\n")

    apply_statusline_settings(repo)

    value = subprocess.run(
        ["git", "-C", str(repo), "config", "--get", "statusline.ci"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert value == "local"


def contrast(one: tuple[int, int, int], other: tuple[int, int, int]) -> float:
    """WCAG contrast ratio of two sRGB colors."""

    def luminance(color: tuple[int, int, int]) -> float:
        red, green, blue = (
            part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4
            for part in (channel / 255 for channel in color)
        )
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    darker, lighter = sorted((luminance(one), luminance(other)))
    return (lighter + 0.05) / (darker + 0.05)


@pytest.mark.parametrize("shade", ["dark", "light"])
def test_the_default_palette_is_the_logo_s_and_its_levels_read(shade: str) -> None:
    script = load_script()
    assert script.chosen_palette({}) == DEFAULT_PALETTE == "ion"
    strong, mid, _, pill, glow, fire, ember, text, band = script.PALETTES["ion"][shade]
    terminal = {"dark": (0, 0, 0), "light": (255, 255, 255)}[shade]

    for color in (strong, mid, glow, fire, ember, text):
        assert min(contrast(color, terminal), contrast(color, band)) >= 4
    assert contrast(pill, (255, 255, 255)) >= 4.5


def test_the_chat_palette_keeps_its_grays_whatever_the_default() -> None:
    script = load_script()
    former = script.PALETTES["stone-fire"]["dark"]

    chat = script.chat_palette("dark", {})["dark"]

    assert (*chat[:3], *chat[6:]) == (*former[:3], *former[6:])
