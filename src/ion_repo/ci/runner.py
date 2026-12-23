"""`ion repo ci`: replays a commit's CI on this machine and keeps the verdict on the commit.

For a repo whose GitHub CI does not run (minutes used up, repo without Actions): the commit is
checked out in a detached worktree, outside the repo, its dependencies installed as on GitHub
(frozen locks), then the jobs of `ci.yml` replayed. The verdict goes as a git note to origin,
where the deployment script reads it. The worktree of a killed `ion repo ci` (SIGKILL, closed
window) keeps its launcher's PID file, and the next run removes it.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from ion_repo.ci import cache
from ion_repo.ci.execution import Workspace, base_env, group_lanes, run_lanes, run_step, say
from ion_repo.ci.jobs import Plan, Step, plan_job
from ion_repo.ci.progress import (
    HEARTBEAT_SECONDS,
    PREPARATION_JOB,
    Estimator,
    Progress,
    durations_file,
    load_durations,
    read_progress_line,
    save_durations,
)
from ion_repo.ci.services import is_alive, remove_orphan_containers
from ion_repo.ci.verdict import (
    LEGACY_SUCCESS_LINES,
    SUCCESS_LINE,
    JobOutcome,
    Verdict,
    read_verdict,
    record_verdict,
)
from ion_repo.ci.verdict_cache import (
    is_cacheable,
    job_content_hash,
    job_folder,
    kept_verdicts,
    write_cached_verdict,
)
from ion_repo.ci.workflow import INFORMATIVE_WORKFLOWS, Job, load_jobs
from ion_repo.dev.processes import pnpm_install_command
from ion_repo.shell import KilnError, capture, require_container_engine, require_tools

CACHE_DIR = Path.home() / ".cache" / "ion-repo" / "ci"
LEGACY_CACHE_DIR = Path.home() / ".cache" / "kiln" / "ci"  # before ion-repo 0.4.15
SHORT_SHA = 12
PREPARATION = "setup"


def run_local_ci(
    root: Path,
    revision: str,
    skipped_jobs: frozenset[str],
    should_push: bool,
    should_keep: bool,
    is_cold: bool = False,
    keeps_verdicts: bool = True,
) -> Verdict:
    """Replays the CI of `revision`. `keeps_verdicts`: a job whose files did not change keeps its
    green verdict (`verdict_cache`); never for an attempt of `ci --fix`, all of it replayed."""
    require_tools("git", "uv")
    require_container_engine()
    if orphan_count := remove_orphan_containers():
        say(f"{orphan_count} containers of an interrupted ion repo ci removed")
    if orphan_count := _remove_orphan_workspaces(root):
        say(f"{orphan_count} worktrees of an interrupted ion repo ci removed")
    sha = capture(["git", "rev-parse", "--verify", f"{revision}^{{commit}}"], root)
    started_at, started = datetime.now().astimezone(), time.monotonic()
    workspace = _create_workspace(root, sha, is_cold)
    try:
        jobs = load_jobs(workspace.root)
        replayed = [job for job in jobs if job.is_replayable and job.name not in skipped_jobs]
        plans = [plan_job(job) for job in replayed]
        skipped = [(job.name, job.reason) for job in jobs if not job.is_replayable]
        gaps = _own_gaps(jobs, skipped_jobs)
        skipped += [(name, "left out by --skip") for name in sorted(skipped_jobs)]
        verdict_store = CACHE_DIR / "verdicts" / _repo_name(root)
        folders = {folder for plan in plans if (folder := job_folder(plan))}
        hashes = {
            plan.job.name: job_content_hash(workspace.root, sha, plan, folders)
            for plan in plans
            if is_cacheable(plan)
        }
        cached_from = (
            {} if is_cold or not keeps_verdicts else kept_verdicts(verdict_store, plans, hashes)
        )
        active_plans = [plan for plan in plans if plan.job.name not in cached_from]
        say(
            f"ion repo ci {sha[:SHORT_SHA]}: {len(active_plans)} jobs replayed, "
            f"{len(cached_from)} unchanged, {len(skipped)} not replayed"
        )
        for plan in plans:
            if source := cached_from.get(plan.job.name):
                say(f"[{plan.job.name}] ok (unchanged, verdict from {source[:SHORT_SHA]})")
        active_outcomes: list[JobOutcome] = []
        if active_plans:
            preparation = _preparation_steps(workspace.root, active_plans)
            total = len(preparation) + sum(len(plan.steps) for plan in active_plans)
            lanes_map = {
                lane: [plan.job.name for plan in lane_plans]
                for lane, lane_plans in group_lanes(active_plans).items()
            }
            durations_path = durations_file(CACHE_DIR, _repo_name(root))
            estimator = Estimator(
                lanes_map, load_durations(durations_path), has_setup=bool(preparation)
            )
            progress = Progress(
                progress_file(root, sha),
                sha,
                total,
                estimator=estimator,
                on_report=say,
                heartbeat_seconds=HEARTBEAT_SECONDS,
            )
            workspace = replace(workspace, progress=progress)
            active_outcomes = _prepare(active_plans, preparation, workspace) or run_lanes(
                active_plans, workspace
            )
            save_durations(durations_path, estimator.recorded_durations)
            for outcome in active_outcomes:
                if outcome.is_success and outcome.name in hashes:
                    write_cached_verdict(verdict_store, hashes[outcome.name], sha, outcome.name)
        if len(active_outcomes) == 1 and active_outcomes[0].name == PREPARATION:
            outcomes = active_outcomes
        else:
            by_name = {outcome.name: outcome for outcome in active_outcomes}
            outcomes = [
                by_name.get(plan.job.name)
                or JobOutcome(
                    plan.job.name,
                    is_success=True,
                    kept_from=cached_from.get(plan.job.name, "")[:SHORT_SHA],
                )
                for plan in plans
            ]
    finally:
        if workspace.progress:
            workspace.progress.close()
        _owner_file(workspace.root).unlink(missing_ok=True)
        if not should_keep:
            _remove_workspace(root, workspace.root)
    elapsed = time.monotonic() - started
    verdict = Verdict(sha, tuple(outcomes), tuple(skipped), started_at, elapsed, gaps)
    record_verdict(root, verdict, should_push)
    return verdict


def _own_gaps(jobs: list[Job], skipped_jobs: frozenset[str]) -> tuple[str, ...]:
    """Checks of ion-repo's own workflows left unplayed: only a third-party workflow, or one
    that can never fail, may stay so."""
    return tuple(
        job.name
        for job in jobs
        if job.kind
        and job.kind not in INFORMATIVE_WORKFLOWS
        and not job.is_replayable
        and job.name not in skipped_jobs
    )


def show_running_status(root: Path) -> bool:
    """Prints the progress line of the `ion repo ci` running in this repo; False if none."""
    wanted = re.compile(re.escape(_repo_name(root)) + r"-[0-9a-f]{12}\.pid")
    for cache_dir in (CACHE_DIR, LEGACY_CACHE_DIR):
        if not cache_dir.is_dir():
            continue
        for owner in sorted(cache_dir.iterdir()):
            if not wanted.fullmatch(owner.name):
                continue
            pid_text = owner.read_text().strip()
            if not (pid_text.isdigit() and is_alive(int(pid_text))):
                continue
            progress_path = owner.with_suffix(".progress")
            if progress_path.is_file():
                try:
                    data = json.loads(progress_path.read_text())
                    if isinstance(data, dict):
                        print(read_progress_line(data))
                        return True
                except OSError, ValueError:
                    pass
            print("0 % · starting")
            return True
    print("no ion repo ci running")
    return False


def show_verdict(root: Path, revision: str) -> bool:
    """Shows the commit's `ion repo ci` note; true if it says success."""
    sha = capture(["git", "rev-parse", "--verify", f"{revision}^{{commit}}"], root)
    note = read_verdict(root, sha)
    if note is None:
        if interrupted := _interrupted_run(root, sha):
            job, mtime = interrupted
            when = datetime.fromtimestamp(mtime).astimezone().strftime("%Y-%m-%d %H:%M")
            print(f"{sha[:SHORT_SHA]} was interrupted at {job}, {when} (ion repo ci {revision}).")
            return False
        print(f"{sha[:SHORT_SHA]} was never replayed by ion repo ci (ion repo ci {revision}).")
        return False
    print(note, end="")
    return note.startswith((SUCCESS_LINE, *LEGACY_SUCCESS_LINES))


