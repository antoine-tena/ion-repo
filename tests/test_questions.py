"""What `ion repo new` asks, what it deduces, and that nothing changes where nothing is asked."""

import io
import json
import sys
from collections.abc import Callable
from pathlib import Path

import jinja2
import pytest
import yaml

from ion_repo import adopt, cli, interview, questions, recommend, situation
from ion_repo.config import UserConfig, load_config, save_config, state_dir
from ion_repo.interview import interview as run_interview
from ion_repo.prompting import Prompter, Question, choose
from ion_repo.shell import KilnError
from ion_repo.situation import Plan, Situation, size_from

COPIER = yaml.safe_load((Path(__file__).parents[1] / "copier.yml").read_text())
DECLINED = UserConfig(language="en", profile=())


def typing(*replies: str) -> tuple[Prompter, list[str]]:
    """A prompter fed with these replies, and the prompts it showed."""
    given, asked = iter(replies), []

    def ask(prompt: str) -> str:
        asked.append(prompt)
        reply = next(given)
        if reply == "^C":
            raise KeyboardInterrupt
        return reply

    return Prompter(ask), asked


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setenv("LANG", "en_US.UTF-8")


@pytest.mark.parametrize("question", questions.TEMPLATE_QUESTIONS, ids=lambda q: q.key)
def test_the_choices_are_those_of_the_template(question: Question) -> None:
    declared = COPIER[question.key]

    assert tuple(declared["choices"].items()) == question.choices
    if question.default:
        assert declared["default"] == question.default


@pytest.mark.parametrize("project_type", recommend.STACKS)
def test_the_first_stack_of_a_type_is_the_template_s_advice(project_type: str) -> None:
    advised = [
        jinja2.Template(COPIER[key]["default"]).render(project_type=project_type).strip()
        for key in questions.STACK_KEYS
    ]

    assert list(recommend.STACKS[project_type][0]) == advised


@pytest.mark.parametrize("size", [value for _, value in questions.SIZE.choices])
@pytest.mark.parametrize("backend", [value for _, value in questions.BACKEND.choices])
@pytest.mark.parametrize("frontend", [value for _, value in questions.FRONTEND.choices])
def test_the_recap_knows_the_template_s_podman_default(
    size: str, backend: str, frontend: str
) -> None:
    answers = {"size": size, "backend": backend, "frontend": frontend}
    default = jinja2.Template(COPIER["podman"]["default"]).render(**answers)

    assert situation.has_podman(answers) is (default == "True")


def test_enter_takes_the_default_and_a_number_or_a_value_picks(
    capsys: pytest.CaptureFixture[str],
) -> None:
    ask = typing("", "3", "large", "9", "tiny", "?")[0].ask

    assert choose(questions.SIZE, "small", ask) == "small"
    assert choose(questions.SIZE, "small", ask) == "medium"
    assert choose(questions.SIZE, "small", ask) == "large"
    assert choose(questions.SIZE, "small", ask) == "tiny"
    assert "A number from 1 to 4" in capsys.readouterr().out
    assert choose(questions.SIZE, "small", ask) == "small"  # "I don't know"
    assert "ion-repo takes: Small" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("users", "workers", "breaks", "size"),
    [
        ("me", "alone", "nothing", "tiny"),
        ("me", "alone", "annoying", "small"),
        ("known", "alone", "annoying", "small"),
        ("public", "alone", "nothing", "small"),
        ("public", "few", "annoying", "medium"),
        ("me", "alone", "loss", "medium"),
        ("known", "teams", "nothing", "large"),
    ],
)
def test_the_size_comes_from_three_concrete_answers(
    users: str, workers: str, breaks: str, size: str
) -> None:
    assert size_from({"users": users, "workers": workers, "breaks": breaks}) == size
    assert size_from({"users": users, "workers": workers}) is None


# --- Where nothing is asked: the options reach the template as they are.


def requested(*options: str) -> Plan:
    request = cli._new_project_request(cli.build_parser().parse_args(["new", "demo", *options]))
    return Plan(request.answers, request.context, request.is_open_source)


