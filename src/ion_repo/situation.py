"""From the replies of `ion repo new` to what it generates: the template's answers, and the lines
of context for `CLAUDE.md`. No question is asked here, so a changed reply is just read again."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from ion_repo import questions as q
from ion_repo.prompting import label_of
from ion_repo.recommend import DEFAULT_TYPE, STACKS, Advice, advised_stack
from ion_repo.stack import NO_FRAMEWORK

DASHBOARD_FRONTS = frozenset({"streamlit", "dash"})
LANGUAGE_KEYS = ("language_comments", "language_commits")
YES_NO_SETTINGS = ("serena", "statusline_ci")


@dataclass(frozen=True)
class Plan:
    """What `ion repo new` generates from."""

    answers: dict[str, object]
    context: tuple[str, ...] = ()
    is_open_source: bool = False
    advice: Advice | None = None


@dataclass
class Situation:
    given: dict[str, object]  # the options of the command line: never asked, always kept
    replies: dict[str, str] = field(default_factory=dict)
    levels: Mapping[str, str] = field(default_factory=dict)  # the person's profile

    def plan(self) -> Plan:
        answers = dict(self.given)
        advice = self._advice(answers)
        for key, value in self._deduced(advice).items():
            answers.setdefault(key, value)
        self._add_hosting(answers)
        self._add_podman(answers)
        return Plan(
            answers,
            tuple(self._context(answers)),
            is_open_source=self.replies.get("openness") == q.PUBLIC,
            advice=advice,
        )

    def _advice(self, answers: Mapping[str, object]) -> Advice | None:
        project_type = answers.get("project_type") or self.replies.get("project_type")
        if not project_type or any(key in answers for key in q.STACK_KEYS):
            return None
        learns = self.replies.get("aim") == q.LEARN
        return advised_stack(str(project_type), self.levels, learns=learns)

    def _deduced(self, advice: Advice | None) -> dict[str, object]:
        replies = self.replies
        deduced: dict[str, object] = {}
        if purpose := replies.get("purpose"):
            deduced |= {"description": purpose, "north_star": purpose.rstrip(".")}
        if advice:
            deduced |= {"backend": advice.backend, "frontend": advice.frontend}
        if size := replies.get("size") or size_from(replies):
            deduced["size"] = size
        if replies.get("openness") == q.PUBLIC:
            deduced |= {"license": "MIT", "ci_runner": "github"}
        plain = ("project_type", "language", *q.STACK_KEYS, "ci_runner", "timezone")
        deduced |= {key: replies[key] for key in plain if replies.get(key)}
        for key in LANGUAGE_KEYS:
            if replies.get(key, "") not in ("", replies.get("language")):
                deduced |= {key: replies[key], "language_custom": True}
        deduced |= {k: replies[k] == q.YES for k in YES_NO_SETTINGS if replies.get(k)}
        if window := replies.get("compact_window"):
            deduced["compact_window"] = int(window)
        return deduced

    def _add_hosting(self, answers: dict[str, object]) -> None:
        hosting, domain = self.replies.get("hosting"), self.replies.get("domain")
        if hosting == q.VPS and can_deploy_vps(answers) and "deploy" not in answers:
            answers["deploy"] = q.VPS
            if host := self.replies.get("vps_host"):
                answers.setdefault("vps_host", host)
            if domain:
                answers.setdefault("site_url", f"https://{domain}")
                if answers["backend"] == "django":
                    answers.setdefault("api_domain", f"api.{domain}")
        if hosting == q.VERCEL and stack_of(answers)[1] == "nuxt":
            answers.setdefault("frontend_deploy", q.VERCEL)

    def _add_podman(self, answers: dict[str, object]) -> None:
        if answers.get("deploy") == q.VPS and self.replies.get("hosting") == q.VPS:
            answers.setdefault("podman", True)  # what the server runs
        elif (reply := self.replies.get("podman")) and can_use_podman(answers):
            answers.setdefault("podman", reply == q.YES)

    def _context(self, answers: Mapping[str, object]) -> list[str]:
        lines = [
            f"{label}: {label_of(question, value)}."
            for label, question in CONTEXT_LINES
            if (value := self.replies.get(question.key))
        ]
        lines += [
            ADVICE_LINES[key, value]
            for key, value in self.replies.items()
            if (key, value) in ADVICE_LINES
        ]
        hosting = self.replies.get("hosting")
        if hosting == "elsewhere":
            lines.append("Hosting: neither a VPS nor Vercel; ask where before writing deployment.")
        elif hosting == q.VPS and answers.get("deploy") != q.VPS:
            lines.append("Hosting: a VPS, which ion-repo does not set up for this stack.")
        elif hosting == q.VERCEL and answers.get("frontend_deploy") != q.VERCEL:
            lines.append("Hosting: Vercel, which ion-repo does not set up for this stack.")
        if (domain := self.replies.get("domain")) and answers.get("deploy") != q.VPS:
            lines.append(f"Domain: {domain}.")
        return lines


# Replies no template file holds, as Claude reads them.
CONTEXT_LINES = (
    ("Used by", q.USERS),
    ("Users in a year", q.AUDIENCE),
    ("Worked on by", q.WORKERS),
    ("Expected life", q.LIFETIME),
    ("If it breaks", q.BREAKS),
    ("Told when it breaks", q.ALERTED),
    ("Monthly budget", q.BUDGET),
    ("To restore after a disaster", q.BACKUPS),
)
ADVICE_LINES: Mapping[tuple[str, str], str] = {
    ("aim", q.LEARN): "Made to learn: explain each choice, propose before doing.",
    ("aim", q.SHIP): "Made to ship: the simplest thing that works first.",
    ("autonomy", "propose"): "Autonomy: propose first, act on a yes.",
    ("autonomy", "act"): "Autonomy: act, then say what was chosen and why.",
    ("autonomy", "free"): "Autonomy: decide everything that can be undone; ask for the rest.",
    ("personal_data", "none"): "Personal data: none; ask before storing any.",
    ("personal_data", "ordinary"): (
        "Personal data: names, emails. Store the least, never in logs, exported and erased on "
        "request."
    ),
    ("personal_data", "sensitive"): (
        "Personal data: sensitive (health, minors, opinions). A legal basis before storing any, "
        "encrypted, never in logs, exported and erased on request."
    ),
    ("payments", q.YES): (
        "Takes payments: no card number here, the provider's webhooks are the truth; for Stripe, "
        "the plugin `stripe@ion-repo` (`claude plugin install stripe@ion-repo`)."
    ),
    ("payments", q.NO): "Payments: none.",
    ("contributions", q.YES): (
        "Open to outside contributions: `/repo:good-first-issues` keeps issues ready, "
        "`/repo:contribution` handles a pull request."
    ),
    ("contributions", q.NO): "Outside contributions: not wanted for now.",
}


def size_from(replies: Mapping[str, str]) -> str | None:
    """The size three concrete answers give; None while one is missing."""
    if not all(replies.get(key) for key in ("users", "workers", "breaks")):
        return None
    users, workers, breaks = (replies[key] for key in ("users", "workers", "breaks"))
    if workers == "teams":
        return "large"
    if breaks == "loss" or (users == "public" and breaks == "annoying"):
        return "medium"
    if (users, workers, breaks) == ("me", "alone", "nothing"):
        return "tiny"
    return "small"


def stack_of(answers: Mapping[str, object]) -> tuple[str, str]:
    """The backend and the frontend, the template's defaults for what is open."""
    project_type = str(answers.get("project_type", DEFAULT_TYPE))
    default = STACKS.get(project_type, STACKS[DEFAULT_TYPE])[0]
    backend, frontend = (str(answers.get(k, d)) for k, d in zip(q.STACK_KEYS, default, strict=True))
    return backend, frontend


