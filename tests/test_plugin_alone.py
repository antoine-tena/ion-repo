"""A repo without code, a Claude Code plugin alone (backend and frontend `none`)."""

import subprocess
from pathlib import Path

import copier
import pytest
import yaml
from test_template import ANSWERS, TEMPLATE_DIR, generate

from ion_repo import cli, update
from ion_repo.charter.bans import BANS
from ion_repo.charter.config import load as load_charter
from ion_repo.charter.repo import Repo
from ion_repo.shell import KilnError
from ion_repo.stack import load_stack
from ion_repo.template import TEMPLATE_SOURCE_VARIABLE

NO_CODE = {"backend": "none", "frontend": "none"}


def generate_plugin(destination: Path) -> Path:
    project_dir = generate(destination, **NO_CODE, claude_plugin=True)
    subprocess.run(["git", "init", "-q"], cwd=project_dir, check=True)
    return project_dir


def test_a_repo_without_code_ships_its_plugin_and_no_language(tmp_path: Path) -> None:
    project_dir = generate_plugin(tmp_path / "demo")

    for kept in ("plugins/demo/skills/run/SKILL.md", ".claude-plugin/marketplace.json"):
        assert (project_dir / kept).is_file()
    for absent in ("backend", "frontend", ".claude/rules/ion-repo/python.md"):
        assert not (project_dir / absent).exists()
    for useless in (".vscode", ".editorconfig", "docs/versions.md"):
        assert not (project_dir / useless).exists()
    jobs = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())["jobs"]
    assert set(jobs) == {"charter", "secrets-scan"}
    assert "ruff" not in (project_dir / ".pre-commit-config.yaml").read_text()
    assert [command.label for command in load_stack(project_dir).check_commands()] == ["charter"]
    rules = (project_dir / ".claude/rules/ion-repo/project.md").read_text()
    assert "**[PLUGIN-LOADS]**" in rules
    skill = (project_dir / "plugins/demo/skills/run/SKILL.md").read_text()
    assert "uv run" not in skill


@pytest.mark.parametrize("plugin", [{}, {"claude_plugin": False}])
def test_a_repo_without_code_nor_plugin_is_refused(
    tmp_path: Path, plugin: dict[str, object]
) -> None:
    with pytest.raises(ValueError, match="claude_plugin=true"):
        generate(tmp_path / "demo", **NO_CODE, **plugin)


def test_the_charter_of_a_new_plugin_passes(tmp_path: Path) -> None:
    repo = charter_repo(generate_plugin(tmp_path / "demo"))

    assert BANS["claude-plugin"](repo, repo.config["bans"]["claude-plugin"]) == []


@pytest.mark.parametrize(
    ("path", "content", "expected"),
    [
        ("plugins/demo/skills/run/SKILL.md", "# Run\n", "no front matter"),
        ("plugins/demo/skills/run/SKILL.md", "---\nname: walk\n---\n", "no description"),
        ("plugins/demo/.claude-plugin/plugin.json", "{", "not a JSON object"),
        ("plugins/demo/.claude-plugin/plugin.json", '{"name": "other"}', "no manifest"),
    ],
)
def test_the_charter_names_what_claude_code_would_not_load(
    tmp_path: Path, path: str, content: str, expected: str
) -> None:
    project_dir = generate_plugin(tmp_path / "demo")
    (project_dir / path).write_text(content)

    failures = BANS["claude-plugin"](charter_repo(project_dir), {})

    assert expected in "\n".join(failures)


def test_a_description_on_the_lines_below_is_read(tmp_path: Path) -> None:
    project_dir = generate_plugin(tmp_path / "demo")
    (project_dir / "plugins/demo/skills/run/SKILL.md").write_text(
        "---\nname: run\ndescription: >-\n  Runs it: all of it.\n---\n"
    )

    assert BANS["claude-plugin"](charter_repo(project_dir), {}) == []


def committed_tool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, claude_plugin: bool) -> Path:
    """A command-line tool generated from a clone of the template, committed, ready to `set`."""
    clone = tmp_path / "template"
    subprocess.run(["git", "clone", "-q", str(TEMPLATE_DIR), str(clone)], check=True)
    monkeypatch.setenv(TEMPLATE_SOURCE_VARIABLE, str(clone))
    root = tmp_path / "demo"
    answers = {**ANSWERS, "project_type": "cli", "claude_plugin": claude_plugin}
    copier.run_copy(str(clone), root, data=answers, vcs_ref="HEAD", defaults=True, quiet=True)
    subprocess.run(["git", "init", "-q", "-b", "feat"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "init", "--no-verify"], cwd=root, check=True)
    return root


def test_set_turns_a_tool_with_its_plugin_into_a_plugin_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = committed_tool(tmp_path, monkeypatch, claude_plugin=True)

    update.apply_template(root, {"backend": "none"})

    assert not (root / "backend/demo/cli.py").exists()
    assert (root / "plugins/demo/skills/run/SKILL.md").is_file()
    assert "[bans.claude-plugin]" in (root / "charter.toml").read_text()
    answers = yaml.safe_load((root / ".copier-answers.yml").read_text())
    assert (answers["backend"], answers["claude_plugin"]) == ("none", True)
    assert update.conflicted_files(root) == []


def test_set_refuses_a_repo_left_with_nothing_without_a_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = committed_tool(tmp_path, monkeypatch, claude_plugin=False)

    with pytest.raises(KilnError, match=r"settings refused: .*claude_plugin=true"):
        update.apply_template(root, {"backend": "none"})

    assert (root / "backend/demo/cli.py").is_file()


def test_new_without_code_asks_for_a_plugin_at_the_root(tmp_path: Path) -> None:
    arguments = cli.build_parser().parse_args(
        ["new", str(tmp_path / "demo"), "--backend", "none", "--frontend", "none"]
    )

    answers = cli._new_project_request(arguments).answers

    assert (answers["claude_plugin"], answers["plugin_root"]) == (True, True)


def charter_repo(project_dir: Path) -> Repo:
    return Repo(project_dir, load_charter(project_dir))


@pytest.mark.parametrize(
    "answers",
    [
        {**NO_CODE, "claude_plugin": True},
        {**NO_CODE, "claude_plugin": True, "plugin_root": True},
        {},
    ],
)
def test_the_pre_commit_config_ends_with_one_newline(
    tmp_path: Path, answers: dict[str, object]
) -> None:
    config = (generate(tmp_path / "demo", **answers) / ".pre-commit-config.yaml").read_text()

    assert config.endswith("\n")
    assert not config.endswith("\n\n")
