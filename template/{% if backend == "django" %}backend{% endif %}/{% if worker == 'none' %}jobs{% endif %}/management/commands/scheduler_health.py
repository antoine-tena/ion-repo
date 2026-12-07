"""Probe of the scheduler's container: fails when its heartbeat is missing or too old."""

from django.core.management.base import BaseCommand, CommandError

from jobs.heartbeat import HEARTBEAT_TTL, is_alive


class Command(BaseCommand):
    help = "Check that the scheduler still beats; a non-zero exit when it is frozen or stopped."

    def handle(self, *args: object, **options: object) -> None:
        if not is_alive():
            seconds = int(HEARTBEAT_TTL.total_seconds())
            raise CommandError(f"SCHEDULER DEGRADED: no heartbeat for more than {seconds} s")
        self.stdout.write(self.style.SUCCESS("Scheduler OK"))
