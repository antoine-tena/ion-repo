"""Reading a project's `ci.yml`: its jobs, and what `ion repo ci` can replay of them.

`ci.yml` remains the only description of the CI, except for a plugin without code that has none:
its charter and its secret scan are replayed all the same.

A job calling a reusable workflow of ion-repo is replayed with the same parameters (`with:`); a job
written in the project is if it only does `run:` steps after the checkout. The others are listed
as not replayed: the verdict says so.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

import yaml

from ion_repo.shell import KilnError
from ion_repo.stack import is_plugin_alone

CI_WORKFLOW = Path(".github/workflows/ci.yml")
ION_REPO_WORKFLOW = re.compile(
    r"antoine-tena/(?:ion-repo|kiln)/\.github/workflows/(?P<name>[\w-]+)\.yml@"
)
CHECKOUT_ACTION = "actions/checkout@"
# Actions that only prepare or report on GitHub's runner: a local replay has no use for them.
GITHUB_ONLY_ACTIONS = (
    CHECKOUT_ACTION,
    "astral-sh/setup-uv@",
    "pnpm/action-setup@",
    "actions/setup-node@",
    "actions/upload-artifact@",
)
# Services an inline job may declare and `ion repo ci` can start: the Django job's databases.
REPLAYABLE_SERVICES = ("postgres", "redis")
URL_SCHEMES = {"DATABASE_URL": ("postgres://", "postgresql://"), "REDIS_URL": ("redis://",)}
DEFAULT_IMAGE_REGISTRY = "docker.io/library/"
# Reusable workflows of ion-repo that `ion repo ci` can replay (see jobs.py).
REPLAYABLE_WORKFLOWS = frozenset(
    {"django", "python", "api-contract", "charter", "pnpm", "security", "secrets", "infra", "sbom"}
    | {"contrat-api", "charte", "securite"}  # names before kiln 0.4.0
)
INLINE_KIND = "inline"
# Workflows that can never fail (`continue-on-error`): leaving one unplayed hides no check.
INFORMATIVE_WORKFLOWS = frozenset({"sbom"})


@dataclass(frozen=True)
class Job:
    """A job of `ci.yml`: its kind (ion-repo workflow, `inline`, or empty) and its parameters."""

    name: str
    kind: str
    inputs: dict[str, str] = field(default_factory=dict)
    commands: tuple[str, ...] = ()
    reason: str = ""
    service_images: Mapping[str, str] = field(default_factory=dict)  # postgres / redis → image
    database: str = ""  # POSTGRES_DB of the job's postgres service
    env: Mapping[str, str] = field(default_factory=dict)  # the job's `env`, minus its URLs
    url_names: Mapping[str, str] = field(default_factory=dict)  # DATABASE_URL → job's variable

    @property
    def is_replayable(self) -> bool:
        return not self.reason


# The jobs the template's `ci.yml` gives a plugin without code, under the same names.
PLUGIN_ALONE_JOBS = (Job("charter", "charter"), Job("secrets-scan", "secrets"))


def load_jobs(root: Path) -> list[Job]:
    """The jobs of the project's `ci.yml`, in file order."""
    workflow_path = root / CI_WORKFLOW
    if not workflow_path.exists():
        if is_plugin_alone(root):
            return list(PLUGIN_ALONE_JOBS)
        raise KilnError(f"no {CI_WORKFLOW}: nothing to replay")
    workflow = yaml.safe_load(workflow_path.read_text())
    jobs = workflow.get("jobs") if isinstance(workflow, dict) else None
    if not isinstance(jobs, dict):
        raise KilnError(f"{CI_WORKFLOW} declares no job")
    return [parse_job(str(name), definition) for name, definition in jobs.items()]


def parse_job(name: str, definition: object) -> Job:
    if not isinstance(definition, dict):
        return Job(name, "", reason="unreadable definition")
    uses = definition.get("uses")
    if isinstance(uses, str):
        return _reusable_job(name, uses, definition.get("with"))
    return _inline_job(name, definition)


def _reusable_job(name: str, uses: str, raw_inputs: object) -> Job:
    match = ION_REPO_WORKFLOW.search(uses)
    if match is None:
        return Job(name, "", reason=f"workflow hors ion-repo ({uses})")
    kind = match["name"]
    if kind not in REPLAYABLE_WORKFLOWS:
        return Job(name, kind, reason=f"workflow {kind} not replayed locally yet")
    pairs = raw_inputs.items() if isinstance(raw_inputs, dict) else ()
    inputs = {str(key): _input_text(value) for key, value in pairs}
    return Job(name, kind, inputs)


def _input_text(value: object) -> str:
    """A `with:` parameter as GitHub passes it: booleans in lowercase, the rest as text."""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _inline_job(name: str, definition: dict[str, object]) -> Job:
    raw_services = definition.get("services")
    if raw_services and not _has_only_replayable_services(raw_services):
        return Job(name, INLINE_KIND, reason="services of its own")
    steps = definition.get("steps")
    if not isinstance(steps, list):
        return Job(name, INLINE_KIND, reason="no step")
    commands: list[str] = []
    for step in steps:
        uses = step.get("uses") if isinstance(step, dict) else None
        if isinstance(uses, str) and uses.startswith(GITHUB_ONLY_ACTIONS):
            continue
        command = step.get("run") if isinstance(step, dict) else None
        if not isinstance(command, str) or set(step) - {"name", "run", "working-directory"}:
            return Job(name, INLINE_KIND, reason="steps other than commands")
        directory = str(step.get("working-directory", "."))
        commands.append(f"cd {directory}\n{command}" if directory != "." else command)
    job = Job(name, INLINE_KIND, commands=tuple(commands))
    return _with_services(job, raw_services, definition.get("env"))


def _has_only_replayable_services(raw_services: object) -> bool:
    if not isinstance(raw_services, dict):
        return False
    return all(
        key in REPLAYABLE_SERVICES
        and isinstance(service, dict)
        and isinstance(service.get("image"), str)
        for key, service in raw_services.items()
    )


def _with_services(job: Job, raw_services: object, raw_env: object) -> Job:
    """The job with its databases and its `env`; the URLs of the databases are told apart."""
    if not isinstance(raw_services, dict):
        return job
    images = {key: _qualified(str(service["image"])) for key, service in raw_services.items()}
    postgres = raw_services.get("postgres", {})
    database = str((postgres.get("env") or {}).get("POSTGRES_DB", "app"))
    env_pairs = raw_env.items() if isinstance(raw_env, dict) else ()
    url_names: dict[str, str] = {}
    env: dict[str, str] = {}
    for key, value in env_pairs:
        url_kind = next(
            (kind for kind, schemes in URL_SCHEMES.items() if str(value).startswith(schemes)), ""
        )
        if url_kind:
            url_names[url_kind] = str(key)
        else:
            env[str(key)] = _input_text(value)
    return replace(job, service_images=images, database=database, env=env, url_names=url_names)


def _qualified(image: str) -> str:
    """podman refuses short image names on a machine without a registry list."""
    return image if "/" in image else f"{DEFAULT_IMAGE_REGISTRY}{image}"
