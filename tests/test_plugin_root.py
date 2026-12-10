"""A repo that is its own plugin: manifest and skills at its root, no code, no `.github/`."""

import json
import re
import subprocess
from pathlib import Path

import copier
import pytest
import yaml
from test_template import ANSWERS, TEMPLATE_DIR, generate

from ion_repo import settings, update
from ion_repo.charter.bans import BANS
from ion_repo.charter.config import load as load_charter
from ion_repo.charter.repo import Repo
from ion_repo.ci.jobs import plan_job
from ion_repo.ci.workflow import load_jobs
from ion_repo.rules import charter_rules, write_unverified_rules
from ion_repo.shell import KilnError
from ion_repo.stack import load_stack
from ion_repo.template import TEMPLATE_SOURCE_VARIABLE

ROOT_PLUGIN = {"backend": "none", "frontend": "none", "claude_plugin": True, "plugin_root": True}
CITED_RULE = re.compile(r"\[([A-Z][A-Z0-9-]{3,})\]")
SKILL = "skills/run/SKILL.md"
MANIFEST = ".claude-plugin/plugin.json"


def generate_root_plugin(destination: Path, **answers: object) -> Path:
    project_dir = generate(destination, **{**ROOT_PLUGIN, **answers})
    subprocess.run(["git", "init", "-q"], cwd=project_dir, check=True)
    return project_dir


def charter_repo(project_dir: Path) -> Repo:
    return Repo(project_dir, load_charter(project_dir))


def test_the_repo_is_the_plugin_without_a_github_folder(tmp_path: Path) -> None:
    project_dir = generate_root_plugin(tmp_path / "demo")

    for kept in (SKILL, MANIFEST):
        assert (project_dir / kept).is_file()
    for absent in ("plugins", "scripts"):
        assert not (project_dir / absent).exists()
    assert [path for path in (project_dir / ".github").rglob("*") if path.is_file()] == []
    catalog = json.loads((project_dir / ".claude-plugin/marketplace.json").read_text())
    assert catalog["plugins"][0]["source"] == "./"
    assert "gitleaks" in (project_dir / ".pre-commit-config.yaml").read_text()
    assert "plugins/demo" not in (project_dir / "CLAUDE.md").read_text()
    repo = charter_repo(project_dir)
    assert BANS["claude-plugin"](repo, repo.config["bans"]["claude-plugin"]) == []


def test_its_ci_on_github_keeps_the_workflow(tmp_path: Path) -> None:
    project_dir = generate_root_plugin(tmp_path / "demo", ci_runner="github")

    assert (project_dir / ".github/workflows/ci.yml").is_file()
    assert "gitleaks" not in (project_dir / ".pre-commit-config.yaml").read_text()


@pytest.mark.parametrize(
    ("path", "content", "expected"),
    [
        (SKILL, "# Run\n", "no front matter"),
        (SKILL, "---\nname: walk\ndescription: Walks.\n---\n", "not its folder's"),
        (MANIFEST, "{", "not a JSON object"),
        (MANIFEST, '{"name": "other"}', "no manifest of that name"),
    ],
)
def test_the_charter_names_a_broken_root_plugin(
    tmp_path: Path, path: str, content: str, expected: str
) -> None:
    project_dir = generate_root_plugin(tmp_path / "demo")
    (project_dir / path).write_text(content)
    subprocess.run(["git", "add", "-A"], cwd=project_dir, check=True)

    failures = BANS["claude-plugin"](charter_repo(project_dir), {})

    assert expected in "\n".join(failures)


def test_ci_replays_the_charter_and_the_secrets_without_a_workflow(tmp_path: Path) -> None:
    jobs = load_jobs(generate_root_plugin(tmp_path / "demo"))

    assert [job.name for job in jobs] == ["charter", "secrets-scan"]
    commands = [step.command for job in jobs for step in plan_job(job).steps]
    assert commands[0] == "charter"
    assert "gitleaks git" in commands[1]


