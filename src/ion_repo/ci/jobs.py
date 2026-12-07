"""Local steps of each reusable workflow of ion-repo, for `ion repo ci`.

Each planner follows, step by step, the workflow of the same name in `.github/workflows/`, with
its defaults (DEFAULTS, which tests/test_ci.py compares with the files). A workflow that changes
changes here in the same commit. The names of before kiln 0.4.0 (`charte`, `securite`,
`contrat-api`, French inputs) are still replayed: a project not yet updated cites them.
"""

import re
import shlex
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from ion_repo.ci.workflow import INLINE_KIND, Job

GENERATED_DIFF = "git diff --exit-code -- ':(top,attr:linguist-generated=true)'"
EXPORT_OPENAPI = "uv run python manage.py export_openapi --check --output ../openapi.json"
OASDIFF = (
    "docker.io/tufin/oasdiff:v1.39.0"
    "@sha256:d552b750fa6adcc7787c7d8f656d4a9c2a9768a46cfcd9b68ec7191ca583ea1e"
)
DEFAULTS: Mapping[str, Mapping[str, str]] = {
    "django": {
        "directory": "backend",
        "database": "app",
        "base": "",
        "postgres": "docker.io/library/postgres:16-alpine",
        "redis": "docker.io/library/redis:7-alpine",
        "env": "",
        "mypy": "true",
        "coverage": "true",
    },
    "python": {
        "directory": "backend",
        "database": "app",
        "postgres": "",
        "env": "",
        "mypy": "true",
        "coverage-floor": "80",
    },
    "api-contract": {
        "backend": "backend",
        "frontend": "frontend",
        "export": EXPORT_OPENAPI,
        "generate": "pnpm generate:api",
        "schema": "openapi.json",
        "breaking-base": "main",
        "env": "",
    },
    "charter": {},
    # `reports`: artifacts published on GitHub; locally, the logs stand for them.
    "pnpm": {
        "directory": "frontend",
        "pnpm": "",
        "manager": "pnpm",
        "scripts": "lint\ntypecheck\ntest\nbuild\n",
        "reports": "",
        "rapports": "",
    },
    "security": {
        "uv": "backend",
        "pnpm": "frontend",
        "pnpm-version": "",
        "manager": "pnpm",
        "maven": "",
        "audit-level": "high",
    },
    "secrets": {},
    "infra": {
        "image": "",
        "containerfiles": "",
        "shellcheck": "",
        "caddyfile": "",
        "compose": "",
        "setup": "",
        "preparation": "",
        "env": "",
    },
    # Relays of before kiln 0.4.0, with their inputs of that time.
    "charte": {},
    "contrat-api": {
        "back": "backend",
        "front": "frontend",
        "export": EXPORT_OPENAPI,
        "generation": "pnpm generate:api",
        "env": "",
    },
    "securite": {"uv": "backend", "pnpm": "frontend", "version-pnpm": "", "niveau": "high"},
}
# Workflow names of before kiln 0.4.0 → today's name.
RELAYS: Mapping[str, str] = {
    "charte": "charter",
    "contrat-api": "api-contract",
    "securite": "security",
}
# Inputs of before kiln 0.4.0 → today's name, whatever the workflow.
LEGACY_INPUTS: Mapping[str, str] = {
    "back": "backend",
    "couverture": "coverage",
    "dossier": "directory",
    "front": "frontend",
    "generation": "generate",
    "niveau": "audit-level",
    "rapports": "reports",
    "version-pnpm": "pnpm-version",
}
# gitleaks on the workstation (`mise use -g gitleaks`, `brew install gitleaks`): the same scan as
# the `secrets` workflow, over the whole history of the commit checked (HEAD), not every local
# branch: another branch in progress on the machine is not part of the verdict.
GITLEAKS_SCAN = """\
if ! command -v gitleaks >/dev/null; then
  echo "gitleaks is missing: mise use -g gitleaks (or brew install gitleaks)" >&2
  exit 1
fi
gitleaks git --redact --no-banner --verbose --log-opts=HEAD ."""
# OSV-Scanner on the workstation (`mise use -g osv-scanner`, `brew install osv-scanner`): the same
# audit of a Maven project as the `security` workflow.
OSV_SCAN = """\
if ! command -v osv-scanner >/dev/null; then
  echo "osv-scanner is missing: mise use -g osv-scanner (or brew install osv-scanner)" >&2
  exit 1
fi
osv-scanner --recursive ."""
# The same audit of every committed `Cargo.lock`; a repo without one needs no scanner.
CARGO_SCAN = """\
lockfiles=$(git ls-files ':(glob)**/Cargo.lock')
if [ -z "$lockfiles" ]; then
  echo "no Cargo.lock"
  exit 0
fi
if ! command -v osv-scanner >/dev/null; then
  echo "osv-scanner is missing: mise use -g osv-scanner (or brew install osv-scanner)" >&2
  exit 1
fi
osv-scanner $(printf -- '--lockfile=%s ' $lockfiles)"""
# Images of an `infra` job are tagged with the run's prefix (`ION_REPO_CI_PREFIX`, set by
# execution.py: container prefix, job, PID), lowercased as podman requires, and removed after.
IMAGE_PREFIX = '"${ION_REPO_CI_PREFIX,,}'
ACTIONLINT = "uvx --from actionlint-py actionlint -color -shellcheck= -pyflakes="
CADDY_IMAGE = "docker.io/library/caddy:2"
CADDY_VALIDATE = (
    "sh -c 'mkdir -p /var/log/caddy && "
    "caddy validate --adapter caddyfile --config /etc/caddy/Caddyfile'"
)
# Scripts of a `pnpm` job that write nothing shared (the part before a `:`).
PURE_SCRIPTS = ("lint", "typecheck", "test")
# Playwright's browsers, downloaded once per machine: `playwright install` is skipped when present.
PLAYWRIGHT_BROWSERS = Path.home() / ".cache" / "ms-playwright"
PLAYWRIGHT_INSTALL = "playwright install"
BACK_LANE = "back"
FRONT_LANE = "front"


