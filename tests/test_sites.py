import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from ion_repo import check, cli, settings, sites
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


# A stand-in for `node core/tooling/build.mjs` and for wrangler: what they were run with is kept,
# the upload's structured output is written where WRANGLER_OUTPUT_FILE_PATH says.
FAKE_NODE = """#!/bin/sh
echo "$@" >> "$FLEET_CALLS"
echo "build output"
exit "${BUILD_CODE:-0}"
"""
FAKE_WRANGLER = """#!/bin/sh
echo "wrangler $*" >> "$FLEET_CALLS"
echo "wrangler output"
[ -n "$WRANGLER_REPORT" ] && printf '%s\\n' "$WRANGLER_REPORT" >> "$WRANGLER_OUTPUT_FILE_PATH"
exit "${WRANGLER_CODE:-0}"
"""
ADDRESS = "https://alias-bakery.studio.workers.dev"


def executable(path: Path, script: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(script)
    path.chmod(0o755)


@pytest.fixture
def previewed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A fleet on the branch `feat/new-hours`, with fake node and wrangler: no network."""
    root = fleet(tmp_path / "fleet", "bakery")
    (root / sites.BUILD_SCRIPT).write_text("")
    executable(root / sites.WRANGLER, FAKE_WRANGLER)
    executable(tmp_path / "bin/node", FAKE_NODE)
    subprocess.run(["git", "init", "-q", "-b", "feat/new-hours"], cwd=root, check=True)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FLEET_CALLS", str(tmp_path / "calls"))
    report = {"type": "version-upload", "preview_alias_url": ADDRESS}
    monkeypatch.setenv("WRANGLER_REPORT", json.dumps(report))
    monkeypatch.chdir(root)
    return tmp_path


def ion_repo(monkeypatch: pytest.MonkeyPatch, *arguments: str) -> int:
    monkeypatch.setattr(sys, "argv", ["ion-repo", *arguments])
    try:
        cli.main()
    except SystemExit as exit_:
        return int(exit_.code or 0)
    return 0


def test_a_preview_uploads_a_version_and_never_deploys(
    previewed: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    code = ion_repo(monkeypatch, "preview", "--site", "bakery", "--json")

    out, err = capfd.readouterr()
    assert code == 0
    assert json.loads(out) == {"slug": "bakery", "address": ADDRESS}
    assert "build output" in err and "wrangler output" in err
    alias = sites.preview_alias("feat/new-hours", "bakery")
    calls = (previewed / "calls").read_text().splitlines()
    assert calls == [
        "core/tooling/build.mjs bakery",
        "wrangler versions upload --config sites/bakery/wrangler.jsonc --name bakery"
        f" --preview-alias {alias}",
    ]
    assert not any("deploy" in call for call in calls)


def test_an_unknown_site_exits_2_and_builds_nothing(
    previewed: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    code = ion_repo(monkeypatch, "preview", "--site", "nope", "--json")

    out, err = capfd.readouterr()
    assert (code, out) == (2, "")
    assert "no site nope" in err.splitlines()[-1]
    assert not (previewed / "calls").exists()


@pytest.mark.parametrize(
    ("variable", "value", "last_line"),
    [
        ("BUILD_CODE", "1", "the build of bakery failed"),
        ("WRANGLER_CODE", "1", "wrangler versions upload failed"),
        ("WRANGLER_REPORT", "", "enable Preview URLs"),
        ("WRANGLER_REPORT", '{"type": "version-upload"}', "enable Preview URLs"),
    ],
)
def test_a_failed_preview_exits_1_with_one_clear_last_line(
    previewed: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    variable: str,
    value: str,
    last_line: str,
) -> None:
    monkeypatch.setenv(variable, value)

    code = ion_repo(monkeypatch, "preview", "--site", "bakery", "--json")

    out, err = capfd.readouterr()
    assert (code, out) == (1, "")
    assert last_line in err.splitlines()[-1]


def test_a_fleet_without_wrangler_says_to_update(
    previewed: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    (previewed / "fleet" / sites.WRANGLER).unlink()

    assert ion_repo(monkeypatch, "preview", "--site", "bakery") == 1
    assert "ion repo update" in capfd.readouterr().err.splitlines()[-1]


@pytest.mark.parametrize(
    ("branch", "start"),
    [
        ("feat/New_Hours", "feat-new-hours-"),
        ("2027/prices", "b-2027-prices-"),
        ("é", "b-"),
        ("feat/" + "long-" * 30, "feat-long-"),
    ],
)
def test_a_preview_alias_is_valid_and_stable_for_a_branch(branch: str, start: str) -> None:
    alias = sites.preview_alias(branch, "bakery")

    assert alias == sites.preview_alias(branch, "bakery")
    assert alias.startswith(start)
    assert re.fullmatch(r"[a-z](?:[a-z0-9-]*[a-z0-9])?", alias)
    assert "--" not in alias
    assert len(f"{alias}-bakery") <= 63


def test_two_branches_that_spell_alike_have_their_own_alias() -> None:
    assert sites.preview_alias("feat/a", "bakery") != sites.preview_alias("feat-a", "bakery")


def test_a_site_name_too_long_leaves_no_alias() -> None:
    with pytest.raises(KilnError, match="no room"):
        sites.preview_alias("main", "a" * 60)
