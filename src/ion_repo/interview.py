"""The interview of `ion repo new`: two doors (quick, tailored), then one recap to correct.

Outside a terminal, with `--defaults`, or when the options already say the type (or the stack), the
size and the language, nothing is asked and nothing of the machine is read: the options go to the
template as they are.
"""

import contextlib
import json
import sys
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from ion_score import ui

from ion_repo import palette
from ion_repo import questions as q
from ion_repo.config import load_config, save_config, state_dir
from ion_repo.new import machine_timezone
from ion_repo.profile import ensure_profile, levels_of
from ion_repo.prompting import Prompter, Question, label_of
from ion_repo.recap import correct
from ion_repo.situation import Plan, Situation, has_podman, has_podman_choice, stack_of

DRAFTS = "new-drafts"
# The option that answers a question whose key is not the template's.
ANSWERED_BY: Mapping[str, tuple[str, ...]] = {
    "purpose": ("description",),
    "users": ("size",),
    "workers": ("size",),
    "breaks": ("size",),
    "openness": ("ci_runner", "license"),
    "project_type": q.STACK_KEYS,
    "hosting": ("deploy", "frontend_deploy"),
}


@dataclass
class Interviewer:
    situation: Situation
    prompter: Prompter
    draft: Path

    def ask(self, question: Question) -> None:
        """Asks one question, unless an option or the draft answered it, or it does not apply."""
        replies = self.situation.replies
        if question.key in replies or not self._applies(question.key):
            return
        replies[question.key] = self.prompter.reply(question, self._default(question))
        self.draft.parent.mkdir(parents=True, exist_ok=True)
        self.draft.write_text(json.dumps(replies, ensure_ascii=False), encoding="utf-8")

    def ask_sections(self) -> None:
        for section in q.SECTIONS:
            asked = [question for question in section.questions if self._applies(question.key)]
            if all(question.key in self.situation.replies for question in asked):
                continue
            print(f"\n{ui.paint(section.title, palette.TITLE, bold=True)}")
            if self.prompter.ask("Enter to answer, s to skip for now: ").strip().lower() == "s":
                continue
            if section.questions == (q.BACKEND, q.FRONTEND):
                self._show_advice()
            for question in section.questions:
                self.ask(question)

    def _applies(self, key: str) -> bool:
        given, replies = self.situation.given, self.situation.replies
        if key in given or any(option in given for option in ANSWERED_BY.get(key, ())):
            return False
        if key == "vps_host":
            return replies.get("hosting") == q.VPS
        if key == "contributions":
            return replies.get("openness") == q.PUBLIC
        if key == "podman":
            return has_podman_choice(self.situation.plan().answers)
        return True

    def _default(self, question: Question) -> str:
        answers = self.situation.plan().answers
        if question.key in q.STACK_KEYS:
            return stack_of(answers)[q.STACK_KEYS.index(question.key)]
        if question.key == "podman":
            return q.YES if has_podman(answers) else q.NO
        if question.key == "timezone":
            return machine_timezone()
        if question.key == "language":
            return load_config().language or q.default_language()
        if question.key.startswith("language_"):
            return str(answers.get("language") or q.default_language())
        if question.key == "ci_runner":
            return str(answers.get("ci_runner", question.default))
        return question.default

    def _show_advice(self) -> None:
        if advice := self.situation.plan().advice:
            print(f"  Advised: {advice.backend} + {advice.frontend} ({advice.reason}).")
            if advice.alternatives:
                others = ", ".join(f"{back} + {front}" for back, front in advice.alternatives)
                print(ui.paint(f"  Also possible: {others}.", ui.STONE))


def interview(
    given: dict[str, object],
    *,
    tailored: bool = False,
    defaults: bool = False,
    prompter: Prompter | None = None,
) -> Plan:
    """The options completed by what the person answers."""
    if defaults or not sys.stdin.isatty() or (says_all(given) and not tailored):
        return Plan(dict(given))
    prompter = prompter or Prompter()
    draft = state_dir() / DRAFTS / f"{given['name']}.json"
    situation = Situation(dict(given), resume(draft, prompter))
    interviewer = Interviewer(situation, prompter, draft)
    with kept_on_interruption(draft):
        is_tailored = tailored or situation.replies.get("door") == "tailored"
        if not is_tailored:
            interviewer.ask(q.DOOR)
            is_tailored = situation.replies["door"] == "tailored"
        situation.replies["door"] = "tailored" if is_tailored else "quick"
        situation.levels = levels_of(ensure_profile(load_config(), prompter))
        if is_tailored:
            interviewer.ask_sections()
        else:
            for question in q.QUICK:
                interviewer.ask(question)
        ask_language(interviewer)
        plan = correct(situation, prompter)
    draft.unlink(missing_ok=True)
    return plan


def says_all(given: Mapping[str, object]) -> bool:
    """The options say all that `ion repo new` cannot guess: a script in a terminal is not asked."""
    has_type = any(key in given for key in ("project_type", *q.STACK_KEYS))
    return has_type and "size" in given and "language" in given


def ask_language(interviewer: Interviewer) -> None:
    """Asked once per machine, then kept as the default of the next repos."""
    config = load_config()
    replies = interviewer.situation.replies
    if config.language and "language" not in interviewer.situation.given:
        replies.setdefault("language", config.language)
    interviewer.ask(q.LANGUAGE)
    if not config.language and replies.get("language"):
        save_config(replace(config, language=replies["language"]))
        ui.note("Kept for your next repos (change: ion repo set --global language=…).")


def resume(draft: Path, prompter: Prompter) -> dict[str, str]:
    """The replies of an interview interrupted for the same project, if the person wants them."""
    try:
        saved = json.loads(draft.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return {}
    known = {q.DOOR.key: q.DOOR, **q.BY_KEY}
    replies = {
        key: value
        for key, value in saved.items()
        if key in known and isinstance(value, str) and is_reply(known[key], value)
    }
    said = ", ".join(
        label_of(known[key], value) for key, value in replies.items() if value and key != q.DOOR.key
    )
    if said and prompter.confirm(f"Take up where you stopped? ({said})", default=True):
        return replies
    draft.unlink(missing_ok=True)
    return {}


def is_reply(question: Question, value: str) -> bool:
    """A draft may come from another release: a choice that no longer exists is asked again."""
    return not question.choices or value in ("", *(choice for _, choice in question.choices))


@contextlib.contextmanager
def kept_on_interruption(draft: Path) -> Iterator[None]:
    try:
        yield
    except KeyboardInterrupt, EOFError:
        if draft.is_file():
            print()
            ui.note("Your answers are kept: the same command offers them back.")
        raise KeyboardInterrupt from None