@pytest.fixture
def machine_with_a_profile() -> None:
    save_config(UserConfig(language="fr", developer=False, profile=(("react", "well"),)))


@pytest.mark.usefixtures("machine_with_a_profile")
@pytest.mark.parametrize(
    ("options", "answers"),
    [
        ([], {}),
        (["--tailored"], {}),
        (["--type", "app"], {"project_type": "app"}),
        (
            ["--data", "size=medium", "--data", "podman=false", "--goal", "Ship"],
            {"size": "medium", "podman": False, "north_star": "Ship"},
        ),
        (
            ["--backend", "none", "--frontend", "none"],
            {"backend": "none", "frontend": "none", "claude_plugin": True, "plugin_root": True},
        ),
    ],
)
def test_outside_a_terminal_the_options_alone_make_the_answers(
    monkeypatch: pytest.MonkeyPatch, options: list[str], answers: dict[str, object]
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO())

    assert requested(*options) == Plan({"name": "demo", **answers})


@pytest.mark.usefixtures("terminal", "machine_with_a_profile")
@pytest.mark.parametrize(
    "options",
    [
        ["--defaults"],
        ["--size", "small", "--type", "app", "--language", "en"],
        ["--size", "small", "--backend", "fastapi", "--data", "language=fr"],
    ],
)
def test_in_a_terminal_defaults_or_complete_options_ask_nothing(
    monkeypatch: pytest.MonkeyPatch, options: list[str]
) -> None:
    def refuse(prompt: str) -> str:
        raise AssertionError(prompt)

    in_terminal = [requested(*options)]
    monkeypatch.setattr("builtins.input", refuse)
    in_terminal.append(requested(*options))
    monkeypatch.setattr(sys, "stdin", io.StringIO())

    assert in_terminal == [requested(*options)] * 2
    assert in_terminal[0].context == ()


def test_the_former_all_questions_is_read_as_tailored(capsys: pytest.CaptureFixture[str]) -> None:
    modern = cli.modernize(["new", "demo", "--all-questions"])

    assert cli.build_parser().parse_args(modern).tailored is True
    assert "`--all-questions` is now `--tailored`" in capsys.readouterr().err


# --- The quick door.


@pytest.mark.usefixtures("terminal")
def test_enter_everywhere_gives_the_defaults_of_before() -> None:
    save_config(UserConfig(profile=()))
    prompter, _ = typing(*[""] * 9)  # door, six questions, language, recap

    plan = run_interview({"name": "demo"}, prompter=prompter)

    assert plan.answers == {
        "name": "demo",
        "project_type": "app",
        "backend": "django",
        "frontend": "nuxt",
        "size": "small",
        "language": "en",
    }
    assert load_config().language == "en"  # asked once for the machine


@pytest.mark.usefixtures("terminal")
def test_the_purpose_the_size_and_open_source_reach_the_template() -> None:
    save_config(DECLINED)
    prompter, _ = typing("", "app", "Book  a room.", "public", "few", "loss", "public", "")

    plan = run_interview({"name": "demo"}, prompter=prompter)

    assert plan.answers["description"] == "Book a room."
    assert plan.answers["north_star"] == "Book a room"
    assert plan.answers["size"] == "medium"
    assert (plan.answers["license"], plan.answers["ci_runner"]) == ("MIT", "github")
    assert plan.is_open_source
    assert "Used by: The public." in plan.context


@pytest.mark.usefixtures("terminal")
def test_an_option_is_never_asked_again() -> None:
    save_config(DECLINED)
    given = {"name": "demo", "backend": "fastapi", "size": "large", "description": "D", "goal": 1}
    prompter, asked = typing("", "", "")  # door, openness, recap

    plan = run_interview(given, prompter=prompter)

    assert plan.answers == {**given, "language": "en"}
    assert len(asked) == 3


