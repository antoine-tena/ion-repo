"""The person's profile: asked once, kept on the machine, read by Claude."""

import io
import sys
from collections import Counter
from pathlib import Path

import pytest

from ion_repo import machine, profile
from ion_repo.config import UserConfig, load_config, save_config
from ion_repo.project_context import write_context, write_contributing
from ion_repo.prompting import Prompter
from ion_repo.shell import KilnError


@pytest.fixture(autouse=True)
def rule(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Never the machine's own `~/.claude`."""
    path = tmp_path / "claude" / "rules" / profile.RULE_NAME
    monkeypatch.setattr(profile, "rule_path", lambda: path)
    return path


def typing(*replies: str) -> Prompter:
    given = iter(replies)
    return Prompter(lambda prompt: next(given))


def test_the_settings_survive_a_round_trip() -> None:
    config = UserConfig(
        language="fr", developer=False, profile=(("python", "well"), ("vue", "learn"))
    )
    save_config(config)
    assert load_config() == config

    save_config(UserConfig(profile=()))  # declined: not the same as never asked
    assert load_config().profile == ()
    save_config(UserConfig())
    assert load_config().profile is None


def test_the_boxes_start_ticked_from_the_repos_then_take_a_level(
    rule: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(profile, "seen_stacks", lambda folder: Counter(django=3, nuxt=1))
    # Developer; languages: Python, TypeScript, Go; frameworks as ticked; PostgreSQL; none; none.
    prompter = typing("", "1,2,5", "", "1", "0", "0", "1,4", "2")

    config = profile.ask_profile(UserConfig(), prompter)

    assert profile.levels_of(config) == {
        "python": "well",
        "typescript": "little",
        "go": "learn",
        "django": "well",
        "nuxt": "little",
        "postgresql": "little",
    }
    assert load_config() == config
    shown = capsys.readouterr().out
    assert "3 django, 1 nuxt" in shown
    assert "Go: no template yet" in shown
    assert "Knows well (be brief there): Python; Django." in rule.read_text()


def test_a_no_is_kept_and_never_asked_again(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)

    config = profile.ensure_profile(UserConfig(), typing("n"))

    assert load_config().profile == ()
    assert profile.ensure_profile(config, typing()) == config


def test_outside_a_terminal_the_profile_is_not_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO())

    assert profile.ensure_profile(UserConfig(), typing()).profile is None
    with pytest.raises(KilnError, match="outside a terminal"):
        machine.run_machine(["profile"])


def test_the_machine_settings_write_the_rule_and_empty_removes_it(rule: Path) -> None:
    machine.run_machine(["developer=no", "profile=python,vue:learn", "language=fr"])

    config = load_config()
    assert (config.language, config.developer) == ("fr", False)
    assert config.profile == (("python", "well"), ("vue", "learn"))
    text = rule.read_text()
    assert "Not a developer" in text
    assert "Wants to learn (explain each choice): Vue." in text

    machine.run_machine(["developer=yes", "profile="])
    assert not rule.exists()
    assert load_config().profile is None


@pytest.mark.parametrize("value", ["cobol:well", "python:expert"])
def test_an_unknown_box_or_level_is_refused(value: str) -> None:
    with pytest.raises(KilnError, match="profile"):
        machine.apply_machine(UserConfig(), [f"profile={value}"])


def test_the_context_goes_before_the_notes_and_only_when_there_is_some(tmp_path: Path) -> None:
    instructions = tmp_path / "CLAUDE.md"
    before = "# Demo\n\n## Repo map\n\n- `docs/`\n\n## Notes\n"
    instructions.write_text(before)

    write_context(tmp_path, [])
    assert instructions.read_text() == before

    write_context(tmp_path, ["Used by: Me."])
    text = instructions.read_text()
    assert text.index("## Repo map") < text.index("- Used by: Me.") < text.index("## Notes")
    assert "\n\n\n" not in text


def test_an_open_source_repo_says_how_to_contribute_in_its_language(tmp_path: Path) -> None:
    (tmp_path / ".copier-answers.yml").write_text("name: demo\nlanguage: fr\n")

    write_contributing(tmp_path)

    assert (tmp_path / "CONTRIBUTING.md").read_text().startswith("# Contribuer")
