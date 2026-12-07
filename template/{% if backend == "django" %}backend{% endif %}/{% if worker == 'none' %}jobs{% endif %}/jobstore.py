"""APScheduler's Django job store, quieter: it logs only its own jobs and never inserts twice.

The jobs live in the project's database (PostgreSQL in production, SQLite in development and in
tests), so a restart loses no schedule and a job missed meanwhile is caught up once.
"""

from collections.abc import Callable
from typing import Any

from apscheduler import events
from apscheduler.job import Job
from apscheduler.jobstores.base import ConflictingIdError
from django_apscheduler.jobstores import DjangoJobStore
from django_apscheduler.models import DjangoJob

type Listener = Callable[[Any], int | None]


class OwnJobsDjangoJobStore(DjangoJobStore):
    """`django_apscheduler` listens to every event of the scheduler, those of the in-memory
    heartbeat job included, and its execution log has a foreign key to its own jobs: each of
    those events failed in the database. This store only handles the events of its own jobs.
    """

    def add_job(self, job: Job) -> None:
        # The library inserts and turns a unique violation into ConflictingIdError, on which
        # APScheduler (replace_existing) updates the job: one error line per job in PostgreSQL's
        # log at each start. Same result, without the error.
        if DjangoJob.objects.filter(id=job.id).exists():
            raise ConflictingIdError(job.id)
        super().add_job(job)

    def register_event_listeners(self) -> None:
        listeners: list[tuple[Listener, int]] = [
            (
                self.handle_submission_event,
                events.EVENT_JOB_SUBMITTED | events.EVENT_JOB_MAX_INSTANCES,
            ),
            (self.handle_execution_event, events.EVENT_JOB_EXECUTED),
            (self.handle_error_event, events.EVENT_JOB_ERROR | events.EVENT_JOB_MISSED),
        ]
        for handler, mask in listeners:
            self._scheduler.add_listener(self._own_jobs_only(handler), mask)

    def _own_jobs_only(self, handler: Listener) -> Listener:
        def listener(event: events.JobEvent) -> int | None:
            if event.jobstore != self._alias:
                return None
            return handler(event)

        return listener
