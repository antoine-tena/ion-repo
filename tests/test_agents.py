"""The instructions laid for the agent the person uses, or none (ion-repo#T-357)."""

import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml
from ion_score.score import Finding, Report
from test_template import ANSWERS, TEMPLATE_DIR, generate

from ion_repo import adopt, agents, cli, doctor, new, plain_roadmap, questions, update
from ion_repo.config import AGENTS, UserConfig, load_config, save_config
from ion_repo.instructions import CLAUDE_POINTER, GEMINI_POINTER
from ion_repo.machine import apply_machine
from ion_repo.settings import parse_assignments
from ion_repo.shell import KilnError

CLAUDE_ONLY_FILES = (
    "CLAUDE.md",
    ".claude/settings.json",
    ".claude/hooks",
    ".claude/plans",
    ".claude/skills",
)
RULES_HEADING = "## Rules of the repo"
PLUGIN_REPO = {"backend": "none", "frontend": "none", "kept": ["src"]}


def commit(root: Path, message: str) -> None:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", message], check=True)


def tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and ".git" not in path.relative_to(root).parts
    }


def answers(root: Path) -> dict[str, object]:
    loaded: dict[str, object] = yaml.safe_load((root / ".copier-answers.yml").read_text())
    return loaded


# --- The template


def test_a_repo_that_never_said_keeps_claude_code_s_files(tmp_path: Path) -> None:
    silent = generate(tmp_path / "silent", **PLUGIN_REPO)
    said = generate(tmp_path / "said", agents=["claude"], **PLUGIN_REPO)

    record = ".copier-answers.yml"  # it names the template's commit, another at each dirty render
    assert {**tree(silent), record: b""} == {**tree(said), record: b""}
    assert "agents" not in answers(silent)
    assert (silent / "CLAUDE.md").is_file()
    assert RULES_HEADING not in (silent / "CLAUDE.md").read_text()
    assert not (silent / "AGENTS.md").exists() and not (silent / "GEMINI.md").exists()


def test_no_blank_line_trails_the_instructions(tmp_path: Path) -> None:
    alone = generate(tmp_path / "alone", **PLUGIN_REPO)
    others = generate(tmp_path / "others", agents=["codex"], **PLUGIN_REPO)

    assert (alone / "CLAUDE.md").read_text().endswith("\n\n## Notes\n")
    assert (others / "AGENTS.md").read_text().endswith("\n\n## Notes\n")


@pytest.mark.parametrize("chosen", [["codex"], ["cursor", "copilot"], []], ids=str)
def test_without_claude_code_the_rules_stay_as_text(tmp_path: Path, chosen: list[str]) -> None:
    project = generate(tmp_path / "demo", agents=chosen, **PLUGIN_REPO)

    text = (project / "AGENTS.md").read_text()
    assert RULES_HEADING in text and "## Repo map" in text
    for rules in ("project.md", "charter.md"):
        assert f".claude/rules/ion-repo/{rules}" in text
        assert (project / ".claude/rules/ion-repo" / rules).is_file()
    for name in CLAUDE_ONLY_FILES:
        assert not (project / name).exists(), name
    assert "CLAUDE-CODE-REACH" not in (project / ".claude/rules/ion-repo/project.md").read_text()
    assert "(CLAUDE.md)" not in (project / "README.md").read_text()
    assert answers(project)["agents"] == chosen


def test_claude_code_and_gemini_import_the_shared_instructions(tmp_path: Path) -> None:
    project = generate(tmp_path / "demo", agents=["claude", "codex", "gemini"], **PLUGIN_REPO)

    assert (project / "CLAUDE.md").read_text() == CLAUDE_POINTER
    assert (project / "GEMINI.md").read_text() == GEMINI_POINTER
    assert (project / ".claude/settings.json").is_file()
    assert "## Repo map" in (project / "AGENTS.md").read_text()


