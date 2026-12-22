"""The person's profile: what they know well, a little, or want to learn, and whether they code.

Kept on the machine (`~/.config/ion-repo/config.toml`), never in a repo: a team's repo is not one
person's habits. Asked once, at `ion repo install` or the first `ion repo new`; changed by
`ion repo set profile`. `ion repo new` reads it to advise a stack, Claude Code reads it as a
user rule (`~/.claude/rules/ion-repo-profile.md`), in every session of this machine.
"""

import sys
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from ion_score import ui
from ion_score.gap_report import issue_link

from ion_repo.config import UserConfig, config_path, save_config
from ion_repo.prompting import Prompter
from ion_repo.shell import KilnError
from ion_repo.statusline import claude_settings_path

WELL, LITTLE, LEARN_LEVEL = "well", "little", "learn"
LEVELS = (WELL, LITTLE, LEARN_LEVEL)
RULE_NAME = "ion-repo-profile.md"


@dataclass(frozen=True)
class Group:
    title: str
    boxes: tuple[tuple[str, str], ...]  # (label, key)


LANGUAGES = Group(
    "Languages you use, or want to learn?",
    (
        ("Python", "python"),
        ("TypeScript, JavaScript", "typescript"),
        ("Java", "java"),
        ("Rust", "rust"),
        ("Go", "go"),
        ("PHP", "php"),
        ("Ruby", "ruby"),
        ("C#", "csharp"),
        ("Kotlin", "kotlin"),
    ),
)
# The frameworks of the ticked languages only.
FRAMEWORKS: Mapping[str, tuple[tuple[str, str], ...]] = {
    "python": (
        ("Django", "django"),
        ("FastAPI", "fastapi"),
        ("Streamlit", "streamlit"),
        ("Dash", "dash"),
    ),
    "typescript": (
        ("Vue", "vue"),
        ("Nuxt", "nuxt"),
        ("React", "react"),
        ("Next.js", "nextjs"),
        ("Astro", "astro"),
        ("Svelte, SvelteKit", "svelte"),
        ("Angular", "angular"),
        ("Hono", "hono"),
    ),
    "java": (("Spring", "spring"),),
    "rust": (("Tauri", "tauri"), ("Axum", "axum")),
    "php": (("Laravel", "laravel"), ("Symfony", "symfony")),
    "ruby": (("Rails", "rails"),),
    "csharp": (("ASP.NET", "aspnet"),),
}
TOOLS = (
    Group(
        "Databases?",
        (
            ("PostgreSQL", "postgresql"),
            ("MySQL, MariaDB", "mysql"),
            ("SQLite", "sqlite"),
            ("MongoDB", "mongodb"),
        ),
    ),
    Group(
        "JavaScript package managers?",
        (("pnpm", "pnpm"), ("npm", "npm"), ("Yarn", "yarn"), ("Bun", "bun")),
    ),
    Group("Container engines?", (("Podman", "podman"), ("Docker", "docker"))),
)
LABELS: Mapping[str, str] = {
    key: label
    for boxes in (LANGUAGES.boxes, *FRAMEWORKS.values(), *(group.boxes for group in TOOLS))
    for label, key in boxes
}
# Languages and frameworks ion-repo has no template for yet: ticking one offers to ask for it.
NOT_GENERATED = frozenset(
    {"go", "php", "ruby", "csharp", "kotlin", "svelte", "angular", "hono", "spring", "axum"}
    | {"laravel", "symfony", "rails", "aspnet"}
)
# What a repo's stack says its author uses.
BOXES_OF_STACK: Mapping[str, tuple[str, ...]] = {
    "django": ("python", "django"),
    "fastapi": ("python", "fastapi"),
    "data": ("python",),
    "cli": ("python",),
    "java": ("java",),
    "nuxt": ("typescript", "nuxt"),
    "next": ("typescript", "nextjs"),
    "astro": ("typescript", "astro"),
    "vite-react": ("typescript", "react"),
    "tauri": ("rust", "tauri"),
    "streamlit": ("python", "streamlit"),
    "dash": ("python", "dash"),
}


def levels_of(config: UserConfig) -> dict[str, str]:
    return dict(config.profile or ())


def parse_levels(value: str) -> tuple[tuple[str, str], ...]:
    """`python:well,vue:learn`; a box without a level is known well."""
    levels = {}
    for item in filter(None, (part.strip() for part in value.split(","))):
        box, _, level = item.partition(":")
        if box not in LABELS or (level or WELL) not in LEVELS:
            raise KilnError(
                f'profile: "{item}" is not <box>:{"|".join(LEVELS)}, boxes: {", ".join(LABELS)}'
            )
        levels[box] = level or WELL
    return tuple(levels.items())