@dataclass(frozen=True)
class Step:
    """A shell command run from `directory` (relative to the root of the worktree)."""

    label: str
    command: str
    directory: str = "."
    should_always_run: bool = False
    is_parallel: bool = False  # writes nothing the neighbouring steps read: may run beside them


@dataclass(frozen=True)
class Services:
    """Databases the job expects: podman images (empty = none) and the name of the database."""

    database: str
    postgres: str
    redis: str


@dataclass(frozen=True)
class Plan:
    job: Job
    steps: tuple[Step, ...]
    lane: str = FRONT_LANE
    env: Mapping[str, str] = field(default_factory=dict)
    services: Services | None = None
    python_dirs: tuple[str, ...] = ()
    pnpm_dirs: tuple[str, ...] = ()
    url_names: Mapping[str, str] = field(default_factory=dict)  # DATABASE_URL → the job's name
    is_after_build: bool = False  # runs after the other jobs of its lane (shared build folder)


def plan_job(job: Job) -> Plan:
    if job.kind == INLINE_KIND:
        return _inline(job)
    kind = RELAYS.get(job.kind, job.kind)
    given = {LEGACY_INPUTS.get(name, name): value for name, value in job.inputs.items()}
    inputs = {**DEFAULTS[kind], **given}
    return PLANNERS[kind](job, inputs)


def _inline(job: Job) -> Plan:
    commands = [_playwright_install(command) for command in job.commands]
    steps = tuple(
        Step(f"step {index}", command)
        for index, command in enumerate(commands)
        if command is not None
    )
    if not job.service_images:
        return Plan(job, steps)
    services = Services(
        job.database, job.service_images.get("postgres", ""), job.service_images.get("redis", "")
    )
    return Plan(
        job,
        steps,
        env=dict(job.env),
        services=services,
        url_names=job.url_names,
        is_after_build=True,
    )


def _playwright_install(command: str) -> str | None:
    """The command, or None if it only installs a browser the machine already has; without
    `--with-deps`, which asks root for system packages."""
    if PLAYWRIGHT_INSTALL not in command:
        return command
    if any(PLAYWRIGHT_BROWSERS.glob("chromium-*")):
        return None
    return command.replace(" --with-deps", "")


def parse_env(lines: str) -> dict[str, str]:
    """The `env` input of the workflows: one `KEY=value` variable per line."""
    pairs = (line.strip().split("=", 1) for line in lines.splitlines() if "=" in line)
    return {key.strip(): value for key, value in pairs}