def _interrupted_run(root: Path, sha: str) -> tuple[str, float] | None:
    """If a run of `sha` died without a verdict, returns `(job, mtime)` from its `.pid` and logs."""
    name = f"{_repo_name(root)}-{sha[:SHORT_SHA]}"
    for cache_dir in (CACHE_DIR, LEGACY_CACHE_DIR):
        owner = cache_dir / f"{name}.pid"
        if not owner.exists():
            continue
        pid_text = owner.read_text().strip()
        if pid_text.isdigit() and is_alive(int(pid_text)):
            return None
        log_dir = cache_dir / "logs" / name
        logs = list(log_dir.glob("*.log")) if log_dir.is_dir() else []
        if logs:
            latest = max(logs, key=lambda path: path.stat().st_mtime)
            job = re.sub(r"\.\d+$", "", latest.stem)
            return job, latest.stat().st_mtime
        return PREPARATION, owner.stat().st_mtime
    return None


def _create_workspace(root: Path, sha: str, is_cold: bool = False) -> Workspace:
    name = f"{_repo_name(root)}-{sha[:SHORT_SHA]}"
    worktree, log_dir = CACHE_DIR / name, CACHE_DIR / "logs" / name
    _remove_workspace(root, worktree)
    shutil.rmtree(log_dir, ignore_errors=True)
    log_dir.mkdir(parents=True)
    capture(["git", "worktree", "add", "--detach", str(worktree), sha], root)
    _owner_file(worktree).write_text(str(os.getpid()))
    store = None if is_cold else CACHE_DIR / "cache" / _repo_name(root)
    return Workspace(worktree, log_dir, f"ion-repo-ci-{name}", store)