def problem(answers: Mapping[str, object]) -> str:
    """Why the template would refuse this stack (its validators in `copier.yml`); empty if not."""
    backend, frontend = stack_of(answers)
    if frontend == "tauri" and backend != NO_FRAMEWORK:
        return "A Tauri app carries its own core, in Rust: choose no backend."
    if backend == frontend == NO_FRAMEWORK and not answers.get("claude_plugin"):
        return "A backend or a frontend is needed."
    return ""


def can_use_podman(answers: Mapping[str, object]) -> bool:
    backend, frontend = stack_of(answers)
    return frontend != "tauri" and not (backend in ("cli", "java") and frontend == NO_FRAMEWORK)


def has_podman_choice(answers: Mapping[str, object]) -> bool:
    """A server deployed by ion-repo runs containers: podman is then no question."""
    return can_use_podman(answers) and answers.get("deploy") != q.VPS


def has_podman(answers: Mapping[str, object]) -> bool:
    """`copier.yml`'s default when nothing says it."""
    if "podman" in answers:
        return bool(answers["podman"])
    return answers.get("size", q.SIZE.default) in ("medium", "large") and can_use_podman(answers)


def can_deploy_vps(answers: Mapping[str, object]) -> bool:
    backend, frontend = stack_of(answers)
    return backend == "django" or (
        backend in (NO_FRAMEWORK, "data", "cli") and frontend in DASHBOARD_FRONTS
    )


def tree(plan: Plan) -> str:
    """The top of the repo about to be generated, on one line."""
    answers = plan.answers
    backend, frontend = stack_of(answers)
    has_plugin = bool(answers.get("claude_plugin"))
    entries = [
        (backend != NO_FRAMEWORK, f"backend/ ({backend})"),
        (bool(answers.get("fleet")), "core/, sites/"),
        (frontend != NO_FRAMEWORK and not answers.get("fleet"), f"frontend/ ({frontend})"),
        (has_plugin, "skills/" if answers.get("plugin_root") else "plugins/"),
        (has_podman(answers), "compose.yaml"),
        (answers.get("deploy") == q.VPS, "config/vps/, scripts/ops/"),
        (True, "docs/backlog/, .claude/rules/, CLAUDE.md, README.md, charter.toml"),
        (bool(answers.get("license")), "LICENSE"),
        (plan.is_open_source, "CONTRIBUTING.md"),
    ]
    return ", ".join(text for is_there, text in entries if is_there)
