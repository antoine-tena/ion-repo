"""[PERSONAL-DATA]: the bounced addresses of a person, exported and erased with them."""

from mailing.models import BouncedAddress
from privacy.registry import registry

# The row is only the address and the SMTP code of its refusal: it goes with the person, and
# the address may be tried again if they sign up anew.
registry.register(
    BouncedAddress,
    by_email="email",
    export=("email", "smtp_code"),
    delete_rows=True,
)