@pytest.mark.usefixtures("terminal")
def test_a_number_of_the_recap_changes_its_line() -> None:
    save_config(DECLINED)
    # Recap: 2 is the type (the stack follows), 5 the size, then a stack the template refuses.
    changes = ["2", "site", "5", "large", "4", "none", "", "4", "nuxt", ""]
    prompter, _ = typing(*[""] * 7, *changes)

    plan = run_interview({"name": "demo"}, prompter=prompter)

    assert plan.answers["project_type"] == "site"
    assert (plan.answers["backend"], plan.answers["frontend"]) == ("none", "nuxt")
    assert plan.answers["size"] == "large"


@pytest.mark.usefixtures("terminal")
def test_an_interrupted_interview_is_offered_back(capsys: pytest.CaptureFixture[str]) -> None:
    save_config(DECLINED)
    prompter, _ = typing("", "api", "Count birds", "^C")
    with pytest.raises(KeyboardInterrupt):
        run_interview({"name": "demo"}, prompter=prompter)
    assert "Your answers are kept" in capsys.readouterr().out

    prompter, asked = typing("y", *[""] * 5)  # users, workers, breaks, openness, recap
    plan = run_interview({"name": "demo"}, prompter=prompter)

    assert "Count birds" in asked[0]
    assert plan.answers["project_type"] == "api"
    assert plan.answers["description"] == "Count birds"
    assert not list((state_dir() / interview.DRAFTS).iterdir())


@pytest.mark.usefixtures("terminal")
def test_a_draft_of_another_release_never_blocks() -> None:
    draft = state_dir() / interview.DRAFTS / "demo.json"
    draft.parent.mkdir(parents=True)
    draft.write_text(json.dumps({"project_type": "gone", "former": "x", "users": 3}))

    assert interview.resume(draft, typing()[0]) == {}
    draft.write_text("{")
    assert interview.resume(draft, typing()[0]) == {}


# --- The tailored door.


@pytest.mark.usefixtures("terminal")
def test_every_section_can_be_skipped() -> None:
    save_config(DECLINED)
    prompter, _ = typing(*["s"] * len(questions.SECTIONS), "")

    plan = run_interview({"name": "demo"}, tailored=True, prompter=prompter)

    assert plan == Plan({"name": "demo", "language": "en"})


@pytest.mark.usefixtures("terminal")
def test_the_tailored_door_with_enter_everywhere_changes_no_setting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    save_config(DECLINED)
    monkeypatch.setenv("TZ", "Europe/Paris")
    prompter, asked = typing("tailored", *[""] * 60)

    plan = run_interview({"name": "demo"}, prompter=prompter)

    assert len(asked) == 1 + len(questions.SECTIONS) + 28 + 1  # door, sections, questions, recap
    defaults = {key: COPIER[key]["default"] for key in ("serena", "compact_window", "ci_runner")}
    assert plan.answers == {
        "name": "demo",
        "project_type": "app",
        "backend": "django",
        "frontend": "nuxt",
        "size": "small",
        "language": "en",
        "podman": False,
        "statusline_ci": True,
        "timezone": "Europe/Paris",
        **defaults,
    }


def planned(given: dict[str, object] | None = None, **replies: str) -> Plan:
    return Situation({"name": "demo", **(given or {})}, replies).plan()


SAMPLE_TEXT = "Some text"
FILE_ANSWERS: dict[str, Callable[[Plan, str], bool]] = {
    "door": lambda plan, value: True,  # which questions, nothing else
    "purpose": lambda plan, value: plan.answers["description"] == value,
    "openness": lambda plan, value: plan.is_open_source is (value == questions.PUBLIC),
    "vps_host": lambda plan, value: plan.answers["vps_host"] == value,
    "language_comments": lambda plan, value: plan.answers.get("language_comments", "en") == value,
    "language_commits": lambda plan, value: plan.answers.get("language_commits", "en") == value,
}
NOT_YET = {("hosting", "later")}


