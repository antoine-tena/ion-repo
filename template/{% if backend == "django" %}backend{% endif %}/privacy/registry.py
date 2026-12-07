"""The register of a project's personal data ([PERSONAL-DATA]).

Every model that stores data about a person says here how its rows are exported and erased:
the fields that go into the export, the fields that are blanked when the person is erased (or
the whole row deleted), and the personal-looking fields that stay as they are, with the reason.
`privacy.detect` reads the models and names any personal field this register does not settle.

An app declares its models in a `privacy.py` module, imported at startup like `admin.py`:

    from privacy.registry import registry

    registry.register(
        Order,
        owner="user",
        export=("shipping_address",),
        anonymise={"shipping_address": ""},
        exempt={"reference": "accounting record kept ten years, no person in it"},
    )
"""

from collections.abc import Callable
from dataclasses import dataclass, replace

from django.apps import apps
from django.contrib.auth.base_user import AbstractBaseUser
from django.core.exceptions import FieldDoesNotExist, ImproperlyConfigured
from django.db import models

# A blanked value, or a function of the row (a unique value such as `erased-12`).
type Replacement = object
# Answers why an account cannot be erased now, or None.
type Blocker = Callable[[AbstractBaseUser], str | None]

# `owner` of the model of the accounts itself: its rows are the account.
ACCOUNT = "pk"


@dataclass(frozen=True)
class PersonalModel:
    model: type[models.Model]
    # How a row leads to its person: a lookup to the account ("user", "order__user"), or
    # ACCOUNT, or `by_email`: the column holding an e-mail address (rows of a person who
    # wrote without an account).
    owner: str = ""
    by_email: str = ""
    export: tuple[str, ...] = ()
    anonymise: tuple[tuple[str, Replacement], ...] = ()
    exempt: tuple[tuple[str, str], ...] = ()
    delete_rows: bool = False

    @property
    def label(self) -> str:
        return self.model._meta.label

    @property
    def is_account(self) -> bool:
        return self.owner == ACCOUNT

    @property
    def anonymised_fields(self) -> frozenset[str]:
        return frozenset(name for name, _ in self.anonymise)

    @property
    def exempt_fields(self) -> frozenset[str]:
        return frozenset(name for name, _ in self.exempt)

    def covers(self, name: str) -> bool:
        """A personal field is settled when exempt, or exported and erased (or its row deleted)."""
        if name in self.exempt_fields:
            return True
        erased = self.delete_rows or name in self.anonymised_fields
        return name in self.export and erased

    def rows_of(self, user: AbstractBaseUser) -> models.QuerySet[models.Model]:
        manager = self.model._default_manager
        if self.by_email:
            email = getattr(user, "email", "")
            # An account without address must not match every row without address.
            if not email:
                return manager.none()
            return manager.filter(**{f"{self.by_email}__iexact": email})
        if self.is_account:
            return manager.filter(pk=user.pk)
        return manager.filter(**{self.owner: user})


def _checked_fields(model: type[models.Model], names: tuple[str, ...], what: str) -> None:
    for name in names:
        try:
            model._meta.get_field(name)
        except FieldDoesNotExist:
            message = f"{model._meta.label}: {what} names `{name}`, which is not a field."
            raise ImproperlyConfigured(message) from None


class Registry:
    def __init__(self) -> None:
        self._entries: dict[str, PersonalModel] = {}
        self._blockers: list[Blocker] = []

    def register(
        self,
        model: type[models.Model] | str,
        *,
        owner: str = "",
        by_email: str = "",
        export: tuple[str, ...] = (),
        anonymise: dict[str, Replacement] | None = None,
        exempt: dict[str, str] | None = None,
        delete_rows: bool = False,
    ) -> None:
        """Declare a model; a second call for the same model adds to the first (a custom user)."""
        resolved = apps.get_model(model) if isinstance(model, str) else model
        anonymise = anonymise or {}
        exempt = exempt or {}
        if bool(owner) == bool(by_email):
            message = f"{resolved._meta.label}: give `owner` or `by_email`, one of the two."
            raise ImproperlyConfigured(message)
        _checked_fields(resolved, export, "export")
        _checked_fields(resolved, tuple(anonymise), "anonymise")
        _checked_fields(resolved, tuple(exempt), "exempt")
        if not all(exempt.values()):
            message = f"{resolved._meta.label}: an exempt field needs its reason."
            raise ImproperlyConfigured(message)
        known = self._entries.get(resolved._meta.label)
        if known is not None and (known.owner, known.by_email) != (owner, by_email):
            message = f"{resolved._meta.label} is already registered with another owner."
            raise ImproperlyConfigured(message)
        base = known or PersonalModel(resolved, owner=owner, by_email=by_email)
        self._entries[base.label] = replace(
            base,
            export=tuple(dict.fromkeys((*base.export, *export))),
            anonymise=tuple({**dict(base.anonymise), **anonymise}.items()),
            exempt=tuple({**dict(base.exempt), **exempt}.items()),
            delete_rows=base.delete_rows or delete_rows,
        )

    def entries(self) -> list[PersonalModel]:
        """Registered models, the account's last: rows found by its e-mail go first."""
        return sorted(self._entries.values(), key=lambda entry: entry.is_account)

    def entry_for(self, model: type[models.Model]) -> PersonalModel | None:
        return self._entries.get(model._meta.label)

    def block_when(self, blocker: Blocker) -> Blocker:
        """Register a reason to refuse an erasure (a decorator)."""
        self._blockers.append(blocker)
        return blocker

    def blocking_reasons(self, user: AbstractBaseUser) -> list[str]:
        reasons = (blocker(user) for blocker in self._blockers)
        return [reason for reason in reasons if reason]


registry = Registry()
