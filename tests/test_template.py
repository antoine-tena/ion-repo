import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import copier
import pytest
import yaml
from ion_score import fix, score

TEMPLATE_DIR = Path(__file__).resolve().parent.parent
ANSWERS = {
    "name": "demo",
    "title": "Demo",
    "description": "Projet de démonstration.",
    "owner": "antoine-tena",
    "team": ["antoine-tena", "NathanBarrachin"],
}
BACKENDS = ("django", "fastapi", "data", "cli", "java", "none")
FRONTENDS = ("nuxt", "next", "astro", "vite-react", "tauri", "streamlit", "dash", "none")
# A Tauri app carries its own core, in Rust: no backend beside it.
STACKS = [
    (back, front)
    for back in BACKENDS
    for front in FRONTENDS
    if (back, front) != ("none",) * 2 and (front != "tauri" or back == "none")
]
# Un outil en ligne de commande ou un backend Java seuls n'ont rien à conteneuriser, une app de
# bureau tourne chez son utilisateur : copier refuse podman.
PODMAN_STACKS = [
    stack
    for stack in STACKS
    if stack not in {("cli", "none"), ("java", "none")} and stack[1] != "tauri"
]
BINARY_SUFFIXES = (".ico", ".icns", ".png")
JSON_FILES = (".vscode/settings.json", ".vscode/extensions.json", ".claude/settings.json")


def generate(destination: Path, **extra_answers: object) -> Path:
    copier.run_copy(
        str(TEMPLATE_DIR),
        destination,
        data={**ANSWERS, **extra_answers},
        defaults=True,
        vcs_ref="HEAD",
        quiet=True,
    )
    return destination


@pytest.mark.parametrize("language", ["en", "fr"])
def test_a_readme_without_a_stack_describes_no_app(tmp_path: Path, language: str) -> None:
    project_dir = generate(
        tmp_path / "demo", backend="none", frontend="none", kept=["src"], language_docs=language
    )

    readme = (project_dir / "README.md").read_text()
    for absent in ("8000", "Ruff", "()", "ion repo dev"):
        assert absent not in readme
    assert "(`charter`)." in readme


@pytest.mark.parametrize("language", ["en", "fr"])
def test_a_readme_with_a_front_alone_names_no_python_check(tmp_path: Path, language: str) -> None:
    project_dir = generate(
        tmp_path / "demo", backend="none", frontend="nuxt", language_docs=language
    )

    readme = (project_dir / "README.md").read_text()
    assert "Ruff" not in readme
    assert "ESLint" in readme


def test_reduced_motion_stops_infinite_animations(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="none", frontend="nuxt")

    stylesheet = (project_dir / "frontend/app/assets/css/main.css").read_text()
    assert "animation-iteration-count: 1 !important" in stylesheet
    assert "scroll-behavior: auto !important" in stylesheet


def test_a_django_backend_reports_errors_only_when_a_dsn_is_set(tmp_path: Path) -> None:
    backend = generate(tmp_path / "demo", backend="django", frontend="none") / "backend"

    assert "sentry-sdk[django]" in (backend / "pyproject.toml").read_text()
    settings = (backend / "config/settings.py").read_text()
    assert 'config("SENTRY_DSN", default="")' in settings
    observability = (backend / "config/observability.py").read_text()
    assert "if not dsn:" in observability
    assert "send_default_pii=False" in observability
    assert (backend / "tests/test_error_reporting.py").is_file()


def test_a_django_backend_ships_turnstile_captcha_that_fails_open(tmp_path: Path) -> None:
    backend = generate(tmp_path / "demo", backend="django", frontend="none") / "backend"

    settings = (backend / "config/settings.py").read_text()
    assert 'config("TURNSTILE_SECRET_KEY", default="")' in settings
    assert "TURNSTILE_SECRET_KEY=" in (backend / ".env.example").read_text()
    captcha = (backend / "config/captcha.py").read_text()
    assert "def require_captcha(" in captcha
    assert "captcha.verification_unavailable" in captcha
    # A refusal is an API error (400), not a crash.
    assert "class CaptchaError(AppError):" in captcha
    assert (backend / "tests/test_captcha.py").is_file()


def test_a_django_backend_ships_the_export_and_erasure_of_personal_data(tmp_path: Path) -> None:
    backend = generate(tmp_path / "demo", backend="django", frontend="none") / "backend"

    assert '"privacy",' in (backend / "config/settings.py").read_text()
    for module in ("registry", "detect", "export", "erase", "retention", "checks"):
        assert (backend / f"privacy/{module}.py").is_file()
    for test in ("registry", "export", "erase", "retention"):
        assert (backend / f"tests/test_privacy_{test}.py").is_file()
    assert (
        "privacy"
        in tomllib.loads((tmp_path / "demo/charter.toml").read_text())["types"]["packages"]
    )
    rules = (tmp_path / "demo/.claude/rules/ion-repo/django.md").read_text()
    assert "privacy.E001" in rules


def test_a_django_backend_sends_mail_through_relays_with_quota_and_bounces(tmp_path: Path) -> None:
    backend = generate(tmp_path / "demo", backend="django", frontend="none") / "backend"

    settings = (backend / "config/settings.py").read_text()
    assert '"mailing"' in settings
    assert '"BACKEND": "mailing.backend.EmailBackend"' in settings
    assert "nh3" in (backend / "pyproject.toml").read_text()
    assert (backend / "mailing/migrations/0001_initial.py").is_file()
    for name in ("relays", "bounces", "unsubscribe", "sanitize", "ics"):
        assert (backend / f"tests/test_mail_{name}.py").is_file()
    rules = (tmp_path / "demo/.claude/rules/ion-repo/django.md").read_text()
    assert "[MAIL]" in rules


def test_a_django_backend_without_celery_ships_the_outbox_the_scheduler_and_mail_after_commit(
    tmp_path: Path,
) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none")
    backend = project_dir / "backend"

    settings = (backend / "config/settings.py").read_text()
    assert '"django_apscheduler",\n    "jobs",' in settings
    for setting in ("SCHEDULER_HEARTBEAT_FILE", "REMINDER_HOUR", "PRIVACY_RETENTION_DAYS"):
        assert setting in settings
    # No default retention: a decision of the project.
    assert 'config("DJANGO_PRIVACY_RETENTION_DAYS", default=0, cast=int)' in settings
    pyproject = (backend / "pyproject.toml").read_text()
    assert "apscheduler>=" in pyproject and "django-apscheduler>=" in pyproject
    for module in ("models", "publisher", "handlers", "dispatch", "scheduler", "heartbeat"):
        assert (backend / f"jobs/{module}.py").is_file()
    assert (backend / "jobs/migrations/0001_initial.py").is_file()
    for command in ("run_scheduler", "scheduler_health"):
        assert (backend / f"jobs/management/commands/{command}.py").is_file()
    assert (backend / "mailing/deferred.py").is_file()
    for test in ("outbox", "scheduler", "heartbeat", "reminders"):
        assert (backend / f"tests/test_jobs_{test}.py").is_file()
    assert (backend / "tests/test_mail_after_commit.py").is_file()
    assert (backend / "Procfile.dev").read_text() == (
        "scheduler: uv run python manage.py run_scheduler\n"
    )
    charter = tomllib.loads((project_dir / "charter.toml").read_text())
    assert charter["types"]["packages"] == ["config", "jobs", "privacy", "tests"]


def test_a_django_backend_refuses_double_bookings_with_an_exclusion_constraint_and_409(
    tmp_path: Path,
) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none")
    backend = project_dir / "backend"

    settings = (backend / "config/settings.py").read_text()
    assert '"django.contrib.postgres",' in settings
    assert (backend / "config/slots.py").is_file()
    assert (backend / "config/errors.py").is_file()
    assert "add_exception_handler(AppError" in (backend / "config/api.py").read_text()
    for test in ("errors", "slots"):
        assert (backend / f"tests/test_{test}.py").is_file()
    rules = (project_dir / ".claude/rules/ion-repo/django.md").read_text()
    assert "[EXCLUSION-CONSTRAINTS]" in rules


