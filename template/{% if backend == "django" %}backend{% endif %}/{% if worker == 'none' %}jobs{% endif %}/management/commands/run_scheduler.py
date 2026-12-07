"""Run the scheduler: the Outbox dispatcher, the reminders and the periodic jobs, in one process."""

import signal
import threading

from django.core.management.base import BaseCommand

from jobs.heartbeat import beat
from jobs.scheduler import build_scheduler, sync_jobs

SHUTDOWN_POLL_SECONDS = 60


class Command(BaseCommand):
    help = "Run the scheduler (one process only): Outbox dispatcher, reminders, periodic jobs."

    def handle(self, *args: object, **options: object) -> None:
        shutdown = threading.Event()
        # SIGTERM, the normal stop of a container, raises nothing without a handler: it only
        # wakes the main loop, which then shuts the scheduler down.
        for signum in (signal.SIGTERM, signal.SIGINT):
            signal.signal(signum, lambda *_: shutdown.set())
        scheduler = build_scheduler()
        beat()
        try:
            # Paused while the stored jobs are brought in step with the settings: a job nobody
            # wants any more must not run once more.
            scheduler.start(paused=True)
            job_ids = ", ".join(sync_jobs(scheduler))
            scheduler.resume()
            self.stdout.write(self.style.SUCCESS(f"Scheduler started, jobs: {job_ids}."))
            while not shutdown.wait(timeout=SHUTDOWN_POLL_SECONDS):
                pass
        finally:
            if scheduler.running:
                scheduler.shutdown()
