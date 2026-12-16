"""Erase the accounts not seen for a given number of days (end of the retention period)."""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandParser
from django.utils import timezone

from privacy.retention import erase_inactive_users


class Command(BaseCommand):
    help = "Erase (anonymise) the accounts not seen for N days; --dry-run only counts them."

    def add_arguments(self, parser: CommandParser) -> None:
        # No default: the retention period is a decision of the project, not of the template.
        parser.add_argument("--older-than-days", type=int, required=True)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args: object, **options: object) -> None:
        cutoff = timezone.now() - timedelta(days=int(str(options["older_than_days"])))
        report = erase_inactive_users(last_seen_before=cutoff, dry_run=bool(options["dry_run"]))
        verb = "would erase" if options["dry_run"] else "erased"
        self.stdout.write(f"{verb} {len(report.erased_ids)}, blocked {len(report.blocked_ids)}")
