"""Booking a slot ([SERVICES])."""

from datetime import datetime

from django.db import transaction

from booking.models import SLOT_CONSTRAINT, Booking, Resource
from config.errors import AppError, guard_slot_conflict

HTTP_NOT_FOUND = 404


def book_slot(*, resource_id: int, user_id: int, starts_at: datetime, ends_at: datetime) -> Booking:
    """Book a resource: `ConflictError` (409) when the slot overlaps another of its bookings."""
    with guard_slot_conflict(constraint_name=SLOT_CONSTRAINT), transaction.atomic():
        # Blocking lock: bookings of one resource queue here, the time of one insert. Without it,
        # two overlapping inserts at once can end in a deadlock instead of the refusal.
        resource = Resource.objects.select_for_update(no_key=True).filter(pk=resource_id).first()
        if resource is None:
            raise AppError(
                code="RESOURCE_NOT_FOUND",
                message="This resource does not exist.",
                status_code=HTTP_NOT_FOUND,
            )
        return Booking.objects.create(
            resource=resource, user_id=user_id, starts_at=starts_at, ends_at=ends_at
        )
