import json
from pathlib import Path

import pytest

from ion_repo import check, settings, sites
from ion_repo.shell import KilnError
from ion_repo.stack import Stack, stack_from_answers

FLEET = {"backend": "none", "frontend": "astro", "frontend_dir": ".", "fleet": True}


def fleet(root: Path, *slugs: str) -> Path:
    (root / "core/tooling").mkdir(parents=True)
    (root / sites.CHECK_SCRIPT).write_text("")
    for slug in slugs:
        (root / "sites" / slug).mkdir(parents=True)
    (root / "sites/README.md").write_text("")
    return root


def pinned_fleet(root: Path) -> Path:
    """Today's core is 2.0.0: `club` and `bakery` follow it, `old` stays on 1.4.0."""
    fleet(root, "bakery", "club", "old")
    (root / "core/package.json").write_text(json.dumps({"version": "2.0.0"}))
    for slug, core in (("bakery", "2.0.0"), ("club", "2.0.0"), ("old", "1.4.0")):
        (root / "sites" / slug / "site.toml").write_text(f'slug = "{slug}"\ncore = "{core}"\n')
    return root


@pytest.mark.parametrize(
    ("changed", "reached"),
    [
        (["core/components/BaseLayout.astro"], ["bakery", "club"]),
        (["core/styles/global.css", "pnpm-lock.yaml"], ["bakery", "club"]),
        (["core/package.json"], ["bakery", "club"]),
        (["core/tooling/pages.mjs"], ["bakery", "club", "old"]),
        (["core/fleet.toml"], ["bakery", "club", "old"]),
        (["sites/old/src/pages/index.astro"], ["old"]),
        (["sites/old/site.toml", "core/components/BaseLayout.astro"], ["bakery", "club", "old"]),
        (["core/templates/site/site.toml.example"], []),
        (None, ["bakery", "club", "old"]),
    ],
)
def test_a_site_pinned_to_an_older_core_is_not_rechecked_by_the_shared_code(
    tmp_path: Path, changed: list[str] | None, reached: list[str]
) -> None:
    root = pinned_fleet(tmp_path)

    assert sites.affected_sites(root, changed) == reached


@pytest.mark.parametrize(
    ("site_toml", "pinned"),
    [
        ('core = "1.4.0"', True),
        ('core = "2.0.0"', False),
        ("core = 3", False),
        ("not toml [", False),
        ("", False),
    ],
)
def test_a_site_is_pinned_when_its_core_is_not_todays(
    tmp_path: Path, site_toml: str, pinned: bool
) -> None:
    root = pinned_fleet(tmp_path)
    (root / "sites/old/site.toml").write_text(site_toml)

    assert sites.is_pinned(root, "old") is pinned


def test_without_a_core_version_no_site_is_pinned(tmp_path: Path) -> None:
    root = pinned_fleet(tmp_path)
    (root / "core/package.json").unlink()

    assert not sites.is_pinned(root, "old")


@pytest.mark.parametrize(
    ("changed", "reached"),
    [
        (["sites/bakery/site.toml"], ["bakery"]),
        (["sites/club/src/pages/index.astro", "docs/notes.md"], ["club"]),
        (["core/components/BaseLayout.astro"], ["bakery", "club"]),
        (["core/fleet.toml"], ["bakery", "club"]),
        (["pnpm-lock.yaml"], ["bakery", "club"]),
        (["core/templates/site/astro.config.mjs", "sites/README.md", "README.md"], []),
        (["sites/gone/site.toml"], []),
        (None, ["bakery", "club"]),
    ],
)
def test_the_sites_a_branch_reaches(
    tmp_path: Path, changed: list[str] | None, reached: list[str]
) -> None:
    root = fleet(tmp_path, "club", "bakery")

    assert sites.affected_sites(root, changed) == reached


def test_a_fleet_checks_lint_then_each_site_then_the_charter(tmp_path: Path) -> None:
    root = fleet(tmp_path, "bakery", "club")
    (root / "charter.toml").write_text("")
    (root / "package.json").write_text('{"scripts": {"lint": "eslint"}}')
    stack = stack_from_answers(FLEET)

    commands = check._check_commands(root, stack, changed=None)

    assert [command.label for command in commands] == [
        "root lint",
        "site bakery",
        "site club",
        "charter",
    ]
    assert commands[1].argv == ("node", sites.CHECK_SCRIPT, "bakery")


def test_a_front_alone_is_not_a_fleet() -> None:
    stack = stack_from_answers({"backend": "none", "frontend": "astro"})

    assert stack == Stack(backend="none", frontend="astro", has_podman=False)
    assert [command.label for command in stack.check_commands()] == [
        "frontend lint",
        "frontend typecheck",
        "charter",
    ]


def test_one_site_alone_must_exist(tmp_path: Path) -> None:
    with pytest.raises(KilnError, match="a fleet repo"):
        sites.check_site(tmp_path, "bakery")
    with pytest.raises(KilnError, match="holds bakery"):
        sites.check_site(fleet(tmp_path, "bakery"), "nope")


def test_a_fleets_stack_does_not_change(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    answers = "".join(f"{key}: {value}\n" for key, value in FLEET.items())
    (tmp_path / ".copier-answers.yml").write_text(answers.replace("True", "true"))
    monkeypatch.setattr(settings, "require_tools", lambda *tools: None)
    monkeypatch.setattr(settings, "check_working_branch", lambda root, branch: None)

    with pytest.raises(KilnError, match="a fleet's stack does not change: frontend"):
        settings.apply_settings(tmp_path, ["frontend=nuxt"])
