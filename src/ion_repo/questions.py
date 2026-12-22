"""The questions of `ion repo new`, asked by `interview.py` and read by `situation.py`.

They are about the person's situation (who uses it, what an outage costs), never about tools. The
choices of `TEMPLATE_QUESTIONS` repeat those of `copier.yml`, which a test keeps in step. Rule: an
answer changes a generated file, or goes to the "Project context" section of `CLAUDE.md`.
"""

import os
from dataclasses import dataclass

from ion_repo.prompting import Question

YES, NO = "yes", "no"
YES_NO = (("Yes", YES), ("No", NO))
ENGLISH, FRENCH = "en", "fr"
LANGUAGES = (("English", ENGLISH), ("Français", FRENCH))
VPS, VERCEL = "vps", "vercel"
SHIP, LEARN = "ship", "learn"
PUBLIC, PRIVATE = "public", "private"

PROJECT_TYPE = Question(
    "project_type",
    "What are you building?",
    (
        ("A full app (API and web interface)", "app"),
        ("An API only", "api"),
        ("A content site (showcase, documentation, blog)", "site"),
        ("A data dashboard", "dashboard"),
        ("A data analysis (notebooks, figures)", "analysis"),
        ("A command-line tool (script, workstation utility)", "cli"),
        ("A desktop app (Windows, macOS)", "desktop"),
    ),
    "app",
)
SIZE = Question(
    "size",
    "How big are the stakes?",
    (
        ("Tiny: a script, a personal tool, a one-off analysis", "tiny"),
        ("Small: a small app or site, one or two people, low stakes", "small"),
        ("Medium: an app in production, real users, several contributors", "medium"),
        ("Large: several teams or services, high stakes", "large"),
    ),
    "small",
)
LANGUAGE = Question("language", "Language of the team?", LANGUAGES, ENGLISH)
BACKEND = Question(
    "backend",
    "Backend?",
    (
        ("Django + Django Ninja (full API, admin, ORM)", "django"),
        ("FastAPI (light API, async)", "fastapi"),
        ("Python data (polars, marimo, Plotly)", "data"),
        ("Python command-line tool (argparse, no server)", "cli"),
        ("Java 25 (Maven, JUnit, no framework)", "java"),
        ("None", "none"),
    ),
    "",
)
FRONTEND = Question(
    "frontend",
    "Frontend?",
    (
        ("Nuxt + Vue (web app)", "nuxt"),
        ("Next.js + React (web app)", "next"),
        ("Astro (content site, static)", "astro"),
        ("Vite + React (single-page app)", "vite-react"),
        ("Tauri + React (desktop app: Rust core, Windows and macOS)", "tauri"),
        ("Streamlit (Python dashboard)", "streamlit"),
        ("Dash (Python dashboard, interactive)", "dash"),
        ("None", "none"),
    ),
    "",
)
CI_RUNNER = Question(
    "ci_runner",
    "Where does the CI of each push run?",
    (
        ("On this machine, with ion repo ci (no GitHub minutes: a private repo)", "local"),
        ("On GitHub (free and unlimited for a public repo)", "github"),
    ),
    "local",
    "Private: a private repo has 2,000 GitHub minutes a month. Public: GitHub's are free.",
)
TEMPLATE_QUESTIONS = (PROJECT_TYPE, SIZE, LANGUAGE, BACKEND, FRONTEND, CI_RUNNER)
# The stack chosen by option: what you are building would only suggest it.
STACK_KEYS = ("backend", "frontend")

