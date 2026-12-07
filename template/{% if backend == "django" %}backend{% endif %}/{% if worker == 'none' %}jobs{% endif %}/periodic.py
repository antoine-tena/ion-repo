"""The jobs the scheduler runs: plain functions of this module, which the job store finds by name.

Each does one thing and leaves its trace in the logs; the real work lives in the module it calls.
"""

from datetime import timedelta

import structlog
from django.conf import settings
from django.utils import timezone

from jobs import heartbeat
from jobs.dispatch import dispatch_due
from jobs.models import OutboxEvent, OutboxStatus
from jobs.reminders import send_day_before_reminders

logger = structlog.get_logger(__name__)

# Finished events keep their row (blank payload) a week, failed ones a month for an investigation.
KEEP_DONE = timedelta(days=7)
KEEP_FAILED = timedelta(days=30)


def beat_job() -> None:
    heartbeat.beat()


def dispatch_outbox_job() -> None:
    dispatch_due()


def purge_outbox_job() -> None:
    now = timezone.now()
    done, _ = OutboxEvent.objects.filter(
        status=OutboxStatus.DONE, processed_at__lt=now - KEEP_DONE
    ).delete()
    failed, _ = OutboxEvent.objects.filter(
        status=OutboxStatus.FAILED, failed_at__lt=now - KEEP_FAILED
    ).delete()
    logger.info("outbox.purged", done=done, failed=failed)


def send_reminders_job() -> None:
    send_day_before_reminders()


def erase_inactive_users_job() -> None:
    """Anonymise the accounts nobody used for `PRIVACY_RETENTION_DAYS` ([PERSONAL-DATA])."""
    from privacy.retention import erase_inactive_users

    days = settings.PRIVACY_RETENTION_DAYS
    if days <= 0:  # unset since the job was registered: nothing to erase
        return
    report = erase_inactive_users(last_seen_before=timezone.now() - timedelta(days=days))
    logger.info(
        "privacy.retention_run", erased=len(report.erased_ids), blocked=len(report.blocked_ids)
    )