def show_levels(levels: Mapping[str, str]) -> str:
    return ",".join(f"{box}:{level}" for box, level in levels.items())


def seen_stacks(code_dir: Path) -> Counter[str]:
    """How many repos of the code folder use each framework: what the boxes start ticked with."""
    from ion_repo import fleet
    from ion_repo.stack import load_stack

    if not code_dir.is_dir():
        return Counter()
    stacks = [load_stack(repo.root) for repo in fleet.find_repos(code_dir)]
    parts = [part for stack in stacks for part in {stack.backend, stack.frontend}]
    return Counter(part for part in parts if part in BOXES_OF_STACK)


def ask_levels(prompter: Prompter, config: UserConfig) -> dict[str, str]:
    """The boxes ticked, group by group, then the level of each."""
    known = levels_of(config)
    ticked = set(known)
    if not known and (seen := seen_stacks(config.code_dir)):
        repos = ", ".join(f"{count} {name}" for name, count in seen.most_common())
        ui.note(f"Ticked from the repos of {config.code_dir}: {repos}.")
        ticked = {box for name in seen for box in BOXES_OF_STACK[name]}
    boxes = prompter.tick(LANGUAGES.title, LANGUAGES.boxes, ticked)
    if frameworks := [box for name in boxes for box in FRAMEWORKS.get(name, ())]:
        boxes += prompter.tick("Frameworks?", frameworks, ticked)
    for group in TOOLS:
        boxes += prompter.tick(group.title, group.boxes, ticked)
    if not boxes:
        return {}
    well = [box for box in boxes if known.get(box, WELL) == WELL]
    well = prompter.tick("Which do you know well?", _options(boxes), well)
    rest = [box for box in boxes if box not in well]
    wanted = [box for box in rest if known.get(box) == LEARN_LEVEL]
    learn = prompter.tick("Which do you want to learn?", _options(rest), wanted) if rest else []
    return {b: WELL if b in well else LEARN_LEVEL if b in learn else LITTLE for b in boxes}


def _options(boxes: list[str]) -> list[tuple[str, str]]:
    return [(LABELS[box], box) for box in boxes]


def ask_profile(config: UserConfig, prompter: Prompter | None = None) -> UserConfig:
    """`ion repo set profile`: the whole profile asked, saved, and written for Claude."""
    prompter = prompter or Prompter()
    developer = prompter.confirm(
        "Are you a developer? (no: Claude explains in plain words and decides the technical part)",
        default=config.developer is not False,
    )
    levels = ask_levels(prompter, config)
    updated = replace(config, developer=developer, profile=tuple(levels.items()))
    save_config(updated)
    ui.note(write_rule(updated))
    ui.note(f"Profile saved in {config_path()} (change: ion repo set profile).")
    for box in levels:
        if box in NOT_GENERATED:
            link = issue_link(f"Stack wanted: {LABELS[box]}", "Asked from the profile.")
            ui.note(f"{LABELS[box]}: no template yet. Ask for it: {link}")
    return updated


def ensure_profile(config: UserConfig, prompter: Prompter | None = None) -> UserConfig:
    """Offered once per machine; a no is kept as an empty profile, never asked again."""
    if config.profile is not None or not sys.stdin.isatty():
        return config
    prompter = prompter or Prompter()
    offer = "Say once what you know, so the advice fits you (1 min)?"
    if prompter.confirm(f"\n{offer}", default=True):
        return ask_profile(config, prompter)
    updated = replace(config, profile=())
    save_config(updated)
    ui.note("Later, when you want: ion repo set profile.")
    return updated


def rule_path() -> Path:
    return claude_settings_path().parent / "rules" / RULE_NAME


def rule_text(config: UserConfig) -> str:
    """The profile as Claude reads it; empty when it says nothing."""
    levels = levels_of(config)
    lines = []
    if config.developer is False:
        lines.append(
            "- Not a developer: explain in plain words, make the technical choices yourself and "
            "say them in one line."
        )
    for level, words in (
        (WELL, "Knows well (be brief there)"),
        (LITTLE, "Knows a little (explain what is not obvious)"),
        (LEARN_LEVEL, "Wants to learn (explain each choice)"),
    ):
        if names := [LABELS[box] for box, known in levels.items() if known == level]:
            lines.append(f"- {words}: {'; '.join(names)}.")
    if not lines:
        return ""
    title = "# The user's profile (written by `ion repo set profile`, never by hand)"
    return "\n".join([title, "", *lines, ""])


def write_rule(config: UserConfig, path: Path | None = None) -> str:
    """Writes the user rule, or removes it when the profile says nothing; returns what was done."""
    path = path or rule_path()
    if text := rule_text(config):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return f"Claude reads your profile in {path}."
    path.unlink(missing_ok=True)
    return "Your profile says nothing to Claude: no rule written."
