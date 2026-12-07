"""Daily counter per relay, in the database so every worker shares it.

A free relay resets its quota at midnight: the counter follows the project's calendar day
([TIME-ZONE], `timezone.localdate()`), not UTC. A slot is taken with one atomic `UPDATE`, so two
workers never spend the last one twice.
"""

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from mailing.models import RelayDailyCount

NO_LIMIT = 0


def sent_today(relay: str) -> int:
    counts = RelayDailyCount.objects.filter(relay=relay, day=timezone.localdate())
    return counts.values_list("count", flat=True).first() or 0


def _today_pk(relay: str) -> int:
    day = timezone.localdate()
    try:
        with transaction.atomic():
            row, _ = RelayDailyCount.objects.get_or_create(relay=relay, day=day)
    except IntegrityError:  # another worker created it first
        row = RelayDailyCount.objects.get(relay=relay, day=day)
    return row.pk


def take_slot(relay: str, daily_limit: int) -> bool:
    """Reserve one send if the relay has any left; `NO_LIMIT` never refuses but still counts."""
    rows = RelayDailyCount.objects.filter(pk=_today_pk(relay))
    if daily_limit != NO_LIMIT:
        rows = rows.filter(count__lt=daily_limit)
    return rows.update(count=F("count") + 1) == 1


def release_slot(relay: str) -> None:
    """Give a slot back: the mail was not sent."""
    RelayDailyCount.objects.filter(pk=_today_pk(relay), count__gt=0).update(count=F("count") - 1)


def mark_exhausted(relay: str, daily_limit: int) -> None:
    """The relay itself refused for quota: no more tries there until midnight."""
    if daily_limit != NO_LIMIT:
        RelayDailyCount.objects.filter(pk=_today_pk(relay), count__lt=daily_limit).update(
            count=daily_limit
        )
