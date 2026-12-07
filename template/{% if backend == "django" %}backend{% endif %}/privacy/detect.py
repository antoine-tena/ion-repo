"""Which model fields look like personal data, and which of them the register leaves unsettled.

The kinds are read from the models, not listed by hand: an e-mail or IP column, a column named
after a person (name, phone, birth date, address, handle...), free text and uploads on a model
tied to an account. A field added later with one of these shapes shows up in
`personal_fields` and in `uncovered_fields` until `privacy.py` of its app settles its export
and erasure, or exempts it with a reason.
"""

from collections.abc import Iterable

from django.apps import apps
from django.conf import settings
from django.db import models

from privacy.registry import Registry

type ModelClass = type[models.Model]

# Django's own apps hold no data of the project; the user model is added back by hand.
BUILTIN_APP_LABELS = frozenset({"admin", "auth", "contenttypes", "sessions", "messages"})
# Words of a column name that say a person: `phone_number`, `billing_city`, `ip_address`.
PERSONAL_NAME_TOKENS = frozenset(
    {
        "phone", "email", "birth", "birthday", "street", "postal", "city", "address", "iban",
        "holder", "guardian", "emergency", "gender", "handle", "username", "surname",
        "firstname", "lastname", "fullname", "ip", "agent", "endpoint",
    }
)  # fmt: skip
PERSONAL_FULL_NAMES = frozenset({"first_name", "last_name"})
# Free text and names, personal only on a model tied to an account.
LINKED_TEXT_NAMES = frozenset(
    {
        "name", "body", "message", "caption", "bio", "comment", "comments", "details", "detail",
        "reason", "note", "notes", "content", "payload", "description", "subject", "summary",
        "response_data", "form_responses",
    }
)  # fmt: skip
PLAIN_NON_TEXT = (models.DateTimeField, models.BooleanField, models.IntegerField)
TEXT_FIELDS = (models.CharField, models.TextField, models.JSONField)
# A chain from a model to an account: `OrderLine` > order > user is two hops.
USER_LINK_MAX_HOPS = 3


def is_test_model(model: ModelClass) -> bool:
    """A model of the project's tests, never a table of the real database."""
    return model.__module__.split(".")[0] == "tests"


def project_models() -> list[ModelClass]:
    user_model = apps.get_model(settings.AUTH_USER_MODEL)
    return [
        model
        for model in apps.get_models()
        if (model._meta.app_label not in BUILTIN_APP_LABELS or model is user_model)
        and not is_test_model(model)
    ]


def field_key(model: ModelClass, field: models.Field) -> str:
    return f"{model._meta.label}.{field.name}"


def plain_fields(model: ModelClass) -> list[models.Field]:
    """Stored columns that are neither relations nor the primary key."""
    return [
        field
        for field in model._meta.get_fields()
        if isinstance(field, models.Field)
        and field.concrete
        and not field.is_relation
        and not field.primary_key
    ]


def _targets(model: ModelClass) -> list[ModelClass]:
    return [
        field.related_model
        for field in model._meta.get_fields()
        if isinstance(field, models.ForeignKey) and isinstance(field.related_model, type)
    ]


def _links_to_user(model: ModelClass, hops: int, visited: frozenset[ModelClass]) -> bool:
    if model is apps.get_model(settings.AUTH_USER_MODEL):
        return True
    if hops == 0:
        return False
    return any(
        _links_to_user(target, hops - 1, visited | {model})
        for target in _targets(model)
        if target not in visited
    )


def _is_personal(field: models.Field, *, is_linked_to_user: bool) -> bool:
    if isinstance(field, models.EmailField | models.GenericIPAddressField):
        return True
    if isinstance(field, PLAIN_NON_TEXT):
        return False
    if field.name in PERSONAL_FULL_NAMES or set(field.name.split("_")) & PERSONAL_NAME_TOKENS:
        return True
    is_text = isinstance(field, TEXT_FIELDS) and field.name in LINKED_TEXT_NAMES
    return is_linked_to_user and (is_text or isinstance(field, models.FileField))


def personal_fields(candidates: Iterable[ModelClass]) -> dict[str, ModelClass]:
    """Keys `app.Model.field` of every field of a personal kind, with the model holding it."""
    found: dict[str, ModelClass] = {}
    for model in candidates:
        is_linked = _links_to_user(model, USER_LINK_MAX_HOPS, frozenset())
        for field in plain_fields(model):
            if _is_personal(field, is_linked_to_user=is_linked):
                found[field_key(model, field)] = model
    return found


def uncovered_fields(
    registry: Registry, candidates: Iterable[ModelClass] | None = None
) -> list[str]:
    """Personal fields the register does not settle, sorted (the project's models by default)."""
    models_to_read = project_models() if candidates is None else list(candidates)
    uncovered = []
    for key, model in personal_fields(models_to_read).items():
        entry = registry.entry_for(model)
        if entry is None or not entry.covers(key.rsplit(".", 1)[1]):
            uncovered.append(key)
    return sorted(uncovered)