DOOR = Question(
    "door",
    "How do you want to start?",
    (
        ("Quick: a few questions, ion-repo picks the rest", "quick"),
        ("Tailored: your profile, your project, every setting (about 5 min)", "tailored"),
    ),
    "quick",
)
PURPOSE = Question(
    "purpose",
    "What is it for, in one sentence?",
    (),
    "",
    "The first line Claude reads: CLAUDE.md, the README and the goal of the backlog.",
)
USERS = Question(
    "users",
    "Who uses it?",
    (("Me", "me"), ("People I know (a team, a club, a client)", "known"), ("The public", "public")),
    "known",
)
WORKERS = Question(
    "workers",
    "Who works on it?",
    (("Alone", "alone"), ("Two or three people", "few"), ("Several teams", "teams")),
    "alone",
)
BREAKS = Question(
    "breaks",
    "If it breaks?",
    (
        ("Nothing serious", "nothing"),
        ("Annoying: people wait or complain", "annoying"),
        ("Serious: money or data lost", "loss"),
    ),
    "annoying",
    "With the two before, it sets the size: how many rules, checks and containers.",
)
OPENNESS = Question(
    "openness",
    "Private, or open source?",
    (("Private", PRIVATE), ("Open source", PUBLIC)),
    PRIVATE,
    "Open source brings the MIT license, CONTRIBUTING.md and the CI on GitHub (free there).",
)
AIM = Question(
    "aim",
    "Is this to ship or to learn?",
    (("To ship: what I know best", SHIP), ("To learn: something new", LEARN)),
    SHIP,
    "It picks the stack, and how much Claude explains.",
)
AUTONOMY = Question(
    "autonomy",
    "How much does Claude decide alone?",
    (
        ("Proposes first, acts on my yes", "propose"),
        ("Acts, then says what it chose", "act"),
        ("Decides everything it can undo", "free"),
    ),
    "act",
)
LANGUAGE_COMMENTS = Question("language_comments", "Language of code comments?", LANGUAGES, "")
LANGUAGE_COMMITS = Question("language_commits", "Language of commit messages?", LANGUAGES, "")
LIFETIME = Question(
    "lifetime",
    "How long should it live?",
    (("Days or weeks", "weeks"), ("A year or two", "years"), ("As long as possible", "long")),
    "",
)
AUDIENCE = Question(
    "audience",
    "How many users in a year?",
    (("Under 100", "100"), ("Under 10,000", "10000"), ("More", "more")),
    "",
)
ALERTED = Question("alerted", "Who is told when it breaks?", (), "")
PERSONAL_DATA = Question(
    "personal_data",
    "Personal data in it?",
    (("None", "none"), ("Names, emails", "ordinary"), ("Health, minors, opinions", "sensitive")),
    "",
)
PAYMENTS = Question("payments", "Does it take payments?", YES_NO, NO)
HOSTING = Question(
    "hosting",
    "Where will it run?",
    (
        ("I don't know yet", "later"),
        ("My own server (VPS: podman, Caddy, backups)", VPS),
        ("Vercel (the front)", VERCEL),
        ("Elsewhere", "elsewhere"),
    ),
    "later",
    "Later is fine: ion repo set deploy=vps brings the same files.",
)
VPS_HOST = Question("vps_host", "SSH connection of the server (user@address)?", (), "")
DOMAIN = Question("domain", "Domain name of the site?", (), "")
BUDGET = Question("budget", "Monthly budget for hosting and services?", (), "")
BACKUPS = Question("backups", "What must be restored after a disaster, and how fast?", (), "")
CONTRIBUTIONS = Question("contributions", "Do you want contributions from outside?", YES_NO, YES)
PODMAN = Question(
    "podman",
    "Podman containers (database, image)?",
    YES_NO,
    "",
    "Advised from the medium size: the same database and image as in production.",
)
SERENA = Question(
    "serena",
    "Serena, symbol navigation for Claude?",
    YES_NO,
    NO,
    "Pays off from thousands of files; costs more than it brings before.",
)
COMPACT_WINDOW = Question(
    "compact_window",
    "When does Claude Code compact a conversation?",
    (("At 200,000 tokens", "200000"), ("At 400,000", "400000"), ("At 1,000,000", "1000000")),
    "400000",
    "Every message reads the whole conversation again: a long one costs more.",
)
STATUSLINE_CI = Question("statusline_ci", "Show the CI in Claude's status line?", YES_NO, YES)
TIMEZONE = Question(
    "timezone", "Time zone of its dates (IANA name)?", (), "", "This machine's by default."
)


@dataclass(frozen=True)
class Section:
    title: str
    questions: tuple[Question, ...]


QUICK = (PROJECT_TYPE, PURPOSE, USERS, WORKERS, BREAKS, OPENNESS)
SECTIONS = (
    Section("You", (AIM, AUTONOMY, LANGUAGE, LANGUAGE_COMMENTS, LANGUAGE_COMMITS)),
    Section("The project", (PURPOSE, PROJECT_TYPE, LIFETIME)),
    Section("People", (USERS, AUDIENCE, WORKERS)),
    Section("Risks", (BREAKS, ALERTED, PERSONAL_DATA, PAYMENTS)),
    Section("The stack", (BACKEND, FRONTEND)),
    Section("Operations", (HOSTING, VPS_HOST, DOMAIN, BUDGET, BACKUPS)),
    Section("Openness", (OPENNESS, CONTRIBUTIONS)),
    Section(
        "ion-repo's settings",
        (PODMAN, SERENA, COMPACT_WINDOW, CI_RUNNER, STATUSLINE_CI, TIMEZONE),
    ),
)
BY_KEY = {q.key: q for s in SECTIONS for q in s.questions} | {SIZE.key: SIZE}


def default_language() -> str:
    return FRENCH if os.environ.get("LANG", "").startswith("fr") else LANGUAGE.default
