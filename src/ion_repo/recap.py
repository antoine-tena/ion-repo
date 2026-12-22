"""The recap of `ion repo new`: what was chosen for the person, a number per line to change it."""

import zoneinfo

from ion_score import ui

from ion_repo import questions as q
from ion_repo.prompting import Prompter, Question, label_of
from ion_repo.situation import (
    Plan,
    Situation,
    has_podman,
    has_podman_choice,
    problem,
    size_from,
    stack_of,
    tree,
)

Line = tuple[str, str, Question]


def correct(situation: Situation, prompter: Prompter) -> Plan:
    """Shows the recap until Enter; a number asks its question again."""
    while True:
        plan = situation.plan()
        lines = recap_lines(situation, plan)
        show(lines, plan)
        reply = prompter.ask("Enter to generate, a number to change: ").strip()
        if not reply:
            if not (refusal := problem(plan.answers)):
                return plan
            ui.error(refusal)
        if reply.isdecimal() and 1 <= int(reply) <= len(lines):
            change(situation, lines[int(reply) - 1][2], prompter)


def change(situation: Situation, question: Question, prompter: Prompter) -> None:
    """The new reply replaces the option or the deduction it corrects."""
    current = current_value(situation, question.key)
    while True:
        reply = prompter.reply(question, current)
        if question is not q.TIMEZONE or reply in zoneinfo.available_timezones():
            break
        print("An IANA name, such as Europe/Paris or UTC.")
    option = "description" if question is q.PURPOSE else question.key
    situation.given.pop(option, None)
    if question is q.PROJECT_TYPE and reply != current:
        for key in q.STACK_KEYS:  # the stack follows what is built
            situation.given.pop(key, None)
            situation.replies.pop(key, None)
    situation.replies[question.key] = reply


def current_value(situation: Situation, key: str) -> str:
    answers = situation.plan().answers
    if key in q.STACK_KEYS:
        return stack_of(answers)[q.STACK_KEYS.index(key)]
    if key == "podman":
        return q.YES if has_podman(answers) else q.NO
    if key == "purpose":
        return str(answers.get("description", ""))
    if key in situation.replies:
        return situation.replies[key]
    value = answers.get(key, q.BY_KEY[key].default)
    return {True: q.YES, False: q.NO}[value] if isinstance(value, bool) else str(value)


def recap_lines(situation: Situation, plan: Plan) -> list[Line]:
    """What changes the repo first, then the other replies, each with the question behind it."""
    answers = plan.answers
    lines: list[Line] = [("For", str(answers.get("description") or "not said"), q.PURPOSE)]
    if not answers.get("claude_plugin") and not answers.get("fleet"):
        lines += [
            ("Type", _said(situation, q.PROJECT_TYPE), q.PROJECT_TYPE),
            ("Backend", _said(situation, q.BACKEND), q.BACKEND),
            ("Frontend", _said(situation, q.FRONTEND), q.FRONTEND),
        ]
    size = str(answers.get("size", q.SIZE.default))
    if size == size_from(situation.replies):
        keys = (q.USERS, q.WORKERS, q.BREAKS)
        size += f" ({'; '.join(_said(situation, question) for question in keys)})"
    lines.append(("Size", size, q.SIZE))
    if has_podman_choice(answers):
        lines.append(("Podman", _said(situation, q.PODMAN), q.PODMAN))
    openness = "Open source, MIT license" if plan.is_open_source else "Private"
    lines += [
        ("Openness", openness, q.OPENNESS),
        ("CI", _said(situation, q.CI_RUNNER), q.CI_RUNNER),
        ("Language", _said(situation, q.LANGUAGE), q.LANGUAGE),
    ]
    shown = {question.key for _, _, question in lines} | {"users", "workers", "breaks", "door"}
    return lines + [
        (q.BY_KEY[key].prompt.rstrip("?"), label_of(q.BY_KEY[key], value), q.BY_KEY[key])
        for key, value in situation.replies.items()
        if key not in shown
    ]


def _said(situation: Situation, question: Question) -> str:
    return label_of(question, current_value(situation, question.key))


def show(lines: list[Line], plan: Plan) -> None:
    print(f"\n{ui.paint('Your project', bold=True)}")
    width = max(len(label) for label, _, _ in lines)
    for number, (label, value, _) in enumerate(lines, start=1):
        print(f"  {ui.paint(f'{number:>2}', ui.FIRE)}  {label:<{width}}  {value}")
    if plan.advice:
        print(ui.paint(f"  Stack: {plan.advice.reason}.", ui.STONE))
    print(ui.paint(f"  Generates: {tree(plan)}", ui.STONE))
