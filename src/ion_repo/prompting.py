"""The prompts of `ion repo new` and of the profile: a numbered menu, a line of text, checkboxes.

Every prompt takes Enter (its default) and `?` ("I don't know": the default too, its reason said).
The checkboxes are questionary's (it comes with Copier) in a real terminal, else a typed `1,3,5`.
"""

import os
import sys
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass

from ion_score import ui

from ion_repo import palette

Ask = Callable[[str], str]
UNSURE = "?"
SKIP_LABEL = "not said"


@dataclass(frozen=True)
class Question:
    key: str
    prompt: str
    choices: tuple[tuple[str, str], ...]  # (label, value); none: a line of text
    default: str  # empty: left unsaid
    why: str = ""  # what its answer changes, or why this default


class Prompter:
    """Asks on the terminal; `ask` replaces `input` in the tests, and turns the checkboxes off."""

    def __init__(self, ask: Ask | None = None) -> None:
        self.ask: Ask = ask or input
        self.has_checkboxes = (
            ask is None and sys.stdout.isatty() and os.environ.get("TERM", "dumb") != "dumb"
        )

    def reply(self, question: Question, default: str | None = None) -> str:
        chosen = question.default if default is None else default
        if question.choices:
            return choose(question, chosen, self.ask)
        return self.text(question, chosen)

    def text(self, question: Question, default: str) -> str:
        _title(question)
        reply = " ".join(self.ask(f"[{default or 'Enter to skip'}]: ").split())
        return default if reply in ("", UNSURE) else reply

    def confirm(self, prompt: str, *, default: bool) -> bool:
        reply = self.ask(f"{prompt} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
        return default if not reply else reply.startswith("y")

    def tick(
        self, title: str, options: Sequence[tuple[str, str]], ticked: Collection[str] = ()
    ) -> list[str]:
        """The values ticked, in the order of the options."""
        if self.has_checkboxes:
            return _checkboxes(title, options, ticked)
        print(f"\n{ui.paint(title, bold=True)}")
        for number, (label, value) in enumerate(options, start=1):
            box = "[x]" if value in ticked else "[ ]"
            print(f"  {ui.paint(str(number), palette.CHOICE)}  {box} {label}")
        return self._typed_ticks(options, ticked)

    def _typed_ticks(
        self, options: Sequence[tuple[str, str]], ticked: Collection[str]
    ) -> list[str]:
        while True:
            reply = self.ask("Numbers (1,3,5), 0 for none [Enter: as ticked]: ").strip()
            if not reply:
                return [value for _, value in options if value in ticked]
            numbers = reply.replace(",", " ").split()
            if all(n.isdecimal() and int(n) <= len(options) for n in numbers):
                kept = {int(n) for n in numbers}
                return [v for index, (_, v) in enumerate(options, start=1) if index in kept]
            print(f"Numbers from 1 to {len(options)}, separated by commas.")


def _checkboxes(
    title: str, options: Sequence[tuple[str, str]], ticked: Collection[str]
) -> list[str]:
    import questionary  # comes with copier

    boxes = [
        questionary.Choice(label, value=value, checked=value in ticked) for label, value in options
    ]
    print()
    chosen: list[str] = questionary.checkbox(title, choices=boxes).unsafe_ask()
    return chosen


def _title(question: Question) -> None:
    print(f"\n{ui.paint(question.prompt, bold=True)}")
    if question.why:
        print(ui.paint(f"  {question.why}", ui.STONE))


def choose(question: Question, default: str, ask: Ask = input) -> str:
    """A numbered menu; Enter takes the default, a number or a value picks a choice."""
    values = [value for _, value in question.choices]
    _title(question)
    for number, (label, value) in enumerate(question.choices, start=1):
        mark = ui.paint("  (default)", ui.STONE) if value == default else ""
        print(f"  {ui.paint(str(number), palette.CHOICE)}  {label}{mark}")
    shown = values.index(default) + 1 if default in values else SKIP_LABEL
    while True:
        reply = ask(f"Choice [{shown}]: ").strip().lower()
        if not reply:
            return default
        if reply == UNSURE:
            print(ui.paint(f"  ion-repo takes: {label_of(question, default)}", ui.STONE))
            return default
        if reply.isdecimal() and 1 <= int(reply) <= len(values):
            return values[int(reply) - 1]
        if reply in values:
            return reply
        print(f"A number from 1 to {len(values)}, or one of: {', '.join(values)}.")


def label_of(question: Question, value: object) -> str:
    """How a choice reads in the recap: its label, without the explanation after it."""
    labels = {choice: label for label, choice in question.choices}
    return labels.get(str(value), str(value) or SKIP_LABEL)
