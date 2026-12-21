"""Local steps of `infra.yml` for `ion repo ci`: images built by podman, actionlint, shellcheck,
Caddyfile and compose validation. Planner registered in jobs.py (`PLANNERS["infra"]`)."""

import re
import shlex
from collections.abc import Mapping
from pathlib import Path

from ion_repo.ci.jobs import Plan, Step
from ion_repo.ci.workflow import Job
from ion_repo.shell import compose_label, container_engine

# Images of an `infra` job are tagged with the run's prefix (`ION_REPO_CI_PREFIX`, set by
# execution.py: container prefix, job, PID), lowercased as podman requires, and removed after.
IMAGE_PREFIX = '"${ION_REPO_CI_PREFIX,,}'
ACTIONLINT = "uvx --from actionlint-py actionlint -color -shellcheck= -pyflakes="
CADDY_IMAGE = "docker.io/library/caddy:2"
CADDY_VALIDATE = (
    "sh -c 'mkdir -p /var/log/caddy && "
    "caddy validate --adapter caddyfile --config /etc/caddy/Caddyfile'"
)


def _image_tag(name: str) -> str:
    """The local tag of an image of an `infra` job, built from the run's prefix."""
    safe = re.sub(r"[^a-z0-9_.-]+", "-", name.lower()).strip("-.") or "root"
    return f'{IMAGE_PREFIX}-{safe}"'


def _compose_command(engine: str, inputs: Mapping[str, str]) -> str:
    setup = inputs["preparation"] or inputs["setup"]
    variables = "\n".join(line for line in inputs["env"].splitlines() if line.strip())
    compose_cmd = f"uvx {compose_label(engine)}" if engine == "podman" else compose_label(engine)
    # A preparation with sudo is written for a disposable runner: never replayed on this machine.
    return (
        f"SETUP={shlex.quote(setup)}\n"
        'case "$SETUP" in\n'
        '  "") ;;\n'
        '  *"sudo "*) echo "preparation skipped here: it needs sudo, made for the runner" ;;\n'
        '  *) bash -c "$SETUP" ;;\n'
        "esac\n"
        f"set -a\neval {shlex.quote(variables)}\nset +a\n"
        f"{compose_cmd} -f {shlex.quote(inputs['compose'])} config > /dev/null"
    )


def _caddy_command(engine: str, mount: str) -> str:
    """Validate the Caddyfile with throwaway certificates in /etc/caddy/certs.

    A Caddyfile may name `tls <cert> <key>` files that only exist on the server; the GitHub
    workflow's `preparation` creates stand-ins, so the local replay does the same, in a temporary
    directory it removes afterwards.
    """
    certs = (
        'certs="$(mktemp -d)" && '
        "openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=ci "
        '-keyout "$certs/annski.fr.key" -out "$certs/annski.fr.pem" 2>/dev/null && '
        'chmod 644 "$certs"/*'
    )
    run = (
        f'{engine} run --rm -v {mount} -v "$certs":/etc/caddy/certs:ro,Z '
        f"{CADDY_IMAGE} {CADDY_VALIDATE}"
    )
    return f'{certs} && {{ {run}; status=$?; rm -rf "$certs"; exit $status; }}'


def plan_infra(job: Job, inputs: Mapping[str, str]) -> Plan:
    """infra.yml: each step only when its input is set; images removed whatever happens."""
    engine = container_engine() or "podman"
    steps: list[Step] = []
    tags: list[str] = []
    for directory in inputs["image"].split():
        tags.append(_image_tag(Path(directory.rstrip("/")).name))
        command = f"{engine} build --pull -t {tags[-1]} {shlex.quote(directory)}"
        steps.append(Step(f"{engine} build {directory}", command))
    for containerfile in inputs["containerfiles"].split():
        tags.append(_image_tag(str(Path(containerfile).parent)))
        command = f"{engine} build --pull -f {shlex.quote(containerfile)} -t {tags[-1]} ."
        steps.append(Step(f"{engine} build -f {containerfile} .", command))
    steps.append(Step("actionlint (GitHub workflows)", ACTIONLINT))
    if inputs["shellcheck"]:
        steps.append(
            Step("shellcheck", f"uvx --from shellcheck-py shellcheck {inputs['shellcheck']}")
        )
    if inputs["caddyfile"]:
        mount = f'"$PWD/"{shlex.quote(inputs["caddyfile"])}:/etc/caddy/Caddyfile:ro,Z'
        steps.append(Step("Caddyfile", _caddy_command(engine, mount)))
    if inputs["compose"]:
        steps.append(Step("compose stack", _compose_command(engine, inputs)))
    if tags:
        removal = f"{engine} rmi -f {' '.join(tags)} >/dev/null 2>&1 || true"
        steps.append(Step("remove the images built", removal, should_always_run=True))
    return Plan(job, tuple(steps))
