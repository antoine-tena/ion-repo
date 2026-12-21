"""Durable trace of verified payment webhooks."""

from django.db import models


class PaymentProvider(models.TextChoices):
    STRIPE = "stripe", "Stripe"
    HELLOASSO = "helloasso", "HelloAsso"


class WebhookEventStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PROCESSED = "processed", "Processed"
    IGNORED = "ignored", "Ignored"
    FAILED = "failed", "Failed"


class WebhookEvent(models.Model):
    """One verified webhook delivery recorded for durable idempotency across cache expirations."""

    provider = models.CharField(max_length=32, choices=PaymentProvider)
    event_id = models.CharField(max_length=255)
    event_type = models.CharField(max_length=120, blank=True, default="")
    livemode = models.BooleanField(default=False)
    status = models.CharField(
        max_length=16, choices=WebhookEventStatus, default=WebhookEventStatus.PENDING
    )
    attempts = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=1000, blank=True, default="")
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-received_at", "-pk")
        constraints = (
            models.UniqueConstraint(
                fields=("provider", "event_id"),
                name="payments_webhook_provider_event_uniq",
            ),
        )

    def __str__(self) -> str:
        return f"{self.provider}:{self.event_id} ({self.status})"