def _django(job: Job, inputs: Mapping[str, str]) -> Plan:
    directory = inputs["directory"]
    steps = [
        Step("ruff", "uv run ruff check .\nuv run ruff format --check .", directory),
        Step("typing (charter types)", "charter types") if inputs["mypy"] == "true" else None,
        Step(
            "no missing migration",
            "uv run python manage.py makemigrations --check --dry-run",
            directory,
        ),
        Step(
            "pytest",
            "uv run pytest --cov --cov-branch --cov-report=xml --cov-report=term:skip-covered",
            directory,
        ),
        Step("coverage floors", "charter coverage") if inputs["coverage"] == "true" else None,
    ]
    database = inputs["base"] or inputs["database"]
    services = Services(database, inputs["postgres"], inputs["redis"])
    return Plan(
        job,
        tuple(step for step in steps if step is not None),
        lane=BACK_LANE,
        env=parse_env(inputs["env"]),
        services=services,
        python_dirs=(directory,),
    )


def _python(job: Job, inputs: Mapping[str, str]) -> Plan:
    directory = inputs["directory"]
    coverage = "--cov --cov-branch --cov-report=xml --cov-report=term:skip-covered"
    steps = [
        Step("ruff", "uv run ruff check .\nuv run ruff format --check .", directory),
        Step("mypy", "uv run mypy .", directory) if inputs["mypy"] == "true" else None,
        Step(
            "pytest",
            f"uv run pytest {coverage} --cov-fail-under={inputs['coverage-floor']}",
            directory,
        ),
    ]
    services = Services(inputs["database"], inputs["postgres"], "") if inputs["postgres"] else None
    return Plan(
        job,
        tuple(step for step in steps if step is not None),
        lane=BACK_LANE,
        env=parse_env(inputs["env"]),
        services=services,
        python_dirs=(directory,),
    )


# The project's own oasdiff settings, read when present at its root: `oasdiff-levels.txt` sets a
# check's severity (`response-property-enum-value-added INFO` for an error code list meant to
# grow), `oasdiff-ignore.txt` lists the breaks the project accepted (oasdiff's `--err-ignore`).
OASDIFF_CONFIG = (
    'mounts=""; options=""\n'
    "for pair in oasdiff-levels.txt:--severity-levels oasdiff-ignore.txt:--err-ignore; do\n"
    '  file="${pair%%:*}"; [ -f "$file" ] || continue\n'
    '  mounts="$mounts -v $PWD/$file:/specs/$file:ro"; options="$options ${pair#*:} /specs/$file"\n'
    "done\n"
)


def _breaking(schema: str, base: str) -> str:
    """The `breaking` job of api-contract.yml: the schema against the base branch's, by oasdiff."""
    return (
        f'base="$(mktemp)"; if ! git show "origin/{base}:{schema}" > "$base" 2>/dev/null; then\n'
        f'  echo "No {schema} on {base} yet: nothing to compare."; exit 0\nfi\n'
        f"{OASDIFF_CONFIG}"
        f'podman run --rm -v "$base:/specs/base.json:ro" -v "$PWD/{schema}:/specs/head.json:ro" '
        "$mounts "
        f"{OASDIFF} breaking /specs/base.json /specs/head.json --fail-on ERR $options"
    )


def _contract(job: Job, inputs: Mapping[str, str]) -> Plan:
    base = inputs.get("breaking-base", "main")
    breaking = (
        (
            Step(
                "no route broken against the base branch",
                _breaking(inputs.get("schema", "openapi.json"), base),
            ),
        )
        if base
        else ()
    )
    steps = (
        Step("openapi.json matches the code", inputs["export"], inputs["backend"]),
        Step(
            "types and input rules match the schema",
            f"{inputs['generate']}\n{GENERATED_DIFF}",
            inputs["frontend"],
        ),
        *breaking,
    )
    return Plan(
        job,
        steps,
        env=parse_env(inputs["env"]),
        python_dirs=(inputs["backend"],),
        pnpm_dirs=(inputs["frontend"],),
    )


def _charter(job: Job, inputs: Mapping[str, str]) -> Plan:
    return Plan(job, (Step("charter", "charter"),))


def _is_pure(script: str) -> bool:
    """Lint, typecheck and unit tests only read the sources; build and Lighthouse write."""
    return re.split(r"[:\s]", script, maxsplit=1)[0] in PURE_SCRIPTS


