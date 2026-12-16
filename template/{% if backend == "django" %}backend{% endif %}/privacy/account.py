"""The account itself: what is exported, what replaces it when the person is erased.

The row of the user model is never deleted (orders, invoices and logs point to it, often
through a protected foreign key): it is anonymised and deactivated. A project with extra
columns on a custom user model adds them with a second `registry.register(User, owner="pk", ...)`.
"""

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import models

from privacy.registry import ACCOUNT, Registry

# Reserved domain (RFC 2606): no mail can leave for an erased account.
ERASED_EMAIL_DOMAIN = "erased.invalid"
ACCOUNT_EXPORT_FIELDS = (
    "username",
    "email",
    "first_name",
    "last_name",
    "date_joined",
    "last_login",
)


def _erased_username(user: models.Model) -> str:
    return f"erased-{user.pk}"


def _erased_email(user: models.Model) -> str:
    return f"erased-{user.pk}@{ERASED_EMAIL_DOMAIN}"


def refuse_staff(user: AbstractBaseUser) -> str | None:
    """An administrator is demoted first: erasing the last one would lock the site."""
    if getattr(user, "is_staff", False) or getattr(user, "is_superuser", False):
        return "This account has administration rights: remove them before erasing it."
    return None


def register_account(registry: Registry) -> None:
    registry.register(
        settings.AUTH_USER_MODEL,
        owner=ACCOUNT,
        export=ACCOUNT_EXPORT_FIELDS,
        anonymise={
            "username": _erased_username,
            "email": _erased_email,
            "first_name": "",
            "last_name": "",
        },
    )
    registry.block_when(refuse_staff)