def _repo_name(root: Path) -> str:
    # Name of the main tree, even when run from a worktree: the status line looks it up so.
    common_dir = capture(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], root)
    return Path(common_dir).parent.name


def progress_file(root: Path, sha: str) -> Path:
    """Progress of the `ion repo ci` replaying `sha`, read by the status line."""
    return CACHE_DIR / f"{_repo_name(root)}-{sha[:SHORT_SHA]}.progress"


def _owner_file(worktree: Path) -> Path:
    """PID of the `ion repo ci` using the worktree, next to it; gone once the run is over."""
    return worktree.with_name(f"{worktree.name}.pid")


def _remove_orphan_workspaces(root: Path) -> int:
    """Removes the repo's worktrees whose launching `ion repo ci` is dead; returns their number.

    A worktree without a PID file (kept by --keep) is never touched.
    """
    orphans = [
        owner.with_suffix("")
        for cache in (CACHE_DIR, LEGACY_CACHE_DIR)
        for owner in cache.glob(f"{_repo_name(root)}-*.pid")
        if not owner.read_text().strip().isdigit() or not is_alive(int(owner.read_text()))
    ]
    for worktree in orphans:
        _remove_workspace(root, worktree)
        shutil.rmtree(worktree.parent / "logs" / worktree.name / "cache", ignore_errors=True)
        _owner_file(worktree).unlink(missing_ok=True)
        worktree.with_name(f"{worktree.name}.progress").unlink(missing_ok=True)
    return len(orphans)


def _remove_workspace(root: Path, worktree: Path) -> None:
    if worktree.exists():
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(worktree)],
            cwd=root,
            capture_output=True,
            check=False,
        )
        shutil.rmtree(worktree, ignore_errors=True)
    subprocess.run(["git", "worktree", "prune"], cwd=root, capture_output=True, check=False)


def _preparation_steps(workspace_root: Path, plans: list[Plan]) -> list[Step]:
    """Installs the dependencies once for all jobs."""
    python_dirs = sorted({directory for plan in plans for directory in plan.python_dirs})
    pnpm_dirs = sorted({directory for plan in plans for directory in plan.pnpm_dirs})
    steps = [Step(f"uv sync {path}", "uv sync --locked", path) for path in python_dirs]
    steps += [front_install_step(workspace_root, path) for path in pnpm_dirs]
    return steps


def _prepare(plans: list[Plan], steps: list[Step], workspace: Workspace) -> list[JobOutcome]:
    """Runs the preparation steps; a failed outcome, otherwise nothing."""
    env = base_env({})
    log_path = workspace.log_dir / f"{PREPARATION}.log"
    if steps and workspace.progress:
        workspace.progress.start_job(PREPARATION_JOB)
    for step in steps:
        if not run_step(step, workspace.root, env, log_path, PREPARATION):
            if workspace.progress:
                workspace.progress.finish_job(PREPARATION_JOB, is_success=False)
            return [JobOutcome(PREPARATION, is_success=False, failed_step=step.label)]
        workspace.advance()
    if steps and workspace.progress:
        workspace.progress.finish_job(PREPARATION_JOB, is_success=True)
    if workspace.cache_dir is not None:
        front_dirs = sorted({directory for plan in plans for directory in plan.pnpm_dirs})
        cache.restore_node_caches(workspace.cache_dir, workspace.root, front_dirs)
    return []


def front_install_step(root: Path, path: str) -> Step:
    """Frozen install by the manager of the folder's lock: `npm ci` for an adopted npm repo,
    which `pnpm install` would leave with a pnpm-lock.yaml beside its package-lock.json."""
    argv = pnpm_install_command(root / path)
    return Step(f"{argv[0]} install {path}", shlex.join(argv), path)


def require_known_jobs(root: Path, names: frozenset[str]) -> None:
    known = {job.name for job in load_jobs(root)}
    unknown = sorted(names - known)
    if unknown:
        raise KilnError(f"unknown jobs in ci.yml: {', '.join(unknown)}")
