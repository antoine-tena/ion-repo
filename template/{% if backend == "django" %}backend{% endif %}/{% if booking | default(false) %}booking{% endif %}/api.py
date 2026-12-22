"""Booking routes ([NINJA])."""

from typing import Self

from django.http import HttpRequest
from ninja import Router, Schema, Status
from ninja.security import django_auth
from pydantic import AwareDatetime, model_validator

from booking.models import Booking
from booking.services import book_slot

HTTP_CREATED = 201

# [PERMISSIONS]: a signed-in user books for themselves (session and CSRF token).
router = Router(tags=["booking"], auth=django_auth)


class BookingIn(Schema):
    resource_id: int
    # With their offset: a time without one would be read in the server's zone.
    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def ends_after_start(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        return self


class BookingOut(Schema):
    id: int
    resource_id: int
    starts_at: AwareDatetime
    ends_at: AwareDatetime


@router.post("/bookings", response={HTTP_CREATED: BookingOut})
def create_booking(request: HttpRequest, payload: BookingIn) -> Status[Booking]:
    user_id = request.user.pk
    assert user_id is not None  # `django_auth` let no anonymous request through.
    booking = book_slot(user_id=user_id, **payload.dict())
    return Status(HTTP_CREATED, booking)
