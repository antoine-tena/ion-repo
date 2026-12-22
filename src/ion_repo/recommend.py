"""The stack advised for a project: by what it is, within what the person knows (to ship) or
wants to learn. Without a profile, the template's own advice (`copier.yml`)."""

from collections.abc import Mapping
from dataclasses import dataclass

from ion_repo.profile import LABELS, LEARN_LEVEL, WELL
from ion_repo.stack import NO_FRAMEWORK

# The stacks ion-repo brings to the top of the grid first (ion-repo#T-133, 17 October 2026); the
# others stay generated and tested as they are, scored by the universal rules only.
COMPLETE_STACKS = frozenset({"django", "nuxt", NO_FRAMEWORK})
# By type of project: the template's advice first, then its alternatives.
STACKS: Mapping[str, tuple[tuple[str, str], ...]] = {
    "app": (
        ("django", "nuxt"),
        ("django", "next"),
        ("django", "vite-react"),
        ("fastapi", "nuxt"),
        ("fastapi", "next"),
    ),
    "api": (("fastapi", "none"), ("django", "none")),
    "site": (("none", "astro"), ("none", "nuxt"), ("none", "next")),
    "dashboard": (("data", "streamlit"), ("data", "dash")),
    "analysis": (("data", "none"),),
    "cli": (("cli", "none"),),
    "desktop": (("none", "tauri"),),
}
DEFAULT_TYPE = "app"
# The boxes of the profile that make a part of a stack known.
KNOWN_BY: Mapping[str, tuple[str, ...]] = {
    "django": ("django",),
    "fastapi": ("fastapi",),
    "nuxt": ("nuxt", "vue"),
    "next": ("nextjs", "react"),
    "vite-react": ("react",),
    "astro": ("astro",),
    "streamlit": ("streamlit",),
    "dash": ("dash",),
    "tauri": ("tauri",),
}


@dataclass(frozen=True)
class Advice:
    backend: str
    frontend: str
    reason: str
    alternatives: tuple[tuple[str, str], ...] = ()


def advised_stack(project_type: str, levels: Mapping[str, str], *, learns: bool = False) -> Advice:
    """The first stack of the type with the most parts at the level wanted; the template's advice
    when none has any."""
    stacks = STACKS.get(project_type, STACKS[DEFAULT_TYPE])
    for level, words in ((LEARN_LEVEL, "you want to learn"), (WELL, "you know")):
        if level == LEARN_LEVEL and not learns:
            continue
        best = max(stacks, key=lambda stack: len(_boxes(stack, levels, level)))
        if boxes := _boxes(best, levels, level):
            names = " and ".join(LABELS[box] for box in boxes)
            return _advice(stacks, best, f"{words} {names}")
    return _advice(stacks, stacks[0], "ion-repo's advice for this type of project")


def _advice(stacks: tuple[tuple[str, str], ...], best: tuple[str, str], reason: str) -> Advice:
    if frozen := [part for part in best if part not in COMPLETE_STACKS]:
        reason += f"; {' and '.join(frozen)}: generated and tested, graded on the common rules only"
    return Advice(*best, reason, tuple(stack for stack in stacks if stack != best))


def _boxes(stack: tuple[str, str], levels: Mapping[str, str], level: str) -> list[str]:
    """One box per part of the stack at this level."""
    found = []
    for part in stack:
        boxes = [box for box in KNOWN_BY.get(part, ()) if levels.get(box) == level]
        found += boxes[:1]
    return found
