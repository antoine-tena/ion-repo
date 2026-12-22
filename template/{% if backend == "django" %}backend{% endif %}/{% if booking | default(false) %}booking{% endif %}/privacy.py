"""[PERSONAL-DATA]: a person's bookings are exported with them."""

from booking.models import Booking
from privacy.registry import registry

# Nothing in the row names the person: once erased, it stays tied to the anonymised account.
registry.register(Booking, owner="user", export=("resource", "starts_at", "ends_at"))