def test_the_template_refuses_an_unknown_agent(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Agents: claude, codex"):
        generate(tmp_path / "demo", agents=["copilote"], **PLUGIN_REPO)


def test_the_template_knows_the_same_agents() -> None:
    validator = yaml.safe_load((TEMPLATE_DIR / "copier.yml").read_text())["agents"]["validator"]

    assert all(f"'{agent}'" in validator for agent in AGENTS)


# --- An existing repo: `ion repo update`, then `ion repo set agents=…`


@pytest.fixture
def template(tmp_path: Path) -> Path:
    """This checkout as a template of its own, uncommitted changes included."""
    copy = tmp_path / "template"
    copy.mkdir()
    for name in ("copier.yml", "macros.jinja", "instructions.jinja"):
        shutil.copy2(TEMPLATE_DIR / name, copy / name)
    shutil.copytree(TEMPLATE_DIR / "template", copy / "template")
    subprocess.run(["git", "init", "-q", str(copy)], check=True)
    commit(copy, "template")
    return copy


@pytest.fixture
def project(tmp_path: Path, template: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repo of a Claude Code user, its CLAUDE.md filled in, on a work branch."""
    import copier

    monkeypatch.setattr("ion_repo.migrations.ci_runner_for", lambda root: "local")
    root = tmp_path / "demo"
    copier.run_copy(
        str(template),
        root,
        data={**ANSWERS, **PLUGIN_REPO},
        defaults=True,
        vcs_ref="HEAD",
        quiet=True,
        unsafe=False,
    )
    with (root / "CLAUDE.md").open("a") as instructions:
        instructions.write("\nThe tide tables live in `src/tides/`.\n")
    subprocess.run(["git", "init", "-q", "-b", "chore/agents", str(root)], check=True)
    commit(root, "demo")
    return root


def switch(root: Path, value: str) -> None:
    update.apply_template(root, parse_assignments([f"agents={value}"]))


def test_an_update_leaves_an_existing_repo_as_it_is(project: Path, template: Path) -> None:
    before = tree(project)
    (template / "template/.editorconfig").write_text("root = true\n# newer\n")
    commit(template, "template moves on")

    update.apply_template(project)

    after = tree(project)
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    assert changed == {".editorconfig", ".copier-answers.yml"}
    assert "agents" not in answers(project)


def test_an_update_from_the_template_before_the_question_changes_no_instruction(
    project: Path, template: Path
) -> None:
    # The template as it was: no question, no AGENTS.md.
    copier_file = template / "copier.yml"
    today = copier_file.read_text()
    questions_before = yaml.safe_load(today)
    del questions_before["agents"]
    questions_before["_exclude"] = [
        pattern for pattern in questions_before["_exclude"] if "agents" not in pattern
    ]
    questions_before["_skip_if_exists"].remove("AGENTS.md")
    questions_before["_skip_if_exists"].remove("GEMINI.md")
    copier_file.write_text(yaml.safe_dump(questions_before))
    laid = {}
    for name in ("AGENTS.md.jinja", "GEMINI.md"):
        laid[name] = (template / "template" / name).read_text()
        (template / "template" / name).unlink()
    for path in (template / "template").rglob("*.jinja"):
        if "agents" in (text := path.read_text()):
            laid[path.relative_to(template / "template").as_posix()] = text
            path.write_text("{% set agents = ['claude'] %}" + text)
    commit(template, "before the question")
    update.apply_template(project)
    subprocess.run(["git", "-C", str(project), "checkout", "-q", "--", "CLAUDE.md"], check=True)
    commit(project, "on the old template")
    before = tree(project)

    copier_file.write_text(today)
    for name, text in laid.items():
        (template / "template" / name).write_text(text)
    commit(template, "the question")
    update.apply_template(project)

    after = tree(project)
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    assert changed == {".copier-answers.yml"}


def test_another_agent_joins_and_the_project_s_text_moves(project: Path) -> None:
    switch(project, "claude,codex,gemini")

    shared = (project / "AGENTS.md").read_text()
    assert "The tide tables live in `src/tides/`." in shared
    assert shared.index(RULES_HEADING) < shared.index("## Repo map")
    assert shared.count("## Repo map") == 1
    assert (project / "CLAUDE.md").read_text() == CLAUDE_POINTER
    assert (project / "GEMINI.md").read_text() == GEMINI_POINTER
    assert answers(project)["agents"] == ["claude", "codex", "gemini"]


def test_there_and_back_gives_the_same_repo(project: Path) -> None:
    before = tree(project)
    switch(project, "claude,codex,gemini")
    commit(project, "several agents")

    switch(project, "claude")

    assert tree(project) == before


def test_there_and_back_through_no_agent_gives_the_same_repo(project: Path) -> None:
    before = tree(project)
    switch(project, "none")
    assert "The tide tables" in (project / "AGENTS.md").read_text()
    assert not any((project / name).exists() for name in CLAUDE_ONLY_FILES)
    commit(project, "no agent")

    switch(project, "claude")

    assert tree(project) == before


def test_what_was_written_for_claude_alone_comes_back_with_it(project: Path) -> None:
    switch(project, "claude,codex")
    with (project / "CLAUDE.md").open("a") as pointer:
        pointer.write("\nUse the Explore subagent for tides.\n")
    commit(project, "several agents")

    switch(project, "claude")

    text = (project / "CLAUDE.md").read_text()
    assert text.endswith("## Claude Code\n\nUse the Explore subagent for tides.\n")
    assert "@AGENTS.md" not in text and not (project / "AGENTS.md").exists()


def test_a_pointer_the_project_wrote_in_is_never_lost(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    switch(project, "claude,codex")
    with (project / "CLAUDE.md").open("a") as pointer:
        pointer.write("\nUse the Explore subagent for tides.\n")
    commit(project, "several agents")

    switch(project, "codex")

    assert "Explore subagent" in (project / "CLAUDE.md").read_text()
    assert "CLAUDE.md holds the project's own lines" in " ".join(capsys.readouterr().out.split())


def test_an_agents_file_written_before_is_never_overwritten(project: Path) -> None:
    (project / "AGENTS.md").write_text("# Ours\n")
    commit(project, "our own AGENTS.md")
    instructions = (project / "CLAUDE.md").read_text()

    switch(project, "codex")

    assert (project / "AGENTS.md").read_text() == "# Ours\n"
    assert (project / "CLAUDE.md").read_text() == instructions


# --- `ion repo adopt`


@pytest.fixture
def existing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(adopt, "run_status", lambda *args, **kwargs: 0)
    monkeypatch.setattr(adopt, "ci_runner_for", lambda root: "local")
    root = tmp_path / "outil"
    subprocess.run(["git", "init", "-q", "-b", "chore/adopt", str(root)], check=True)
    (root / "AGENTS.md").write_text("# Ours\n")
    commit(root, "a")
    return root


def test_adoption_keeps_the_repo_s_agents_file_and_claude_reads_it(existing: Path) -> None:
    adopt.adopt_project(existing, template=str(TEMPLATE_DIR))

    assert (existing / "AGENTS.md").read_text() == "# Ours\n"
    assert (existing / "CLAUDE.md").read_text() == CLAUDE_POINTER
    assert answers(existing)["agents"] == ["claude", "codex"]
    assert answers(existing)["kept"] == ["AGENTS.md"]


def test_adoption_lays_what_was_asked_for(existing: Path) -> None:
    (existing / "AGENTS.md").unlink()
    (existing / "outil.py").write_text("")
    commit(existing, "b")

    adopt.adopt_project(existing, template=str(TEMPLATE_DIR), agents=["none"])

    assert RULES_HEADING in (existing / "AGENTS.md").read_text()
    assert not (existing / "CLAUDE.md").exists()


# --- The question, once per machine


def replies(*given: str) -> Callable[[str], str]:
    remaining = iter(given)
    return lambda _: next(remaining)


@pytest.mark.parametrize(
    ("reply", "expected"),
    [("", ("claude",)), ("2, 1", ("claude", "codex")), ("gemini", ("gemini",)), ("0", ())],
)
def test_the_question_takes_one_several_or_none(
    monkeypatch: pytest.MonkeyPatch, reply: str, expected: tuple[str, ...]
) -> None:
    monkeypatch.setattr("ion_repo.agents.shutil.which", lambda name: None)

    assert agents.ask_agents(replies("9", "0,2", reply)) == expected


def test_enter_takes_the_agents_of_a_machine_without_claude_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ion_repo.agents.shutil.which", lambda name: "/bin/codex" if name == "codex" else None
    )

    assert agents.ask_agents(replies("")) == ("codex",)


def test_the_machine_is_asked_once(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[str] = []
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(agents, "ask_agents", lambda: asked.append("") or ())

    agents.ensure_agents(load_config())

    assert load_config().agents == ()  # none is an answer, not a question left open
    assert agents.ensure_agents(load_config()).agents == ()
    assert len(asked) == 1


def test_outside_a_terminal_nothing_is_asked_nor_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)

    assert agents.ensure_agents(UserConfig()).agents is None
    assert load_config().agents is None


def test_the_machine_s_agents_are_set_and_checked() -> None:
    assert apply_machine(UserConfig(), ["agents=cursor,claude"]).agents == ("claude", "cursor")
    assert apply_machine(UserConfig(), ["agents=none"]).agents == ()
    with pytest.raises(KilnError, match="copilote"):
        apply_machine(UserConfig(), ["agents=copilote"])
    with pytest.raises(KilnError, match="none"):
        parse_assignments(["agents=none,codex"])


def test_a_new_repo_takes_the_machine_s_agents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def asked(*options: str) -> object:
        arguments = cli.build_parser().parse_args(["new", str(tmp_path / "demo"), *options])
        return cli._new_project_request(arguments).answers.get("agents")

    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    monkeypatch.setattr(questions, "ask_essentials", lambda answers: answers)

    assert asked() is None
    save_config(UserConfig(agents=("codex",)))
    assert asked() == ["codex"]
    assert asked("--agents", "claude") is None
    assert asked("--agents", "none") == []


def test_without_an_agent_the_next_steps_are_a_person_s(tmp_path: Path) -> None:
    (tmp_path / ".copier-answers.yml").write_text(
        "name: demo\nbackend: django\nfrontend: nuxt\npodman: false\nagents: []\n"
    )
    request = new.NewProjectRequest(tmp_path, {}, None, should_install=True, should_publish=False)

    lines = new.next_steps(request, tmp_path)

    assert "ion repo score --roadmap" in lines
    assert "claude" not in lines and not any("prompt" in line for line in lines)


def test_doctor_asks_nothing_of_claude_code_to_who_does_not_use_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in ("_tool", "_github", "_container_engine", "_hook_runner", "_kiln_tool"):
        monkeypatch.setattr(doctor, name, lambda *a, name=name, **k: finding_named(name))
    monkeypatch.setattr(doctor, "_claude_plugin", lambda: finding_named("Claude plugin"))
    monkeypatch.setattr(doctor, "_statusline", lambda config: finding_named("status line"))

    def labels(config: UserConfig) -> set[str]:
        return {found.label for found in doctor.workstation_findings(config, None)}

    claude_s = {"Claude plugin", "status line"}
    assert claude_s <= labels(UserConfig(system="linux"))
    assert not claude_s & labels(UserConfig(system="linux", agents=()))


def finding_named(label: str) -> doctor.Finding:
    return doctor.Finding(doctor.Level.OK, label, "")


# --- The roadmap for a person


def finding(rule: str, fix: str, *, confirm: bool = False) -> Finding:
    return Finding(
        rule, f"Title of {rule}", "methods", "fail", "It breaks.", "https://example.com", fix,
        "strict", locations=("a.py:3",), confirm=confirm,
    )  # fmt: skip


def test_the_checklist_reads_without_an_agent() -> None:
    report = Report(
        ".", 80, {}, (),
        (finding("BY-HAND", "by judgment (Claude Code)", confirm=True),
         finding("BY-SCRIPT", "ion repo fix")),
    )  # fmt: skip

    text = "\n".join(plain_roadmap.checklist(report))

    assert "1 to do by hand" in text and "`ion repo fix`: it closes 1 more" in text
    assert "[ ] 1. Title of BY-HAND" in text and "Where: a.py:3" in text
    assert "Done when this passes: ion repo score --rule BY-HAND" in text
    assert "only suspected" in text
    assert "Claude" not in text and "/repo:" not in text


def test_the_score_of_a_repo_without_claude_code_names_no_claude(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "outil.py").write_text("def f(x):\n    return x\n")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    commit(tmp_path, "a")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)

    def shown(*options: str) -> str:
        cli.dispatch(cli.build_parser().parse_args(["score", str(tmp_path), *options]))
        return capsys.readouterr().out

    assert "by judgment (Claude Code)" in shown("--all")
    assert "for Claude" in shown("--roadmap")
    save_config(UserConfig(agents=()))
    assert "Claude" not in shown("--all")
    assert "Claude" not in shown("--roadmap")
