"""Resources and their bookings; PostgreSQL refuses two overlapping slots of one resource."""

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from config.slots import slot_exclusion_constraint

RESOURCE_NAME_MAX_LENGTH = 100
SLOT_CONSTRAINT = "booking_no_overlap"


class Resource(models.Model):
    """What gets booked, one booking at a time: a room, a person, a table."""

    name = models.CharField(max_length=RESOURCE_NAME_MAX_LENGTH)

    def __str__(self) -> str:
        return self.name


class Booking(models.Model):
    """The slot `[starts_at, ends_at)`: one ending at 10:00 leaves 10:00 free."""

    resource = models.ForeignKey(Resource, on_delete=models.PROTECT, related_name="bookings")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings"
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = (
            # An empty slot overlaps nothing: the exclusion constraint alone would accept it.
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("starts_at")), name="booking_ends_after_start"
            ),
            slot_exclusion_constraint(name=SLOT_CONSTRAINT),
        )

    def __str__(self) -> str:
        return f"{self.resource_id} {self.starts_at.isoformat()}"
