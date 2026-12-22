"""The bookable resources and their bookings in the admin."""

from django.contrib import admin

from booking.models import Booking, Resource


@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin[Resource]):
    list_display = ("name",)


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin[Booking]):
    list_display = ("resource", "starts_at", "ends_at", "user")
    list_select_related = ("resource", "user")
