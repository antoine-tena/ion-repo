"""Content-keyed job verdicts for `ion repo ci`: a job whose files did not change keeps its green
verdict from an earlier commit, for a week.

A verdict opens a deployment, so the key errs on the side of replaying. A test may read a file
outside its folder (`../openapi.json`, a compose file): the back's and the front's jobs are keyed on
the whole repo, minus what they cannot depend on (the other's folder, `docs/`, the root's `.md`).
The key also holds the commands themselves and ion-repo's version. Jobs that answer for something
else than the files are always replayed (`is_cacheable`): an audit (new advisories), the secret scan
(the history), the charter (waivers expire).
"""

import hashlib
import json
import subprocess
import time
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path

from ion_repo.ci.jobs import DEFAULTS, LEGACY_INPUTS, RELAYS, Plan
from ion_repo.ci.workflow import INLINE_KIND, Job
from ion_repo.versions import installed_build, installed_version

MAX_AGE_SECONDS = 7 * 24 * 3600
ALWAYS_REPLAYED = frozenset({"security", "secrets", "charter"})
FOLDER_KINDS = frozenset({"django", "python", "pnpm"})
DOCS_DIRECTORY = "docs"


def is_cacheable(plan: Plan) -> bool:
    """Whether the job's result depends on the repo's files alone."""
    if RELAYS.get(plan.job.kind, plan.job.kind) in ALWAYS_REPLAYED:
        return False
    return not any("audit" in step.command for step in plan.steps)


def kept_verdicts(store: Path, plans: Sequence[Plan], hashes: Mapping[str, str]) -> dict[str, str]:
    """The jobs that keep their verdict, each with the commit it comes from. A job reading the
    build of another one (an inline end-to-end job) needs the front's jobs run beside it."""
    kept = {
        plan.job.name: source
        for plan in plans
        if (source := read_cached_verdict(store, hashes.get(plan.job.name, "")))
    }
    if any(plan.job.kind == INLINE_KIND and plan.job.name not in kept for plan in plans):
        for plan in plans:
            if RELAYS.get(plan.job.kind, plan.job.kind) == "pnpm":
                kept.pop(plan.job.name, None)
    return kept


def job_content_hash(root: Path, sha: str, plan: Plan, other_folders: Collection[str] = ()) -> str:
    """SHA-256 of the job's definition and the git tree/blob hashes of the files it reads;
    `other_folders`: those of the repo's other back and front jobs."""
    paths = _watched_paths(root, sha, plan, other_folders)
    payload = {
        "ion-repo": installed_build() or installed_version(),
        "job": _job_signature(plan.job),
        "steps": [(step.directory, step.command) for step in plan.steps],
        "paths": {path: _git_object_hash(root, sha, path) for path in paths},
        "extra": _extra_refs(root, plan),
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def read_cached_verdict(store: Path, content_hash: str) -> str | None:
    """Returns the commit SHA of a green cached verdict for `content_hash`, or None."""
    path = store / f"{content_hash}.json"
    if not path.is_file():
        return None
    try:
        if time.time() - path.stat().st_mtime > MAX_AGE_SECONDS:
            path.unlink()
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    if not isinstance(data, dict) or data.get("is_success") is not True:
        return None
    sha = data.get("sha")
    return sha if isinstance(sha, str) and sha else None


def write_cached_verdict(store: Path, content_hash: str, sha: str, job_name: str) -> None:
    """Records a green job verdict under `content_hash` atomically."""
    store.mkdir(parents=True, exist_ok=True)
    path = store / f"{content_hash}.json"
    temporary = path.with_suffix(".json.tmp")
    payload = {"sha": sha, "job": job_name, "is_success": True}
    temporary.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _job_signature(job: Job) -> Mapping[str, object]:
    if job.kind == INLINE_KIND:
        return {
            "name": job.name,
            "kind": job.kind,
            "commands": list(job.commands),
            "service_images": dict(job.service_images),
            "database": job.database,
            "env": dict(job.env),
            "url_names": dict(job.url_names),
        }
    kind = RELAYS.get(job.kind, job.kind)
    given = {LEGACY_INPUTS.get(name, name): value for name, value in job.inputs.items()}
    return {"name": job.name, "kind": kind, "inputs": {**DEFAULTS[kind], **given}}


def _normalized_inputs(job: Job) -> dict[str, str]:
    kind = RELAYS.get(job.kind, job.kind)
    given = {LEGACY_INPUTS.get(name, name): value for name, value in job.inputs.items()}
    return {**DEFAULTS[kind], **given}


def job_folder(plan: Plan) -> str | None:
    """The folder of a back or front job, whose files the other side's job does not read."""
    if RELAYS.get(plan.job.kind, plan.job.kind) not in FOLDER_KINDS:
        return None
    return _normalized_inputs(plan.job)["directory"].strip("/")


def _watched_paths(root: Path, sha: str, plan: Plan, other_folders: Collection[str]) -> list[str]:
    job = plan.job
    if job.kind == INLINE_KIND:
        return [""]
    kind = RELAYS.get(job.kind, job.kind)
    inputs = _normalized_inputs(job)
    paths = (
        _repo_without(root, sha, set(other_folders) - {job_folder(plan)})
        if kind in FOLDER_KINDS
        else _paths_for_kind(kind, inputs)
    )
    # Collapse to [""] whenever the whole repo tree is already included.
    cleaned = {p.strip("/") if p not in ("", ".") else "" for p in paths}
    return [""] if "" in cleaned else sorted(cleaned)


def _repo_without(root: Path, sha: str, folders: Collection[str]) -> list[str]:
    """The repo's top-level entries, `folders`, the docs and the root's Markdown aside."""
    listing = subprocess.run(
        ["git", "ls-tree", "--name-only", sha],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    entries = listing.stdout.splitlines() if listing.returncode == 0 else []
    if not entries:
        return [""]
    return [
        entry
        for entry in entries
        if entry not in folders and entry != DOCS_DIRECTORY and not entry.endswith(".md")
    ]


def _paths_for_kind(kind: str, inputs: Mapping[str, str]) -> list[str]:
    if kind == "api-contract":
        return [
            inputs["backend"],
            inputs["frontend"],
            inputs.get("schema", "openapi.json"),
            "oasdiff-levels.txt",
            "oasdiff-ignore.txt",
        ]
    if kind == "infra":
        paths = [".github/workflows", *inputs["image"].split(), *inputs["shellcheck"].split()]
        if inputs["containerfiles"]:
            paths.append("")
        if inputs["caddyfile"]:
            paths.append(inputs["caddyfile"])
        if inputs["compose"]:
            paths.append(inputs["compose"])
        return paths
    # A kind this module does not know reads the whole repo.
    return [""]


def _extra_refs(root: Path, plan: Plan) -> dict[str, str]:
    if plan.job.kind == INLINE_KIND:
        return {}
    kind = RELAYS.get(plan.job.kind, plan.job.kind)
    if kind != "api-contract":
        return {}
    inputs = _normalized_inputs(plan.job)
    base = inputs.get("breaking-base", "main")
    if not base:
        return {}
    schema = inputs.get("schema", "openapi.json").strip("/")
    return {f"origin/{base}:{schema}": _git_rev_parse(root, f"origin/{base}:{schema}")}


def _git_object_hash(root: Path, sha: str, path: str) -> str:
    spec = f"{sha}^{{tree}}" if path in ("", ".") else f"{sha}:{path.strip('/')}"
    return _git_rev_parse(root, spec)


def _git_rev_parse(root: Path, spec: str) -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "--verify", spec],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.stdout.strip() if completed.returncode == 0 else "missing"