def _pnpm(job: Job, inputs: Mapping[str, str]) -> Plan:
    directory = inputs["directory"]
    scripts = [line.strip() for line in inputs["scripts"].splitlines() if line.strip()]
    run = "npm run" if inputs["manager"] == "npm" else "pnpm"
    steps = tuple(
        Step(f"{run} {script}", f"{run} {script}", directory, is_parallel=_is_pure(script))
        for script in scripts
    )
    return Plan(job, steps, pnpm_dirs=(directory,))


def _security(job: Job, inputs: Mapping[str, str]) -> Plan:
    audit_command = "uv audit --locked --preview-features audit-command"
    steps = [
        Step(f"uv audit {directory}", audit_command, directory)
        for directory in inputs["uv"].split()
    ]
    if inputs["pnpm"]:
        level = inputs["audit-level"]
        if inputs.get("manager") == "npm":
            name, audit = "npm audit", f"npm audit --omit=dev --audit-level {level}"
        else:
            name, audit = "pnpm audit", f"pnpm audit --prod --audit-level {level}"
        steps.append(Step(name, audit, inputs["pnpm"], should_always_run=True))
    if inputs["maven"]:
        steps.append(Step("OSV-Scanner (Maven)", OSV_SCAN, inputs["maven"], should_always_run=True))
    steps.append(Step("OSV-Scanner (Cargo)", CARGO_SCAN, should_always_run=True))
    return Plan(job, tuple(steps))


def _secrets(job: Job, inputs: Mapping[str, str]) -> Plan:
    return Plan(job, (Step("gitleaks (whole history)", GITLEAKS_SCAN),))


def _image_tag(name: str) -> str:
    """The local tag of an image of an `infra` job, built from the run's prefix."""
    safe = re.sub(r"[^a-z0-9_.-]+", "-", name.lower()).strip("-.") or "root"
    return f'{IMAGE_PREFIX}-{safe}"'


def _compose_command(inputs: Mapping[str, str]) -> str:
    setup = inputs["preparation"] or inputs["setup"]
    variables = "\n".join(line for line in inputs["env"].splitlines() if line.strip())
    return (
        f"SETUP={shlex.quote(setup)}\n"
        '[ -z "$SETUP" ] || bash -c "$SETUP"\n'
        f"set -a\neval {shlex.quote(variables)}\nset +a\n"
        f"uvx podman-compose -f {shlex.quote(inputs['compose'])} config > /dev/null"
    )


def _infra(job: Job, inputs: Mapping[str, str]) -> Plan:
    """infra.yml: each step only when its input is set; images removed whatever happens."""
    steps: list[Step] = []
    tags: list[str] = []
    for directory in inputs["image"].split():
        tags.append(_image_tag(Path(directory.rstrip("/")).name))
        command = f"podman build --pull -t {tags[-1]} {shlex.quote(directory)}"
        steps.append(Step(f"podman build {directory}", command))
    for containerfile in inputs["containerfiles"].split():
        tags.append(_image_tag(str(Path(containerfile).parent)))
        command = f"podman build --pull -f {shlex.quote(containerfile)} -t {tags[-1]} ."
        steps.append(Step(f"podman build -f {containerfile} .", command))
    steps.append(Step("actionlint (GitHub workflows)", ACTIONLINT))
    if inputs["shellcheck"]:
        steps.append(
            Step("shellcheck", f"uvx --from shellcheck-py shellcheck {inputs['shellcheck']}")
        )
    if inputs["caddyfile"]:
        mount = f'"$PWD/"{shlex.quote(inputs["caddyfile"])}:/etc/caddy/Caddyfile:ro,Z'
        steps.append(
            Step("Caddyfile", f"podman run --rm -v {mount} {CADDY_IMAGE} {CADDY_VALIDATE}")
        )
    if inputs["compose"]:
        steps.append(Step("compose stack", _compose_command(inputs)))
    if tags:
        removal = f"podman rmi -f {' '.join(tags)} >/dev/null 2>&1 || true"
        steps.append(Step("remove the images built", removal, should_always_run=True))
    return Plan(job, tuple(steps))


PLANNERS: Mapping[str, Callable[[Job, Mapping[str, str]], Plan]] = {
    "django": _django,
    "python": _python,
    "api-contract": _contract,
    "charter": _charter,
    "pnpm": _pnpm,
    "security": _security,
    "secrets": _secrets,
    "infra": _infra,
}
