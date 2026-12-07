"""Two small tables: what each relay sent today, and the addresses that refuse for good."""

from django.db import models


class RelayDailyCount(models.Model):
    """Mails handed to one relay on one calendar day (the project's time zone, [TIME-ZONE])."""

    relay = models.CharField(max_length=64)
    day = models.DateField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["relay", "day"], name="mailing_one_count_per_relay_day"
            ),
        )

    def __str__(self) -> str:
        return f"{self.relay} {self.day}: {self.count}"


class BouncedAddress(models.Model):
    """An address whose server refused for good (5xx): [PERSONAL-DATA], kept in lower case.

    No message text is kept: a server often repeats the address in its refusal.
    """

    email = models.EmailField(unique=True)
    smtp_code = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"bounced address #{self.pk}"