def test_no_answer_is_lost() -> None:
    """The rule of the questionnaire: an answer changes the template's, or is told to Claude."""
    base = {"project_type": "app", "language": "en", "hosting": questions.VPS}
    for question in questions.BY_KEY.values():
        if question is questions.PODMAN:
            base = {"project_type": "app", "language": "en"}  # a server decides it
        for value in [value for _, value in question.choices] or [SAMPLE_TEXT]:
            if (question.key, value) in NOT_YET:
                continue
            plan = planned(None, **{**base, question.key: value})
            if check := FILE_ANSWERS.get(question.key):
                assert check(plan, value), question.key
                continue
            kept = str(plan.answers.get(question.key)).lower()
            without = planned(None, **{k: v for k, v in base.items() if k != question.key})
            is_answer = kept in (value.lower(), str(value == questions.YES).lower())
            assert (
                is_answer or plan.answers != without.answers or plan.context != without.context
            ), (question.key, value)


def test_a_server_brings_its_containers_and_addresses() -> None:
    answers = planned(
        project_type="app", hosting="vps", vps_host="root@192.0.2.1", domain="demo.org"
    ).answers

    assert (answers["deploy"], answers["podman"]) == ("vps", True)
    assert (answers["site_url"], answers["api_domain"]) == ("https://demo.org", "api.demo.org")


def test_a_hosting_the_template_cannot_set_up_is_told_to_claude() -> None:
    plan = planned(project_type="site", hosting="vps", domain="demo.org")

    assert "deploy" not in plan.answers
    assert any("a VPS, which ion-repo does not set up" in line for line in plan.context)
    assert "Domain: demo.org." in plan.context


def test_a_language_apart_for_commits_turns_the_custom_languages_on() -> None:
    same = planned(language="fr", language_commits="fr", language_comments="fr").answers
    apart = planned(language="fr", language_commits="en", language_comments="fr").answers

    assert same == {"name": "demo", "language": "fr"}
    assert (apart["language_custom"], apart["language_commits"]) == (True, "en")
    assert "language_comments" not in apart


@pytest.mark.parametrize(
    ("levels", "learns", "stack"),
    [
        ({}, False, ("django", "nuxt")),
        ({"react": "well"}, False, ("django", "next")),
        ({"react": "well", "nuxt": "little"}, False, ("django", "next")),
        ({"fastapi": "well", "nextjs": "well"}, False, ("fastapi", "next")),
        ({"react": "well", "nuxt": "learn"}, True, ("django", "nuxt")),
        ({"react": "well"}, True, ("django", "next")),
        ({"react": "learn"}, False, ("django", "nuxt")),
    ],
)
def test_the_stack_fits_what_the_person_knows_or_wants_to_learn(
    levels: dict[str, str], learns: bool, stack: tuple[str, str]
) -> None:
    advice = recommend.advised_stack("app", levels, learns=learns)

    assert (advice.backend, advice.frontend) == stack
    assert stack not in advice.alternatives
    assert ("graded on the common rules only" in advice.reason) is (stack != ("django", "nuxt"))


# --- A folder that already holds code.


@pytest.mark.usefixtures("terminal")
def test_a_repo_with_code_is_offered_adoption(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".git").mkdir()
    adopted: list[tuple[Path, str]] = []
    monkeypatch.setattr(
        adopt, "adopt_project", lambda root, *, size, template: adopted.append((root, size))
    )
    arguments = cli.build_parser().parse_args(["new", str(tmp_path)])

    monkeypatch.setattr("builtins.input", lambda prompt: "")
    assert cli._adopts_instead(arguments) is True
    assert adopted == [(tmp_path, adopt.DEFAULT_SIZE)]

    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    with pytest.raises(KilnError, match="already exists and is not empty"):
        cli._adopts_instead(arguments)


@pytest.mark.usefixtures("terminal")
def test_files_outside_git_are_committed_before_an_adoption(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("")

    with pytest.raises(KilnError, match="commit them in a git repo"):
        cli._adopts_instead(cli.build_parser().parse_args(["new", str(tmp_path)]))


def test_outside_a_terminal_a_folder_with_code_is_left_to_the_usual_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "main.py").write_text("")
    monkeypatch.setattr(sys, "stdin", io.StringIO())

    assert not cli._adopts_instead(cli.build_parser().parse_args(["new", str(tmp_path)]))