def test_a_django_backend_leaves_booking_off_by_default(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none")
    backend = project_dir / "backend"

    assert not (backend / "booking").exists()
    assert not (backend / "tests/test_booking.py").exists()
    assert "booking" not in (backend / "config/settings.py").read_text()
    assert "booking" not in (backend / "config/api.py").read_text()
    assert "--nomigrations -rR" in (backend / "pyproject.toml").read_text()
    charter = tomllib.loads((project_dir / "charter.toml").read_text())
    assert "booking" not in charter["types"]["packages"]


def test_a_django_backend_with_booking_ships_the_app_its_migration_and_its_tests(
    tmp_path: Path,
) -> None:
    project_dir = generate(
        tmp_path / "demo", backend="django", frontend="none", podman=True, booking=True
    )
    backend = project_dir / "backend"

    settings = (backend / "config/settings.py").read_text()
    assert '"booking",' in settings
    assert 'f"-c lock_timeout={LOCK_TIMEOUT_SECONDS}s"' in settings
    assert 'api.add_router("/", booking_router)' in (backend / "config/api.py").read_text()
    for module in ("models", "services", "api", "admin", "privacy"):
        assert (backend / f"booking/{module}.py").is_file()
    migration = (backend / "booking/migrations/0001_initial.py").read_text()
    assert migration.index("CREATE EXTENSION IF NOT EXISTS btree_gist") < migration.index(
        "ExclusionConstraint("
    )
    assert (backend / "tests/test_booking.py").is_file()
    # The test database replays the migrations: only they create `btree_gist`.
    assert "--nomigrations -rR" not in (backend / "pyproject.toml").read_text()
    charter = tomllib.loads((project_dir / "charter.toml").read_text())
    assert "booking" in charter["types"]["packages"]
    assert "`backend/booking/`" in (project_dir / "CLAUDE.md").read_text()


def test_booking_needs_the_containers_postgresql(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="PostgreSQL"):
        generate(tmp_path / "demo", backend="django", frontend="none", podman=False, booking=True)


@pytest.mark.parametrize("booking", [False, True])
def test_a_django_project_passes_its_own_linter(tmp_path: Path, booking: bool) -> None:
    project_dir = generate(
        tmp_path / "demo", backend="django", frontend="none", podman=True, booking=booking
    )

    for command in (["check"], ["format", "--check"]):
        verdict = subprocess.run(
            ["ruff", *command, "."], cwd=project_dir / "backend", capture_output=True, text=True
        )
        assert verdict.returncode == 0, verdict.stdout + verdict.stderr


@pytest.mark.parametrize(
    ("worker", "booking"), [("none", False), ("celery", False), ("none", True)]
)
def test_a_django_project_passes_its_own_charter(
    tmp_path: Path, worker: str, booking: bool
) -> None:
    project_dir = generate(
        tmp_path / "demo",
        backend="django",
        frontend="none",
        worker=worker,
        podman=True,
        booking=booking,
    )
    subprocess.run(["git", "init", "-q"], cwd=project_dir, check=True)
    subprocess.run(["git", "add", "-A"], cwd=project_dir, check=True)

    verdict = subprocess.run(["charter"], cwd=project_dir, capture_output=True, text=True)

    assert verdict.returncode == 0, verdict.stdout + verdict.stderr


def test_a_celery_project_ships_none_of_the_light_path(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none", worker="celery")
    backend = project_dir / "backend"

    assert not (backend / "jobs").exists()
    assert not (backend / "mailing/deferred.py").exists()
    assert not (backend / "Procfile.dev").exists()
    assert not list((backend / "tests").glob("test_jobs_*"))
    assert "apscheduler" not in (backend / "pyproject.toml").read_text()
    settings = (backend / "config/settings.py").read_text()
    assert "jobs" not in settings and "tempfile" not in settings
    assert (
        "jobs" not in tomllib.loads((project_dir / "charter.toml").read_text())["types"]["packages"]
    )


@pytest.mark.parametrize(
    ("size", "worker"),
    [("tiny", "none"), ("small", "none"), ("medium", "none"), ("large", "celery")],
)
def test_the_worker_defaults_to_none_and_to_celery_only_for_a_large_project(
    tmp_path: Path, size: str, worker: str
) -> None:
    project_dir = generate(tmp_path / "demo", size=size, backend="django", frontend="none")

    answers = yaml.safe_load((project_dir / ".copier-answers.yml").read_text())
    assert answers["worker"] == worker


def test_the_rules_describe_each_path_of_the_out_of_request_work(tmp_path: Path) -> None:
    light = generate(tmp_path / "light", size="small", backend="django", frontend="none")
    celery = generate(
        tmp_path / "celery", size="medium", backend="django", frontend="none", worker="celery"
    )

    light_rules = (light / ".claude/rules/ion-repo/django.md").read_text()
    for rule in ("OUT-OF-REQUEST", "IDEMPOTENCY", "OUTBOX", "RETRIES", "ASYNC-HEALTH"):
        assert f"**[{rule}]**" in light_rules
    assert "mailing.deferred.send_after_commit" in light_rules
    assert "A route that creates something or moves money" in light_rules
    assert "celery-beat" not in light_rules
    celery_rules = (celery / ".claude/rules/ion-repo/django.md").read_text()
    assert "`celery-beat` service dispatches" in celery_rules
    assert "Every mutation (`POST`, `PUT`, `PATCH`) requires" in celery_rules
    assert "watches only the app folders" in celery_rules
    assert "send_after_commit" not in celery_rules


def test_the_compose_has_a_scheduler_probed_by_its_heartbeat(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none", podman=True)

    services = yaml.safe_load((project_dir / "compose.yaml").read_text())["services"]
    scheduler = services["scheduler"]
    assert scheduler["command"] == ["python", "manage.py", "run_scheduler"]
    assert scheduler["healthcheck"]["test"] == ["CMD", "python", "manage.py", "scheduler_health"]
    assert scheduler["depends_on"] == {"backend": {"condition": "service_healthy"}}
    assert scheduler["read_only"] is True


@pytest.mark.parametrize("backend", ["none", "django"])
def test_a_nuxt_front_ships_its_security_headers(tmp_path: Path, backend: str) -> None:
    project_dir = generate(tmp_path / "demo", backend=backend, frontend="nuxt")

    config = (project_dir / "frontend/nuxt.config.ts").read_text()
    for header in (
        "Strict-Transport-Security",
        "X-Content-Type-Options",
        "Referrer-Policy",
        "Permissions-Policy",
        "Cross-Origin-Opener-Policy",
    ):
        assert header in config
    plugin = (project_dir / "frontend/server/plugins/csp-nonce.ts").read_text()
    assert "Content-Security-Policy" in plugin
    assert "'nonce-${nonce}'" in plugin


def test_a_nuxt_front_guards_image_sizes_and_sets_no_rollup_option(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="none", frontend="nuxt")

    config = (project_dir / "frontend/nuxt.config.ts").read_text()
    assert "experimentalMinChunkSize" not in config  # Rollup's: Vite 8 (Rolldown) refuses it

    eslint = (project_dir / "frontend/eslint.config.mjs").read_text()
    assert "vue/no-restricted-static-attribute" in eslint
    assert "100vw" in eslint

    rules = (project_dir / ".claude/rules/ion-repo/nuxt.md").read_text()
    for term in ("NUXT-IMAGE-SIZES", "cdnURL", "CSP", "CORS"):
        assert term in rules


@pytest.mark.parametrize("stack", [("cli", "none"), ("none", "none")])
def test_a_description_with_a_colon_keeps_the_plugin_s_skill_readable(
    tmp_path: Path, stack: tuple[str, str]
) -> None:
    backend, frontend = stack
    root = generate(
        tmp_path / "demo",
        backend=backend,
        frontend=frontend,
        claude_plugin=True,
        plugin_root=backend == "none",
        description='A tool: it "counts" birds.',
    )

    (skill,) = root.glob("**/skills/run/SKILL.md")
    header = yaml.safe_load(skill.read_text().split("---")[1])
    assert "A tool, it 'counts' birds" in header["description"]


def test_default_stack_is_django_and_nuxt(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo")

    assert (project_dir / "backend/config/api.py").is_file()
    assert (project_dir / "frontend/nuxt.config.ts").is_file()
    assert (
        (project_dir / ".github/CODEOWNERS")
        .read_text()
        .endswith("* @antoine-tena @NathanBarrachin\n")
    )


@pytest.mark.parametrize(("backend", "frontend"), STACKS)
def test_every_stack_renders_valid_files(tmp_path: Path, backend: str, frontend: str) -> None:
    project_dir = generate(tmp_path / "demo", backend=backend, frontend=frontend)

    rendered = [
        path for path in project_dir.rglob("*") if path.is_file() and ".git" not in path.parts
    ]
    assert not [path for path in rendered if path.suffix == ".jinja"]
    texts = [path for path in rendered if path.suffix not in BINARY_SUFFIXES]
    assert not [path for path in texts if "{%" in path.read_text()]
    tomllib.loads((project_dir / "charter.toml").read_text())
    yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    yaml.safe_load((project_dir / ".pre-commit-config.yaml").read_text())
    for name in JSON_FILES:
        json.loads((project_dir / name).read_text())
    assert (project_dir / "backend").is_dir() == (backend != "none")
    assert (project_dir / "frontend").is_dir() == (frontend != "none")


@pytest.mark.parametrize(
    ("backend", "frontend"),
    [(back, "none") for back in BACKENDS[:-1]] + [("none", front) for front in FRONTENDS[:-1]],
)
def test_every_stack_follows_its_code_to_the_root(
    tmp_path: Path, backend: str, frontend: str
) -> None:
    # An adopted repo with its code at the root (ion-repo#T-166): the paths of CI, hooks, rules,
    # charter
    # and Dependabot go there, never to a `backend/` or `frontend/` it does not have.
    where = {"backend_dir": "."} if backend != "none" else {"frontend_dir": "."}
    kept = ["backend"] if backend != "none" else ["frontend"]
    project_dir = generate(
        tmp_path / "demo", backend=backend, frontend=frontend, kept=kept, **where
    )

    texts = {
        name: (project_dir / name).read_text()
        for name in (
            ".github/workflows/ci.yml",
            ".github/dependabot.yml",
            ".pre-commit-config.yaml",
            "charter.toml",
            "CLAUDE.md",
            ".claude/rules/ion-repo/project.md",
        )
    }
    for name, text in texts.items():
        assert not re.search(r"(?<![\w.-])(backend|frontend)/", text), name
    assert "at the root" in texts[".claude/rules/ion-repo/project.md"]
    tomllib.loads(texts["charter.toml"])
    ci = yaml.safe_load(texts[".github/workflows/ci.yml"])
    yaml.safe_load(texts[".pre-commit-config.yaml"])
    directories = [
        job.get("with", {}).get("directory") for job in ci["jobs"].values() if "with" in job
    ]
    assert "backend" not in directories and "frontend" not in directories
    assert yaml.safe_load(texts[".github/dependabot.yml"])["updates"][0]["directories"] == ["/"]
    assert (
        yaml.safe_load((project_dir / ".copier-answers.yml").read_text())[next(iter(where))] == "."
    )


@pytest.mark.parametrize(("backend", "frontend"), PODMAN_STACKS)
def test_podman_adds_containers_for_every_stack(
    tmp_path: Path, backend: str, frontend: str
) -> None:
    project_dir = generate(tmp_path / "demo", backend=backend, frontend=frontend, podman=True)

    compose = yaml.safe_load((project_dir / "compose.yaml").read_text())
    for directory in ("backend", "frontend"):
        if (project_dir / directory / "Containerfile").is_file():
            containerfile = (project_dir / directory / "Containerfile").read_text()
            instructions = [line for line in containerfile.splitlines() if not line.startswith("#")]
            # Outil interdit : la règle [UV-PODMAN] est justement vérifiée ici.
            assert not [line for line in instructions if "pip install" in line or "docker " in line]
    assert compose["services"]


def test_stack_advice_follows_project_type(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", project_type="dashboard")

    answers = yaml.safe_load((project_dir / ".copier-answers.yml").read_text())
    assert (answers["backend"], answers["frontend"]) == ("data", "streamlit")


@pytest.mark.parametrize(("size", "has_podman"), [("small", False), ("medium", True)])
def test_size_sets_podman_default(tmp_path: Path, size: str, has_podman: bool) -> None:
    project_dir = generate(tmp_path / "demo", size=size)

    answers = yaml.safe_load((project_dir / ".copier-answers.yml").read_text())
    assert (answers["size"], answers["podman"]) == (size, has_podman)
    project_rules = (project_dir / ".claude/rules/ion-repo/project.md").read_text()
    assert f"**{size.capitalize()}**" in project_rules


def test_every_repo_reproduces_first_and_links_directly(tmp_path: Path) -> None:
    project_rules = (generate(tmp_path / "demo") / ".claude/rules/ion-repo/project.md").read_text()

    assert "**[REPRODUCE-FIRST]**" in project_rules
    assert "**[DIRECT-LINKS]**" in project_rules
    assert "**[CLAUDE-CODE-REACH]**" in project_rules
    assert "ion repo set ai_trailers=disclose|never" in project_rules


@pytest.mark.parametrize(
    ("backend", "frontend"), [("none", "nuxt"), ("none", "astro"), ("none", "none")]
)
def test_project_rules_name_only_the_stack_there_is(
    tmp_path: Path, backend: str, frontend: str
) -> None:
    # A front alone, or a repo adopted without a stack of ion-repo: no empty check list, no "None".
    kept = ["src"] if frontend == "none" else []
    project_dir = generate(tmp_path / "demo", backend=backend, frontend=frontend, kept=kept)

    project_rules = (project_dir / ".claude/rules/ion-repo/project.md").read_text()
    assert not re.search(r"of the stack \((?!\w)", project_rules)
    assert "None" not in project_rules


def test_vue_templates_keep_their_mustaches(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo")

    health_component = (project_dir / "frontend/app/components/HealthStatus.vue").read_text()
    assert "{{ health?.status }}" in health_component
    assert "{{ BACKEND_DOWN }}" in health_component


def test_backlog_is_always_there(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", north_star="the demo online", backend="fastapi")

    index = (project_dir / "docs/backlog/README.md").read_text()
    assert "North star: **the demo online**." in index
    assert "**Next free: demo#T-01.**" in index
    assert not (project_dir / "docs/backlog/backlog.md").exists()
    how_to = (project_dir / "docs/backlog/how-to.md").read_text()
    assert "**Each member writes only their own login**" in how_to
    assert "- **Priority**: 🟡 normal" in how_to
    assert (project_dir / "docs/backlog/done.md").read_text().startswith("# Done")
    assert "docs/backlog/" in (project_dir / "CLAUDE.md").read_text()
    assert not (project_dir / "docs/a-faire").exists()
    urgent = (project_dir / "docs/backlog/urgent.md").read_text()
    # The status line counts lines starting with an open box: none at first.
    assert not [line for line in urgent.splitlines() if line.lstrip().startswith("- [ ]")]


def test_django_and_nuxt_share_a_typed_api_contract(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo")

    use_health = (project_dir / "frontend/app/composables/useHealth.ts").read_text()
    assert "useApi().get('/api/health'" in use_health
    assert (project_dir / "frontend/app/composables/useApi.ts").is_file()
    assert "openapi.json linguist-generated" in (project_dir / ".gitattributes").read_text()
    workflow = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    # Outside a release (template taken at a commit), workflows are cited at develop.
    assert workflow["jobs"]["api-contract"]["uses"].endswith("api-contract.yml@develop")


def test_fastapi_front_keeps_its_plain_fetch(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="fastapi")

    assert not (project_dir / "frontend/app/composables/useApi.ts").exists()
    assert "apiBase" in (project_dir / "frontend/nuxt.config.ts").read_text()


def test_data_stack_accepts_numeric_arrays_and_trained_models(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="data", frontend="streamlit")

    rules = (project_dir / ".claude/rules/ion-repo/data.md").read_text()
    assert rules.startswith('---\npaths:\n  - "backend/**"\n---\n')
    assert "NumPy" in rules
    assert "`data/models/`" in rules
    attributes = (project_dir / ".gitattributes").read_text()
    assert "backend/data/models/** linguist-generated=true" in attributes


@pytest.mark.parametrize(("backend", "frontend"), [("django", "nuxt"), ("data", "streamlit")])
def test_readme_sections_start_on_their_own_line(
    tmp_path: Path, backend: str, frontend: str
) -> None:
    project_dir = generate(tmp_path / "demo", backend=backend, frontend=frontend)

    readme = (project_dir / "README.md").read_text()
    assert "\n\n## Work tracking\n" in readme
    assert all(line.startswith("## ") for line in readme.splitlines() if "## " in line)


def test_ci_on_github_runs_only_on_release_branches(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", ci_runner="github")

    workflow = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    # PyYAML reads the `on` key as the boolean True.
    triggers = workflow[True]
    assert triggers["push"]["branches"] == ["release/**"]
    assert "pull_request" not in triggers


def test_a_local_ci_spends_no_github_minute(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", ci_runner="local")

    workflow = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    triggers = workflow[True]
    # By hand, or replayed before a production release: never on a push.
    assert set(triggers) == {"workflow_dispatch", "workflow_call"}


def test_tool_project_gets_a_command_line_package(tmp_path: Path) -> None:
    # A long description must not overflow into the code (E501 at the first commit).
    long_description = "A tool whose description goes well beyond a hundred characters. " * 3
    project_dir = generate(
        tmp_path / "demo", project_type="cli", size="medium", description=long_description
    )

    answers = yaml.safe_load((project_dir / ".copier-answers.yml").read_text())
    assert (answers["backend"], answers["frontend"], answers["podman"]) == ("cli", "none", False)
    pyproject = tomllib.loads((project_dir / "backend/pyproject.toml").read_text())
    assert pyproject["project"]["scripts"] == {"demo": "demo.cli:main"}
    assert (project_dir / "backend/demo/cli.py").is_file()
    assert "[THIN-CLI]" in (project_dir / ".claude/rules/ion-repo/cli.md").read_text()
    assert not (project_dir / "compose.yaml").exists()
    python_lines = [
        line
        for path in (project_dir / "backend").rglob("*.py")
        for line in path.read_text().splitlines()
    ]
    assert all(len(line) <= 100 for line in python_lines)


def test_tool_project_can_ship_its_claude_code_plugin(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", project_type="cli", claude_plugin=True)

    marketplace = json.loads((project_dir / ".claude-plugin/marketplace.json").read_text())
    assert [plugin["source"] for plugin in marketplace["plugins"]] == ["./plugins/demo"]
    manifest = project_dir / "plugins/demo/.claude-plugin/plugin.json"
    assert json.loads(manifest.read_text())["name"] == "demo"
    skill = (project_dir / "plugins/demo/skills/run/SKILL.md").read_text()
    assert skill.startswith("---\nname: run\n")
    settings = json.loads((project_dir / ".claude/settings.json").read_text())
    assert settings["extraKnownMarketplaces"]["demo"]["source"]["repo"] == "antoine-tena/demo"
    assert settings["enabledPlugins"]["demo@demo"] is True
    assert (project_dir / "backend/tests/test_plugin.py").is_file()


def test_template_names_the_plugin_by_its_word(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", project_type="cli")

    assert "`/repo:…`" in (project_dir / ".claude/skills/README.md").read_text()
    gitignore = (project_dir / ".gitignore").read_text()
    assert ".claude/kiln\n" in gitignore  # the link kiln 0.3 made, under its own name
    assert ".claude/ion-repo" not in gitignore


HALF_RENAMED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("skill under catalog name", re.compile(r"(?<![A-Za-z0-9_.-])/ion-repo:")),
    ("plugin id ion-repo@ion-repo", re.compile(r"ion-repo@ion-repo")),
    ("pre-rename ion-repo version", re.compile(r"\bion-repo v?0\.(?:[0-3]|4\.(?:[0-9]|10))\b")),
    ("renamed kiln link", re.compile(r"\.claude/ion-repo\b")),
)


def test_no_half_renamed_forms_in_render_or_plugins(tmp_path: Path) -> None:
    roots = (
        generate(tmp_path / "demo", project_type="cli", claude_plugin=True),
        generate(tmp_path / "app"),
        TEMPLATE_DIR / "plugins",
    )
    hits: list[str] = []
    for root in roots:
        for path in sorted(root.rglob("*")):
            if (
                not path.is_file()
                or ".git" in path.parts
                or "__pycache__" in path.parts
                or path.suffix in (*BINARY_SUFFIXES, ".pyc")
            ):
                continue
            text = path.read_text(errors="ignore")
            for label, pattern in HALF_RENAMED_PATTERNS:
                if pattern.search(text):
                    hits.append(f"{label}: {path.relative_to(root)}")
    assert hits == []


def test_plugin_is_named_without_the_ion_prefix(tmp_path: Path) -> None:
    project_dir = generate(
        tmp_path / "ion-demo", name="ion-demo", project_type="cli", claude_plugin=True
    )

    marketplace = json.loads((project_dir / ".claude-plugin/marketplace.json").read_text())
    assert marketplace["name"] == "ion-demo"
    assert marketplace["plugins"][0]["name"] == "demo"
    assert marketplace["plugins"][0]["source"] == "./plugins/demo"
    assert not (project_dir / "plugins/ion-demo").exists()
    manifest = project_dir / "plugins/demo/.claude-plugin/plugin.json"
    assert json.loads(manifest.read_text())["name"] == "demo"
    settings = json.loads((project_dir / ".claude/settings.json").read_text())
    assert settings["enabledPlugins"]["demo@ion-demo"] is True
    assert "/demo:…" in (project_dir / "plugins/demo/README.md").read_text()
    answers = yaml.safe_load((project_dir / ".copier-answers.yml").read_text())
    assert answers["plugin_name"] == "demo"


def test_plugin_name_can_be_set(tmp_path: Path) -> None:
    project_dir = generate(
        tmp_path / "demo", project_type="cli", claude_plugin=True, plugin_name="other"
    )

    assert (project_dir / "plugins/other/.claude-plugin/plugin.json").is_file()
    settings = json.loads((project_dir / ".claude/settings.json").read_text())
    assert settings["enabledPlugins"]["other@demo"] is True


def test_a_public_repo_ships_its_license(tmp_path: Path) -> None:
    project_dir = generate(
        tmp_path / "demo", project_type="cli", license="MIT", created="2026-11-05"
    )

    license_text = (project_dir / "LICENSE").read_text()
    assert license_text.startswith("MIT License\n\nCopyright (c) 2026 antoine-tena\n")
    pyproject = tomllib.loads((project_dir / "backend/pyproject.toml").read_text())
    assert pyproject["project"]["license"] == "MIT"
    readme = (project_dir / "README.md").read_text()
    assert readme.rstrip().endswith("## License\n\n[MIT](LICENSE).")
    french = generate(tmp_path / "fr", project_type="cli", license="MIT", language="fr")
    assert (french / "README.md").read_text().rstrip().endswith("## Licence\n\n[MIT](LICENSE).")


def test_a_repo_without_license_ships_none(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", project_type="cli")

    assert not (project_dir / "LICENSE").exists()
    pyproject = tomllib.loads((project_dir / "backend/pyproject.toml").read_text())
    assert "license" not in pyproject["project"]
    assert "Licen" not in (project_dir / "README.md").read_text()


def test_tool_project_can_be_published_on_pypi(tmp_path: Path) -> None:
    project_dir = generate(
        tmp_path / "demo", project_type="cli", pypi_name="keramos-demo", pypi_publish=True
    )

    pyproject = tomllib.loads((project_dir / "backend/pyproject.toml").read_text())
    assert pyproject["project"]["name"] == "keramos-demo"
    assert pyproject["project"]["scripts"] == {"demo": "demo.cli:main"}
    cli = (project_dir / "backend/demo/cli.py").read_text()
    assert 'DISTRIBUTION = "keramos-demo"' in cli
    workflow = yaml.safe_load((project_dir / ".github/workflows/pypi.yml").read_text())
    job = workflow["jobs"]["publish"]
    assert workflow[True]["push"]["tags"] == ["v[0-9]*"]
    assert job["environment"]["url"] == "https://pypi.org/project/keramos-demo/"
    assert job["permissions"]["id-token"] == "write"
    assert job["defaults"]["run"]["working-directory"] == "backend"
    steps = job["steps"]
    # Every action pinned by its SHA ([PINNED-ACTIONS]).
    actions = [step["uses"] for step in steps if "uses" in step]
    assert actions
    assert all(re.fullmatch(r"[^@]+@[0-9a-f]{40}", action) for action in actions)
    # GitHub refuses an attestation on a user's private repo: it must not stop the publication.
    attest = next(step for step in steps if "attest-build-provenance" in step.get("uses", ""))
    assert attest["if"] == "${{ !github.event.repository.private }}"
    # An empty `UV_PUBLISH_TOKEN` counts as credentials for uv, which then refuses trusted
    # publishing: it is only set when the secret exists.
    assert steps[-1]["env"] == {"PYPI_TOKEN": "${{ secrets.PYPI_TOKEN }}"}
    assert steps[-1]["run"] == (
        'if [ -n "$PYPI_TOKEN" ]; then export UV_PUBLISH_TOKEN="$PYPI_TOKEN"; fi\n'
        "uv publish --trusted-publishing automatic\n"
    )
    assert "`uv tool install keramos-demo`" in (project_dir / "README.md").read_text()


def test_tool_project_is_not_published_by_default(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", project_type="cli")

    assert not (project_dir / ".github/workflows/pypi.yml").exists()
    pyproject = tomllib.loads((project_dir / "backend/pyproject.toml").read_text())
    assert pyproject["project"]["name"] == "demo"
    assert 'DISTRIBUTION = "demo"' in (project_dir / "backend/demo/cli.py").read_text()


def test_tool_with_pypi_name_is_not_published_without_pypi_publish(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", project_type="cli", pypi_name="keramos-demo")

    assert not (project_dir / ".github/workflows/pypi.yml").exists()
    pyproject = tomllib.loads((project_dir / "backend/pyproject.toml").read_text())
    assert pyproject["project"]["name"] == "keramos-demo"
    assert 'DISTRIBUTION = "keramos-demo"' in (project_dir / "backend/demo/cli.py").read_text()
    assert "`uv tool install keramos-demo`" not in (project_dir / "README.md").read_text()


def test_tool_project_ships_no_plugin_by_default(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", project_type="cli")

    assert not (project_dir / "plugins").exists()
    assert not (project_dir / ".claude-plugin").exists()
    assert not (project_dir / "backend/tests/test_plugin.py").exists()
    settings = json.loads((project_dir / ".claude/settings.json").read_text())
    assert list(settings["extraKnownMarketplaces"]) == ["ion-repo"]


def test_java_backend_gets_a_maven_project(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", name="demo-app", backend="java", frontend="none")

    backend_dir = project_dir / "backend"
    pom = (backend_dir / "pom.xml").read_text()
    assert "<artifactId>demo-app</artifactId>" in pom
    assert "<main.class>io.github.antoinetena.demoapp.Main</main.class>" in pom
    package_dir = "io/github/antoinetena/demoapp"
    assert (backend_dir / f"src/main/java/{package_dir}/Main.java").is_file()
    service_test = f"src/test/java/{package_dir}/greeting/GreetingServiceTest.java"
    assert (backend_dir / service_test).is_file()
    assert (backend_dir / "mvnw").stat().st_mode & 0o111
    wrapper = (backend_dir / ".mvn/wrapper/maven-wrapper.properties").read_text()
    assert "distributionSha256Sum=" in wrapper
    assert "[MODERN-JAVA]" in (project_dir / ".claude/rules/ion-repo/java.md").read_text()
    workflow = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    assert workflow["jobs"]["backend"]["uses"].startswith(
        "antoine-tena/ion-repo/.github/workflows/maven.yml@"
    )
    # The Maven project audited alone (OSV-Scanner), nothing for uv or pnpm.
    assert workflow["jobs"]["security"]["with"] == {"uv": "", "pnpm": "", "maven": "backend"}
    charter = tomllib.loads((project_dir / "charter.toml").read_text())
    assert ".java" in charter["ratchets"]["file-size"]["suffixes"]
    charter_rules = (project_dir / ".claude/rules/ion-repo/charter.md").read_text()
    booleans_rule = charter_rules.split("**[BOOLEANS]**", 1)[1].split("\n- ", 1)[0]
    assert "in Java" in booleans_rule
    assert "Python" not in booleans_rule


def test_team_gets_kiln_marketplace_and_plugin(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="java", frontend="none")

    settings = json.loads((project_dir / ".claude/settings.json").read_text())
    assert settings["extraKnownMarketplaces"]["ion-repo"]["source"] == {
        "source": "github",
        "repo": "antoine-tena/ion-repo",
        "ref": "main",
    }
    assert settings["extraKnownMarketplaces"]["ion-repo"]["autoUpdate"] is True
    assert settings["enabledPlugins"] == {"repo@ion-repo": True}


def test_a_website_enables_the_plugins_of_its_crafts(tmp_path: Path) -> None:
    settings = json.loads(
        (generate(tmp_path / "demo", frontend="nuxt") / ".claude/settings.json").read_text()
    )

    assert settings["enabledPlugins"]["design@ion-design"] is True
    assert settings["extraKnownMarketplaces"]["ion-design"]["source"] == {
        "source": "github",
        "repo": "antoine-tena/ion-design",
    }


def test_a_project_without_a_website_gets_no_craft_of_it(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="java", frontend="none")

    settings = json.loads((project_dir / ".claude/settings.json").read_text())
    assert "design@ion-design" not in settings["enabledPlugins"]


def test_a_client_site_enables_the_deal_plugin(tmp_path: Path) -> None:
    client_settings = json.loads(
        (
            generate(tmp_path / "client", frontend="astro", owner="emberstudio-fr")
            / ".claude/settings.json"
        ).read_text()
    )
    personal_settings = json.loads(
        (
            generate(tmp_path / "personal", frontend="astro", owner="antoine-tena")
            / ".claude/settings.json"
        ).read_text()
    )

    assert client_settings["enabledPlugins"]["deal@ion-deal"] is True
    assert client_settings["extraKnownMarketplaces"]["ion-deal"]["source"] == {
        "source": "github",
        "repo": "antoine-tena/ion-deal",
    }
    assert "deal@ion-deal" not in personal_settings["enabledPlugins"]


def test_a_nuxt_repo_lists_the_playwright_plugin_off(tmp_path: Path) -> None:
    settings = json.loads(
        (generate(tmp_path / "demo", frontend="nuxt") / ".claude/settings.json").read_text()
    )

    assert settings["enabledPlugins"]["playwright@ion-repo"] is False
    assert settings["enabledPlugins"]["nuxt@ion-repo"] is True


def test_other_stacks_do_not_list_the_playwright_plugin(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="java", frontend="none")

    settings = json.loads((project_dir / ".claude/settings.json").read_text())
    assert "playwright@ion-repo" not in settings["enabledPlugins"]


def test_sessions_compact_at_400k(tmp_path: Path) -> None:
    settings = json.loads(
        (generate(tmp_path / "demo") / ".claude/settings.json").read_text(encoding="utf-8")
    )
    assert settings["autoCompactWindow"] == 400000
    assert "CLAUDE_CODE_AUTO_COMPACT_WINDOW" not in settings["env"]  # it would beat --autocompact
    assert "disableClaudeAiConnectors" not in settings  # each person's choice, not the repo's


def test_claude_codes_own_defaults_stay_one_setting_away(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", compact_window=1000000)

    settings = json.loads((project_dir / ".claude/settings.json").read_text(encoding="utf-8"))
    assert "autoCompactWindow" not in settings


def test_settings_deny_excludes_env_examples(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo")

    deny = json.loads((project_dir / ".claude/settings.json").read_text())["permissions"]["deny"]
    assert "Read(./.secrets/**)" in deny
    assert "Read(./.env.*)" not in deny
    assert "Read(./.env)" in deny
    assert "Read(./.env.local)" in deny
    assert "Read(./.env.production)" in deny
    assert "Read(./**/.env)" in deny
    gitignore = (project_dir / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".secrets/" in gitignore
    assert ".cache/" in gitignore


def test_vscode_settings_excludes_python_and_stack_caches(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="nuxt")

    vscode = json.loads((project_dir / ".vscode/settings.json").read_text(encoding="utf-8"))
    exclude = vscode["files.exclude"]
    assert exclude["**/.cache"] is True
    assert exclude["**/__pycache__"] is True
    assert exclude["**/.mypy_cache"] is True
    assert exclude["**/.pytest_cache"] is True
    assert exclude["**/.ruff_cache"] is True
    assert exclude["**/.nuxt"] is True
    assert exclude["**/.output"] is True
    assert exclude["**/node_modules"] is True


@pytest.fixture(scope="module")
def released(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str]:
    """kiln's template as a release would hand it over: a clone tagged v9.9.9, and its SHA."""
    clone = tmp_path_factory.mktemp("released") / "kiln"
    subprocess.run(["git", "clone", "-q", "--no-tags", str(TEMPLATE_DIR), str(clone)], check=True)
    subprocess.run(["git", "-C", str(clone), "tag", "v9.9.9"], check=True)
    sha = subprocess.check_output(["git", "-C", str(clone), "rev-parse", "HEAD"], text=True)
    return clone, sha.strip()


def generate_released(released: tuple[Path, str], destination: Path, **answers: object) -> Path:
    copier.run_copy(
        str(released[0]),
        destination,
        data={**ANSWERS, **answers},
        defaults=True,
        vcs_ref="v9.9.9",
        quiet=True,
    )
    return destination


def test_a_released_template_pins_its_workflows_to_its_version(
    tmp_path: Path, released: tuple[Path, str]
) -> None:
    project_dir = generate_released(released, tmp_path / "demo")

    text = (project_dir / ".github/workflows/ci.yml").read_text()
    workflow = yaml.safe_load(text)
    assert workflow["jobs"]["api-contract"]["uses"].endswith(f"api-contract.yml@{released[1]}")
    assert f"api-contract.yml@{released[1]} # v9.9.9\n" in text
    assert workflow["permissions"] == {"contents": "read"}


@pytest.mark.parametrize(
    ("backend", "frontend", "deploy"),
    [(*stack, "none") for stack in STACKS] + [("django", "nuxt", "vps")],
)
def test_a_released_project_scores_100_on_kiln_grid(
    tmp_path: Path, released: tuple[Path, str], backend: str, frontend: str, deploy: str
) -> None:
    """ion-repo asks of others' repos what it generates: a new project has no gap to close."""
    podman = (backend, frontend) in PODMAN_STACKS
    project_dir = generate_released(
        released,
        tmp_path / "demo",
        backend=backend,
        frontend=frontend,
        podman=podman,
        deploy=deploy,
    )

    report = score.score_repo(project_dir)

    # The lockfiles are written by `ion repo new` right after the template (`lock_dependencies`).
    expected = {"LOCKED-DEPENDENCIES"}
    assert {gap.rule for gap in report.gaps} <= expected
    # ion-repo#T-195, P02: `ion repo fix` changes nothing there, the lockfiles `ion repo new`
    # writes itself aside; a rule it would run says the template is behind the grid.
    assert {rule.id for rule in fix.plan(project_dir)} <= {"LOCKED-DEPENDENCIES"}


@pytest.mark.parametrize(
    "answers",
    [
        {"size": "tiny"},
        {"size": "small"},
        {"size": "medium"},
        {"size": "large"},
        {"size": "medium", "deploy": "vps"},
        {"size": "medium", "frontend_deploy": "vercel"},
        {"size": "medium", "worker": "celery"},
        {"size": "medium", "ci_runner": "github"},
        {"size": "medium", "license": "MIT", "language": "fr"},
        {"size": "small", "production": False},
        {"size": "medium", "serena": True},
    ],
)
def test_a_released_django_nuxt_project_scores_100_for_every_size_and_option(
    tmp_path: Path, released: tuple[Path, str], answers: dict[str, object]
) -> None:
    project_dir = generate_released(
        released, tmp_path / "demo", backend="django", frontend="nuxt", **answers
    )

    report = score.score_repo(project_dir)

    assert {gap.rule for gap in report.gaps} <= {"LOCKED-DEPENDENCIES"}


def test_a_released_tool_published_on_pypi_scores_100_on_kiln_grid(
    tmp_path: Path, released: tuple[Path, str]
) -> None:
    project_dir = generate_released(
        released, tmp_path / "demo", project_type="cli", pypi_name="keramos-demo", pypi_publish=True
    )

    report = score.score_repo(project_dir)

    assert {gap.rule for gap in report.gaps} <= {"LOCKED-DEPENDENCIES"}


@pytest.mark.parametrize(("backend", "frontend"), PODMAN_STACKS)
def test_dependabot_watches_each_folder_of_the_project(
    tmp_path: Path, backend: str, frontend: str
) -> None:
    project_dir = generate(tmp_path / "demo", backend=backend, frontend=frontend, podman=True)

    config = yaml.safe_load((project_dir / ".github/dependabot.yml").read_text())
    manifests = {
        "uv": ("pyproject.toml",),
        "maven": ("pom.xml",),
        "npm": ("package.json",),
        "docker": ("Containerfile",),
        "github-actions": (".github/workflows/ci.yml",),
    }
    for update in config["updates"]:
        assert update["cooldown"] == {"default-days": 7}
        assert update["open-pull-requests-limit"] == 0
        for folder in update["directories"]:
            assert any(
                (project_dir / folder.lstrip("/") / name).is_file()
                for name in manifests[update["package-ecosystem"]]
            ), (update["package-ecosystem"], folder)


def test_a_solo_project_has_no_codeowners(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", team=["antoine-tena"])

    assert not (project_dir / ".github/CODEOWNERS").exists()
    assert "## Team" in (project_dir / "README.md").read_text()


def test_a_project_without_owner_has_no_codeowners_nor_team(tmp_path: Path) -> None:
    project_dir = tmp_path / "demo"
    copier.run_copy(
        str(TEMPLATE_DIR),
        project_dir,
        data={"name": "demo", "backend": "fastapi", "frontend": "none"},
        defaults=True,
        vcs_ref="HEAD",
        quiet=True,
    )

    assert not (project_dir / ".github/CODEOWNERS").exists()
    assert "## Team" not in (project_dir / "README.md").read_text()
    assert "owner: ''" in (project_dir / ".copier-answers.yml").read_text()


def rule_files(project_dir: Path) -> set[str]:
    return {path.name for path in (project_dir / ".claude/rules/ion-repo").glob("*.md")}


def test_the_size_chooses_the_rules(tmp_path: Path) -> None:
    tiny = generate(tmp_path / "tiny", size="tiny", backend="cli", frontend="none")
    large = generate(tmp_path / "large", size="large", podman=True)

    assert rule_files(tiny) == {"project.md", "charter.md", "python.md", "cli.md"}
    assert rule_files(large) >= {"django.md", "nuxt.md", "production.md", "security.md"}
    django_rules = (large / ".claude/rules/ion-repo/django.md").read_text()
    assert "[RLS]" in django_rules and "[OUTBOX]" in django_rules
    small_django = generate(tmp_path / "small", size="small")
    small_rules = (small_django / ".claude/rules/ion-repo/django.md").read_text()
    assert "[OUTBOX]" in small_rules and "[RLS]" not in small_rules


def test_rules_load_by_path_and_claude_md_stays_short(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo")

    for name in ("django.md", "nuxt.md", "python.md"):
        text = (project_dir / ".claude/rules/ion-repo" / name).read_text()
        assert text.startswith("---\npaths:\n"), name
    for name in ("project.md", "charter.md"):
        assert not (project_dir / ".claude/rules/ion-repo" / name).read_text().startswith("---")
    assert len((project_dir / "CLAUDE.md").read_text().splitlines()) < 60
    assert not (project_dir / "backend/CLAUDE.md").exists()


def test_the_project_language_rules_what_people_read(tmp_path: Path) -> None:
    french = generate(tmp_path / "fr", language="fr", backend="fastapi", frontend="streamlit")
    english = generate(tmp_path / "en", backend="fastapi", frontend="streamlit")

    assert (
        "Talk with the user in French" in (french / ".claude/rules/ion-repo/project.md").read_text()
    )
    assert "## Démarrage rapide" in (french / "README.md").read_text()
    assert "## Quick start" in (english / "README.md").read_text()
    french_texts = (french / "frontend/dashboard/constants.py").read_text()
    assert "Le backend ne répond pas" in french_texts
    assert "does not answer" in (english / "frontend/dashboard/constants.py").read_text()


def test_a_language_per_use(tmp_path: Path) -> None:
    project_dir = generate(
        tmp_path / "demo", language="fr", language_custom=True, language_commits="en"
    )

    project_rules = (project_dir / ".claude/rules/ion-repo/project.md").read_text()
    assert "English" in project_rules.split("Commit messages:", 1)[1][:12]


@pytest.mark.parametrize("frontend", ["streamlit", "dash"])
def test_vercel_is_refused_for_a_python_front(tmp_path: Path, frontend: str) -> None:
    with pytest.raises(ValueError, match="Vercel cannot host"):
        generate(tmp_path / "demo", backend="data", frontend=frontend, frontend_deploy="vercel")


def test_production_false_is_refused_with_a_vps(tmp_path: Path) -> None:
    """ion-repo#T-480: a VPS deployment is a production."""
    with pytest.raises(ValueError, match="production=false needs deploy=none"):
        generate(tmp_path / "demo", backend="django", podman=True, deploy="vps", production=False)


def test_the_rules_say_there_is_no_release_only_without_production(tmp_path: Path) -> None:
    """ion-repo#T-480: the answer is `true` unless set; the rule follows it."""
    ships = generate(tmp_path / "ships")
    assert "production: true" in (ships / ".copier-answers.yml").read_text()
    ships_rules = (ships / ".claude/rules/ion-repo/project.md").read_text()
    assert "`main` only via `/repo:release`" in ships_rules

    mockup = generate(tmp_path / "mockup", production=False)
    assert "production: false" in (mockup / ".copier-answers.yml").read_text()
    mockup_rules = (mockup / ".claude/rules/ion-repo/project.md").read_text()
    assert "no production, no release" in mockup_rules
    assert "only via `/repo:release`" not in mockup_rules


def test_no_deployment_cites_no_deploy_workflow(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="data", frontend="streamlit")

    assert "deploy.yml" not in (project_dir / ".github/workflows/ci.yml").read_text()
    assert not (project_dir / "scripts").exists()


def test_project_rules_include_code_ladder(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo")

    rules = (project_dir / ".claude/rules/ion-repo/project.md").read_text()
    assert "[CODE-LADDER]" in rules
    assert "validation at boundaries" in rules


def test_large_files_kept_on_purpose_pass_the_size_ceiling(tmp_path: Path) -> None:
    default = generate(tmp_path / "default")
    hooks = yaml.safe_load((default / ".pre-commit-config.yaml").read_text())["repos"][0]["hooks"]
    large_files = next(hook for hook in hooks if hook["id"] == "check-added-large-files")
    assert "exclude" not in large_files
    assert "large_files" not in (default / ".copier-answers.yml").read_text()

    films = ["frontend/public/film.mp4", "frontend/public/film.webm"]
    project = generate(tmp_path / "films", large_files=films)
    hooks = yaml.safe_load((project / ".pre-commit-config.yaml").read_text())["repos"][0]["hooks"]
    pattern = next(hook for hook in hooks if hook["id"] == "check-added-large-files")["exclude"]
    assert all(re.match(pattern, film) for film in films)
    assert not re.match(pattern, "frontend/public/filmXmp4")
    assert not re.match(pattern, "frontend/public/other.mp4")
    assert "large_files:" in (project / ".copier-answers.yml").read_text()


def test_protected_branches_replace_develop_beside_main_in_pre_commit(tmp_path: Path) -> None:
    def guarded(project: Path) -> list[str]:
        config = yaml.safe_load((project / ".pre-commit-config.yaml").read_text())
        hook = next(
            hook for hook in config["repos"][0]["hooks"] if hook["id"] == "no-commit-to-branch"
        )
        args: list[str] = hook["args"][1::2]
        return args

    default = generate(tmp_path / "default")
    assert guarded(default) == ["main", "develop"]
    assert "protected_branches" not in (default / ".copier-answers.yml").read_text()
    project = generate(tmp_path / "fork", protected_branches=["dev", "prerelease"])
    assert guarded(project) == ["main", "dev", "prerelease"]
    assert "protected_branches:" in (project / ".copier-answers.yml").read_text()


@pytest.mark.parametrize(("bot", "cron"), [("weekly", "0 6 * * 1"), ("monthly", "0 6 1 * *")])
def test_ion_repo_bot_runs_on_its_schedule_and_is_off_by_default(
    tmp_path: Path, bot: str, cron: str
) -> None:
    """ion-repo#T-59: off by default (a private repo pays its minutes), the answer kept only when
    set."""
    default = generate(tmp_path / "default")
    assert not (default / ".github/workflows/ion-repo-bot.yml").exists()
    assert "update_bot" not in (default / ".copier-answers.yml").read_text()

    project = generate(tmp_path / bot, update_bot=bot)
    workflow = yaml.safe_load((project / ".github/workflows/ion-repo-bot.yml").read_text())
    assert workflow[True]["schedule"] == [{"cron": cron}]
    job = workflow["jobs"]["bot"]
    assert job["uses"].startswith("antoine-tena/ion-repo/.github/workflows/bot.yml@")
    assert job["secrets"] == {
        "token": "${{ secrets.ION_REPO_BOT_TOKEN || secrets.KILN_BOT_TOKEN }}"
    }
    assert f"update_bot: {bot}" in (project / ".copier-answers.yml").read_text()


def test_workflows_run_the_command_they_install() -> None:
    # A runner has `ion-repo` only: `ion repo` needs `ion-sh`, a tester's machine has both.
    workflows = (Path(__file__).parent.parent / ".github/workflows").glob("*.yml")
    for workflow in workflows:
        for job in yaml.safe_load(workflow.read_text())["jobs"].values():
            for step in job.get("steps", []):
                assert "ion repo " not in step.get("run", ""), (workflow.name, step["run"])


def test_a_linux_sidecar_is_passed_to_the_tauri_workflow_only_when_set(tmp_path: Path) -> None:
    plain = generate(tmp_path / "plain", project_type="desktop", size="medium")
    plain_ci = yaml.safe_load((plain / ".github/workflows/ci.yml").read_text())
    assert "with" not in plain_ci["jobs"]["desktop"]

    sidecar = generate(
        tmp_path / "sidecar", project_type="desktop", size="medium", linux_sidecar_bin="helper"
    )
    sidecar_ci = yaml.safe_load((sidecar / ".github/workflows/ci.yml").read_text())
    assert sidecar_ci["jobs"]["desktop"]["with"] == {"linux_sidecar_bin": "helper"}


def test_a_desktop_app_without_macos_is_built_on_windows_alone(tmp_path: Path) -> None:
    project_dir = generate(
        tmp_path / "windows", project_type="desktop", size="medium", desktop_macos=False
    )

    ci = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    rules = (project_dir / ".claude/rules/ion-repo/tauri.md").read_text()

    assert ci["jobs"]["desktop"]["with"] == {"runners": '["windows-latest"]'}
    assert "macOS" not in rules


def test_the_tauri_workflow_builds_the_linux_sidecar_only_when_asked() -> None:
    workflow = yaml.safe_load((TEMPLATE_DIR / ".github/workflows/tauri.yml").read_text())
    inputs = workflow[True]["workflow_call"]["inputs"]
    assert inputs["linux_sidecar_bin"]["default"] == ""
    assert workflow["jobs"]["sidecar"]["if"] == "inputs.linux_sidecar_bin != ''"
    assert workflow["jobs"]["tauri"]["needs"] == "sidecar"


def test_a_desktop_app_is_tauri_with_its_rust_core(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", project_type="desktop", size="medium")

    answers = yaml.safe_load((project_dir / ".copier-answers.yml").read_text())
    assert (answers["backend"], answers["frontend"], answers["podman"]) == ("none", "tauri", False)
    core = project_dir / "frontend/src-tauri"
    cargo = tomllib.loads((core / "Cargo.toml").read_text())
    assert cargo["lib"]["name"] == "demo_lib"
    assert "demo_lib::run()" in (core / "src/main.rs").read_text()
    config = json.loads((core / "tauri.conf.json").read_text())
    assert config["identifier"] == "io.github.antoinetena.demo"
    assert config["build"]["devUrl"] == "http://localhost:1420"
    assert all((core / icon).is_file() for icon in config["bundle"]["icon"])
    assert json.loads((core / "capabilities/default.json").read_text())["windows"] == ["main"]
    ci = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    assert "tauri.yml@" in ci["jobs"]["desktop"]["uses"]
    updates = yaml.safe_load((project_dir / ".github/dependabot.yml").read_text())["updates"]
    assert {"package-ecosystem": "cargo"}.items() <= updates[1].items()
    assert updates[1]["directories"] == ["/frontend/src-tauri"]
    assert (project_dir / ".claude/rules/ion-repo/tauri.md").is_file()
    ignored = tomllib.loads((core / "osv-scanner.toml").read_text())["IgnoredVulns"]
    assert {vuln["id"] for vuln in ignored} == {
        "GHSA-wrw7-89jp-8q8g",
        "RUSTSEC-2024-0429",
        "RUSTSEC-2024-0370",
        "RUSTSEC-2026-0543",
    }
    readme = (project_dir / "README.md").read_text()
    assert "window opens by itself" in readme
    assert "open http://localhost:1420" not in readme


def test_a_tauri_app_takes_no_backend(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="own core, in Rust"):
        generate(tmp_path / "demo", backend="fastapi", frontend="tauri")


def _pytest_options(project_dir: Path) -> dict[str, object]:
    pyproject = tomllib.loads((project_dir / "backend/pyproject.toml").read_text())
    options: dict[str, object] = pyproject["tool"]["pytest"]["ini_options"]
    return options


def test_a_django_backend_tests_strictly_fast_and_in_random_order(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none")

    options = _pytest_options(project_dir)
    assert options["addopts"] == "--strict-markers --nomigrations -rR"
    assert (options["timeout"], options["timeout_method"]) == (60, "thread")
    declared = {marker.split(":")[0] for marker in options["markers"]}  # type: ignore[attr-defined]
    assert declared == {"quarantine", "money"}
    dev = tomllib.loads((project_dir / "backend/pyproject.toml").read_text())["dependency-groups"]
    names = {re.split(r"[<>=]", requirement)[0] for requirement in dev["dev"]}
    assert {"pytest-randomly", "pytest-rerunfailures", "pytest-timeout", "pytest-xdist"} <= names
    conftest = (project_dir / "backend/conftest.py").read_text()
    assert "MD5PasswordHasher" in conftest
    assert "locmem.EmailBackend" in conftest


def test_a_fastapi_backend_ships_none_of_the_django_test_setup(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="fastapi", frontend="none")

    assert not (project_dir / "backend/conftest.py").exists()
    assert not (project_dir / ".squawk.toml").exists()
    assert "migrations-squawk" not in (project_dir / ".pre-commit-config.yaml").read_text()


def test_the_rules_say_how_tests_load_reference_rows_and_run_a_migration(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none", size="large")

    rules = (project_dir / ".claude/rules/ion-repo/django.md").read_text()
    assert "django_db_setup" in rules
    assert "pytest --migrations" in rules
    assert "-p no:randomly" in rules[rules.index("[MUTATION-TESTS]") :]


def test_a_django_project_lints_its_migrations_with_squawk_once_generated(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none")

    config = tomllib.loads((project_dir / ".squawk.toml").read_text())
    assert config["excluded_paths"] == []
    assert "require-lock-timeout" in config["excluded_rules"]
    hooks = yaml.safe_load((project_dir / ".pre-commit-config.yaml").read_text())["repos"]
    hook = next(h for repo in hooks for h in repo["hooks"] if h["id"] == "migrations-squawk")
    assert hook["entry"] == "charter migrations"
    assert re.search(hook["files"], "backend/jobs/migrations/0002_add_note.py")
    assert not re.search(hook["files"], "backend/jobs/migrations/__init__.py")
    copier_config = yaml.safe_load((TEMPLATE_DIR / "copier.yml").read_text())
    assert ".squawk.toml" in copier_config["_skip_if_exists"]


def test_the_ci_applies_the_migrations_the_tests_no_longer_run() -> None:
    workflow = (TEMPLATE_DIR / ".github/workflows/django.yml").read_text()

    assert "migrate --noinput" in workflow
    assert workflow.index("migrate --noinput") < workflow.index("run: uv run pytest")


@pytest.mark.parametrize("backend", ["none", "django", "fastapi"])
def test_a_nuxt_front_tests_in_node_and_in_nuxt_with_shuffled_order(
    tmp_path: Path, backend: str
) -> None:
    project_dir = generate(tmp_path / "demo", backend=backend, frontend="nuxt")

    front = project_dir / "frontend"
    config = (front / "vitest.config.ts").read_text()
    assert "name: 'unit'" in config
    assert "name: 'nuxt'" in config
    assert config.count("shuffle: true") == 2
    assert (front / "test/unit/constants.spec.ts").is_file()
    assert (front / "test/nuxt/app.nuxt.spec.ts").is_file()
    package = json.loads((front / "package.json").read_text())
    assert package["scripts"]["test"] == "vitest run"
    assert {"vitest", "@nuxt/test-utils", "jsdom"} <= set(package["devDependencies"])
    ci = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    front_job = next(job for job in ci["jobs"].values() if "scripts" in job.get("with", {}))
    assert "test" in front_job["with"]["scripts"].split()


@pytest.mark.parametrize(("backend", "frontend"), [("none", "vite-react"), ("none", "tauri")])
def test_a_vite_front_shuffles_its_vitest_tests(
    tmp_path: Path, backend: str, frontend: str
) -> None:
    project_dir = generate(tmp_path / "demo", backend=backend, frontend=frontend)

    config = (project_dir / "frontend/vite.config.ts").read_text()
    assert "sequence: { shuffle: true }" in config


def test_the_conftest_reruns_only_quarantined_tests_and_never_a_money_one(
    tmp_path: Path,
) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none")
    work = tmp_path / "suite"
    work.mkdir()
    shutil.copy(project_dir / "backend/conftest.py", work / "conftest.py")
    (work / "pytest.ini").write_text(
        "[pytest]\naddopts = --strict-markers -rR -p no:randomly -p no:xdist -p no:cacheprovider\n"
        "markers =\n    quarantine\n    money\n"
    )
    (work / "test_flaky.py").write_text(
        "import pytest\n"
        "calls = {}\n\n"
        "def _fails_once(name):\n"
        "    calls[name] = calls.get(name, 0) + 1\n"
        "    assert calls[name] > 1\n\n"
        "@pytest.mark.quarantine\n"
        "def test_quarantined():\n"
        "    _fails_once('quarantined')\n\n"
        "@pytest.mark.quarantine\n"
        "@pytest.mark.money\n"
        "def test_money():\n"
        "    _fails_once('money')\n\n"
        "def test_plain():\n"
        "    _fails_once('plain')\n"
    )
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-c", "pytest.ini"],
        cwd=work,
        capture_output=True,
        text=True,
        check=False,
    )
    assert "RERUN test_flaky.py::test_quarantined" in done.stdout
    assert "PASSED test_flaky.py::test_quarantined" in done.stdout
    assert "RERUN test_flaky.py::test_money" not in done.stdout
    assert "RERUN test_flaky.py::test_plain" not in done.stdout
    assert "2 failed, 1 passed, 1 rerun" in done.stdout


def test_a_django_backend_wires_schemathesis_hypothesis_crosshair_and_snapshots(
    tmp_path: Path,
) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none", size="large")
    backend = project_dir / "backend"
    dev = tomllib.loads((backend / "pyproject.toml").read_text())["dependency-groups"]["dev"]
    names = {re.split(r"[<>=!~]", spec, maxsplit=1)[0] for spec in dev}
    assert {"schemathesis", "hypothesis", "hypothesis-crosshair", "syrupy"} <= names
    fuzz = (backend / "tests/test_api_fuzzing.py").read_text()
    assert "schemathesis.openapi.from_wsgi" in fuzz
    assert 'backend="crosshair"' in (backend / "tests/test_timeutils.py").read_text()
    rules = (project_dir / ".claude/rules/ion-repo/django.md").read_text()
    for rule in ("API-FUZZING", "PROPERTY-TESTS", "SNAPSHOTS-IN-CHECK"):
        assert rule in rules


def test_a_nuxt_front_wires_playwright_recorder_and_e2e_tests(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="none", frontend="nuxt", size="large")
    front = project_dir / "frontend"
    package = json.loads((front / "package.json").read_text())
    # The browser of the pinned version, downloaded once, or the first run fails without it.
    assert package["scripts"]["test:e2e"] == "playwright install chromium && playwright test"
    assert package["scripts"]["e2e:record"] == "playwright codegen http://localhost:3000"
    assert "@playwright/test" in package["devDependencies"]
    assert (front / "playwright.config.ts").is_file()
    assert (front / "test/e2e/home.spec.ts").is_file()
    rules = (project_dir / ".claude/rules/ion-repo/nuxt.md").read_text()
    for rule in ("E2E-JOURNEYS", "SNAPSHOTS-IN-CHECK"):
        assert rule in rules


def test_a_nuxt_repos_own_vitest_setup_survives_an_update() -> None:
    kept = yaml.safe_load((TEMPLATE_DIR / "copier.yml").read_text())["_skip_if_exists"]

    assert "frontend/vitest.config.ts" in kept
    assert "frontend/test/unit/constants.spec.ts" in kept
    assert "frontend/test/nuxt/app.nuxt.spec.ts" in kept


def test_a_fleet_is_core_and_sites_at_the_root(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", frontend="astro", backend="none", fleet=True)

    answers = yaml.safe_load((project_dir / ".copier-answers.yml").read_text())
    assert (answers["fleet"], answers["frontend_dir"]) == (True, ".")
    for path in ("core/tooling/check.mjs", "core/fleet.toml", "core/package.json", "sites"):
        assert (project_dir / path).exists()
    assert (project_dir / "package.json").is_file()
    assert not (project_dir / "frontend").exists()
    workflow = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    assert workflow["jobs"]["frontend"]["with"]["scripts"] == "lint\ntest\ncheck:sites --all\n"
    charter = tomllib.loads((project_dir / "charter.toml").read_text())
    assert charter["ratchets"]["file-size"]["files"] == ["core/**", "sites/**"]
    assert "[SITE-TOML]" in (project_dir / ".claude/rules/ion-repo/astro.md").read_text()


def test_a_fleet_carries_what_a_sites_preview_needs(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", frontend="astro", backend="none", fleet=True)

    package = json.loads((project_dir / "package.json").read_text())
    assert package["devDependencies"]["wrangler"]
    assert "workerd: false" in (project_dir / "pnpm-workspace.yaml").read_text()
    assert "wrangler.jsonc" in (project_dir / "core/tooling/build.mjs").read_text()


def test_a_fleet_keeps_a_site_on_an_older_core_and_lets_it_leave(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", frontend="astro", backend="none", fleet=True)

    for tool in ("pins", "export", "tag"):
        assert (project_dir / f"core/tooling/{tool}.mjs").is_file()
    assert (project_dir / "core/tooling/test/pins.test.mjs").is_file()
    scripts = json.loads((project_dir / "package.json").read_text())["scripts"]
    assert scripts["core:tag"] == "node core/tooling/tag.mjs"
    assert scripts["export:site"] == "node core/tooling/export.mjs"
    # The tags are fetched in CI, the older cores' assemblies stay out of git and ESLint.
    workflow = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    assert workflow["jobs"]["frontend"]["with"]["fetch_tags"] is True
    assert ".fleet/" in (project_dir / ".gitignore").read_text().splitlines()
    assert ".fleet/**" in (project_dir / "eslint.config.mjs").read_text()


def test_the_pnpm_workflow_fetches_tags_only_when_asked() -> None:
    workflow = yaml.safe_load((TEMPLATE_DIR / ".github/workflows/pnpm.yml").read_text())

    assert workflow[True]["workflow_call"]["inputs"]["fetch_tags"]["default"] is False
    checkout = workflow["jobs"]["pnpm"]["steps"][0]
    assert checkout["with"]["fetch-tags"] == "${{ inputs.fetch_tags }}"


def test_a_site_alone_has_no_fleet_files(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", frontend="astro", backend="none")

    assert (project_dir / "frontend/package.json").is_file()
    for path in ("core", "sites", "package.json", "eslint.config.mjs"):
        assert not (project_dir / path).exists()
    workflow = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    assert workflow["jobs"]["frontend"]["with"]["scripts"] == (
        "lint\ntypecheck\n--if-present test\nbuild\n--if-present test:smoke\n"
    )


def test_a_released_fleet_scores_100_on_the_grid(
    tmp_path: Path, released: tuple[Path, str]
) -> None:
    project_dir = generate_released(
        released, tmp_path / "demo", frontend="astro", backend="none", fleet=True
    )
    site = project_dir / "sites/demo"
    shutil.copytree(project_dir / "core/templates/site", site)

    result = score.score_repo(project_dir)
    # The lockfile is written by `ion repo new` right after the template.
    assert {gap.rule for gap in result.gaps} <= {"LOCKED-DEPENDENCIES"}


def test_a_django_backend_monkeypatches_django_stubs_ext_at_startup(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none")

    project = tomllib.loads((project_dir / "backend/pyproject.toml").read_text())["project"]
    deps = {re.split(r"[<>=]", requirement)[0] for requirement in project["dependencies"]}
    assert "django-stubs-ext" in deps
    settings = (project_dir / "backend/config/settings.py").read_text()
    assert "import django_stubs_ext" in settings
    assert "django_stubs_ext.monkeypatch()" in settings


def test_astro_without_backend_keeps_no_backend_constants(tmp_path: Path) -> None:
    without_backend = generate(tmp_path / "site", frontend="astro", backend="none")
    with_backend = generate(tmp_path / "app", frontend="astro", backend="django")

    site_constants = (without_backend / "frontend/src/constants.ts").read_text()
    app_constants = (with_backend / "frontend/src/constants.ts").read_text()
    assert "BACKEND_" not in site_constants
    assert "SITE_LOCALE" in site_constants
    assert "BACKEND_DOWN" in app_constants


def test_a_django_backend_leaves_payments_off_by_default(tmp_path: Path) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none")
    backend = project_dir / "backend"

    assert not (backend / "payments").exists()
    assert "stripe" not in (backend / "pyproject.toml").read_text()
    assert "PAYMENT_PROVIDER" not in (backend / "config/settings.py").read_text()
    assert "payments_router" not in (backend / "config/api.py").read_text()


@pytest.mark.parametrize("provider", ["stripe", "helloasso"])
def test_a_django_backend_with_payments_ships_provider_switch_outbox_and_refunds(
    tmp_path: Path, provider: str
) -> None:
    project_dir = generate(tmp_path / "demo", backend="django", frontend="none", payments=provider)
    backend = project_dir / "backend"

    settings = (backend / "config/settings.py").read_text()
    assert '"payments",' in settings
    assert f'config("PAYMENT_PROVIDER", default="{provider}")' in settings
    assert "PAYMENT_PROVIDER=" in (backend / ".env.example").read_text()
    assert "stripe>=" in (backend / "pyproject.toml").read_text()
    assert 'api.add_router("/payments", payments_router)' in (backend / "config/api.py").read_text()
    for module in (
        "models",
        "money",
        "stripe_client",
        "helloasso_client",
        "webhooks",
        "api",
        "refunds",
        "helloasso_refunds",
        "jobs_handlers",
    ):
        assert (backend / f"payments/{module}.py").is_file()
    assert (backend / "payments/migrations/0001_initial.py").is_file()
    for test in ("money", "clients", "webhooks", "refunds"):
        assert (backend / f"tests/test_payments_{test}.py").is_file()
    charter = tomllib.loads((project_dir / "charter.toml").read_text())
    assert "payments" in charter["types"]["packages"]


def test_payments_refuses_celery_worker(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="jobs Outbox"):
        generate(
            tmp_path / "demo", backend="django", frontend="none", worker="celery", payments="stripe"
        )


@pytest.mark.parametrize("frontend", ["nuxt", "next", "astro"])
def test_a_front_alone_ships_a_smoke_test_that_ci_runs_after_the_build(
    tmp_path: Path, frontend: str
) -> None:
    project_dir = generate(tmp_path / "demo", backend="none", frontend=frontend)

    front = project_dir / "frontend"
    package = json.loads((front / "package.json").read_text())
    assert package["scripts"]["test:smoke"] == "node --test test/smoke.test.mjs"
    assert "SITE_TITLE = " in (front / "test/smoke.test.mjs").read_text()
    workflow = yaml.safe_load((project_dir / ".github/workflows/ci.yml").read_text())
    scripts = workflow["jobs"]["frontend"]["with"]["scripts"].splitlines()
    assert scripts[-2:] == ["build", "--if-present test:smoke"]


@pytest.mark.parametrize("frontend", ["nuxt", "next", "astro"])
def test_a_front_with_a_backend_has_no_smoke_test(tmp_path: Path, frontend: str) -> None:
    project_dir = generate(tmp_path / "demo", backend="fastapi", frontend=frontend)

    assert not (project_dir / "frontend/test/smoke.test.mjs").exists()
    assert "test:smoke" not in (project_dir / "frontend/package.json").read_text()
    assert "test:smoke" not in (project_dir / ".github/workflows/ci.yml").read_text()
