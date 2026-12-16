"""The Outbox: work to do after the request, written in the transaction that asks for it."""

from django.db import models


class OutboxStatus(models.TextChoices):
    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"


class OutboxEvent(models.Model):
    """One side effect to run (a mail, a call to a third-party API), at least once.

    The row is the source of truth: a rolled-back transaction takes it away, a restart of the
    scheduler loses nothing. Attempts, delay and final failure live here, not in a library.
    The payload of a finished event is blanked (it may hold an address or a link).
    """

    event_type = models.CharField(max_length=100)
    payload = models.JSONField(default=dict)
    # One row per key: publishing the same key twice keeps the first (a replayed reminder).
    idempotency_key = models.CharField(max_length=255, unique=True)
    status = models.CharField(max_length=16, choices=OutboxStatus, default=OutboxStatus.PENDING)
    retry_count = models.PositiveIntegerField(default=0)
    max_retries = models.PositiveIntegerField(default=5)
    # Not before this instant; empty means as soon as possible.
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    # Claimed by a dispatcher at this instant; a claim older than the lock timeout is void.
    locked_at = models.DateTimeField(null=True, blank=True)
    # Class name of the last error, never its text: a server often repeats the address.
    last_error = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    failed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("created_at", "pk")
        indexes = (models.Index(fields=["status", "next_attempt_at"], name="jobs_outbox_due_idx"),)

    def __str__(self) -> str:
        return f"{self.event_type} #{self.pk} ({self.status})"