def test_a_repo_with_code_still_needs_its_workflow(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo")
    (project_dir / ".github/workflows/ci.yml").unlink()

    with pytest.raises(KilnError, match="nothing to replay"):
        load_jobs(project_dir)


def test_no_list_of_rules_applied_in_review(tmp_path: Path) -> None:
    project_dir = generate_root_plugin(tmp_path / "demo")
    listed = project_dir / "scripts/ci/unverified-rules.txt"
    listed.parent.mkdir(parents=True)
    listed.write_text("# Rules of the instructions that no check enforces: applied in review.\n")

    write_unverified_rules(project_dir, load_stack(project_dir))

    assert not (project_dir / "scripts").exists()
    assert "unverified_rules" not in (project_dir / "charter.toml").read_text()


def test_no_code_rule_and_every_cited_rule_is_defined(tmp_path: Path) -> None:
    project_dir = generate_root_plugin(tmp_path / "demo")
    charter = (project_dir / ".claude/rules/ion-repo/charter.md").read_text()
    instructions = [project_dir / "CLAUDE.md", *(project_dir / ".claude/rules").rglob("*.md")]

    code_rules = ("FILE-SIZE", "GENERIC-NAMES", "LOCKED-DEPENDENCIES", "AUDIT-REFERENCES")
    for code_rule in code_rules:
        assert code_rule not in charter
    for kept in ("PERSONAL-DATA", "SECRETS", "AI-ACCOUNTABILITY", "WAIVERS"):
        assert f"**[{kept}]**" in charter
    defined = set(charter_rules(project_dir))
    cited = {rule for path in instructions for rule in CITED_RULE.findall(path.read_text())}
    config = load_charter(project_dir)
    sections = ("bans", "ratchets")
    checked = {rule["id"] for name in sections for rule in config.get(name, {}).values()}
    assert (cited | checked) <= defined


def committed_plugin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, plugin_root: bool = False
) -> Path:
    """A plugin without code, generated from a clone of the template and committed."""
    clone = tmp_path / "template"
    subprocess.run(["git", "clone", "-q", str(TEMPLATE_DIR), str(clone)], check=True)
    monkeypatch.setenv(TEMPLATE_SOURCE_VARIABLE, str(clone))
    root = tmp_path / "demo"
    answers = {**ANSWERS, **ROOT_PLUGIN, "plugin_root": plugin_root}
    copier.run_copy(str(clone), root, data=answers, vcs_ref="HEAD", defaults=True, quiet=True)
    subprocess.run(["git", "init", "-q", "-b", "feat"], cwd=root, check=True)
    commit(root)
    return root


def commit(root: Path) -> None:
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "step", "--no-verify"], cwd=root, check=True)


def test_set_refuses_the_root_while_the_plugin_is_not_moved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = committed_plugin(tmp_path, monkeypatch)

    with pytest.raises(KilnError, match="move the plugin to the root first"):
        settings.require_plugin_moved(root, {"plugin_root": True})


def test_set_plugin_root_follows_a_moved_plugin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = committed_plugin(tmp_path, monkeypatch)
    (root / "plugins/demo/skills").rename(root / "skills")
    (root / "plugins/demo/.claude-plugin/plugin.json").rename(root / MANIFEST)
    (root / "skills/run").rename(root / "skills/walk")
    (root / "README.md").write_text("# Mine\n")
    commit(root)
    settings.require_plugin_moved(root, {"plugin_root": True})

    update.apply_template(root, {"plugin_root": True})

    catalog = json.loads((root / ".claude-plugin/marketplace.json").read_text())
    assert catalog["plugins"][0]["source"] == "./"
    assert not (root / SKILL).exists()
    assert not (root / ".github/workflows/ci.yml").exists()
    assert (root / "README.md").read_text() == "# Mine\n"
    assert (root / "skills/walk/SKILL.md").is_file()
    assert yaml.safe_load((root / ".copier-answers.yml").read_text())["plugin_root"] is True
    assert update.conflicted_files(root) == []


def test_update_keeps_the_readme_and_the_skills_of_a_root_plugin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = committed_plugin(tmp_path, monkeypatch, plugin_root=True)
    (root / "README.md").write_text("# Mine\n")
    commit(root)

    update.apply_template(root)

    assert (root / "README.md").read_text() == "# Mine\n"
    assert (root / SKILL).is_file()
    assert update.conflicted_files(root) == []
