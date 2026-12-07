"""The scheduler: which jobs run and when, and how they are kept in step with the settings.

One process runs it (`manage.py run_scheduler`). The jobs are stored in the database; at each start
they are rewritten from `job_specs()` and any stored job that is no longer wanted (a retention
period that was unset) is removed, so the settings, not the history of deployments, decide.
"""

from collections.abc import Callable
from dataclasses import dataclass

from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.base import BaseTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from django.conf import settings
from django.utils import timezone

from jobs import periodic
from jobs.heartbeat import HEARTBEAT_INTERVAL_SECONDS
from jobs.jobstore import OwnJobsDjangoJobStore

MEMORY_JOBSTORE = "memory"
HEARTBEAT_JOB_ID = "scheduler_heartbeat"
DISPATCH_SECONDS = 5
# A job missed during a restart is caught up once, within the hour.
MISFIRE_GRACE_SECONDS = 3600


@dataclass(frozen=True)
class JobSpec:
    job_id: str
    func: Callable[[], None]
    trigger: BaseTrigger


def _daily(hour: int, minute: int = 0) -> CronTrigger:
    # In the project's time zone: "9 o'clock" is not 9 UTC ([TIME-ZONE]).
    return CronTrigger(hour=hour, minute=minute, timezone=settings.TIME_ZONE)


def job_specs() -> list[JobSpec]:
    """The jobs wanted now. The erasure of inactive accounts is wanted only when the project has
    set a retention period: it has no default, the period is the project's decision."""
    specs = [
        JobSpec(
            "outbox_dispatch",
            periodic.dispatch_outbox_job,
            IntervalTrigger(seconds=DISPATCH_SECONDS),
        ),
        JobSpec("outbox_purge", periodic.purge_outbox_job, _daily(4, 30)),
        JobSpec(
            "day_before_reminders", periodic.send_reminders_job, _daily(settings.REMINDER_HOUR)
        ),
    ]
    if settings.PRIVACY_RETENTION_DAYS > 0:
        specs.append(JobSpec("erase_inactive_users", periodic.erase_inactive_users_job, _daily(3)))
    return specs


def build_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(
        timezone=settings.TIME_ZONE,
        job_defaults={
            "misfire_grace_time": MISFIRE_GRACE_SECONDS,
            "coalesce": True,
            "max_instances": 1,
        },
    )
    scheduler.add_jobstore(OwnJobsDjangoJobStore(), "default")
    # The heartbeat belongs to this process alone: nothing to persist, nothing for another one.
    scheduler.add_jobstore(MemoryJobStore(), MEMORY_JOBSTORE)
    return scheduler


def sync_jobs(scheduler: BackgroundScheduler) -> list[str]:
    """Store the wanted jobs, remove the stored ones nobody wants; the ids kept, sorted."""
    specs = job_specs()
    for spec in specs:
        scheduler.add_job(
            spec.func,
            trigger=spec.trigger,
            id=spec.job_id,
            jobstore="default",
            replace_existing=True,
        )
    wanted = {spec.job_id for spec in specs}
    for job in scheduler.get_jobs(jobstore="default"):
        if job.id not in wanted:
            scheduler.remove_job(job.id, jobstore="default")
    scheduler.add_job(
        periodic.beat_job,
        trigger=IntervalTrigger(seconds=HEARTBEAT_INTERVAL_SECONDS),
        id=HEARTBEAT_JOB_ID,
        jobstore=MEMORY_JOBSTORE,
        replace_existing=True,
        next_run_time=timezone.now(),
    )
    return sorted(wanted | {HEARTBEAT_JOB_ID})
