"""Erasure of the accounts nobody has used for a given time (end of the retention period).

`erase_inactive_users` is the work; running it on a schedule is the job of the project's
scheduler (`manage.py erase_inactive_users --older-than-days N`, from cron or a systemd timer).
"""

from dataclasses import dataclass, field
from datetime import datetime

from django.contrib.auth import get_user_model
from django.db.models import Q

from privacy.erase import erase_user
from privacy.registry import Registry
from privacy.registry import registry as default_registry


@dataclass
class RetentionReport:
    erased_ids: list[int] = field(default_factory=list)
    blocked_ids: list[int] = field(default_factory=list)


def inactive_users(*, last_seen_before: datetime) -> list[int]:
    """Ids of the active accounts last seen before the date (joined, if never logged in)."""
    seen_long_ago = Q(last_login__lt=last_seen_before) | Q(
        last_login__isnull=True, date_joined__lt=last_seen_before
    )
    users = get_user_model()._default_manager.filter(seen_long_ago, is_active=True)
    return list(users.order_by("pk").values_list("pk", flat=True))


def erase_inactive_users(
    *, last_seen_before: datetime, dry_run: bool = False, registry: Registry = default_registry
) -> RetentionReport:
    """Erase each inactive account; one that a blocker refuses is reported, not retried."""
    report = RetentionReport()
    for user_id in inactive_users(last_seen_before=last_seen_before):
        user = get_user_model()._default_manager.get(pk=user_id)
        if registry.blocking_reasons(user):
            report.blocked_ids.append(user_id)
            continue
        if not dry_run:
            erase_user(user, registry=registry)
        report.erased_ids.append(user_id)
    return report
