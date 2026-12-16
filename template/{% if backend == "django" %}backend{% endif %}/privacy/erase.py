"""Erasure of a person: anonymise what must stay, delete what may go.

Deleting a user fails as soon as an order or an invoice protects it, and those records are kept
by law. The erasure never deletes the account: it blanks the registered fields of every row
of the person, deletes the rows registered as `delete_rows`, then anonymises and deactivates
the account. Orders and invoices stay, tied to a pseudonymous account nobody can log into.
"""

from functools import partial

import structlog
from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.hashers import make_password
from django.contrib.sessions.models import Session
from django.db import models, transaction

from privacy.registry import PersonalModel, Registry
from privacy.registry import registry as default_registry

logger = structlog.get_logger(__name__)


class ErasureBlockedError(Exception):
    """The account cannot be erased now; `reasons` say why, to show to whoever asked."""

    def __init__(self, reasons: list[str]) -> None:
        super().__init__(" ".join(reasons))
        self.reasons = reasons


def _delete_files_after_commit(row: models.Model, field_names: list[str]) -> None:
    """A file leaves the storage once the erasure is committed, never before."""
    for name in field_names:
        file = getattr(row, name)
        if file:
            transaction.on_commit(partial(file.storage.delete, file.name))


def _erase_rows(entry: PersonalModel, user: AbstractBaseUser) -> None:
    # Blocking lock: the rows are rewritten in this transaction, nobody may race it.
    rows = entry.rows_of(user).select_for_update()
    fields = entry.model._meta.get_fields()
    file_fields = [field.name for field in fields if isinstance(field, models.FileField)]
    if entry.delete_rows:
        for row in rows:
            _delete_files_after_commit(row, file_fields)
        rows.delete()
        return
    replacements = dict(entry.anonymise)
    erased_files = [name for name in file_fields if name in replacements]
    for row in rows:
        _delete_files_after_commit(row, erased_files)
        for name, replacement in replacements.items():
            setattr(row, name, replacement(row) if callable(replacement) else replacement)
        row.save(update_fields=list(replacements))


def _end_sessions(user: AbstractBaseUser) -> None:
    for session in Session.objects.all():
        if session.get_decoded().get(SESSION_KEY) == str(user.pk):
            session.delete()


def _close_account(user: AbstractBaseUser) -> None:
    get_user_model()._default_manager.filter(pk=user.pk).update(
        is_active=False, password=make_password(None)
    )
    _end_sessions(user)


def erase_user(user: AbstractBaseUser, *, registry: Registry = default_registry) -> None:
    """Erase one person; raises `ErasureBlockedError` when a blocker refuses, changing nothing."""
    with transaction.atomic():
        # Blocking lock: read back under lock, `user` may be stale, and so may its rights.
        locked = get_user_model()._default_manager.select_for_update().get(pk=user.pk)
        reasons = registry.blocking_reasons(locked)
        if reasons:
            raise ErasureBlockedError(reasons)
        for entry in registry.entries():
            _erase_rows(entry, locked)
        _close_account(locked)
    logger.info("privacy.user_erased", user_id=user.pk)
