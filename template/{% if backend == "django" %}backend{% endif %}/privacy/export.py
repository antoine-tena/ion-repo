"""Export of everything the project stores about one person."""

import json
from typing import Any

from django.contrib.auth.base_user import AbstractBaseUser
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone

from privacy.registry import Registry
from privacy.registry import registry as default_registry


def export_user_data(
    user: AbstractBaseUser, *, registry: Registry = default_registry
) -> dict[str, Any]:
    """The person's rows of every registered model: `{"app.Model": [{"id": 1, ...}]}`.

    Only the registered export fields leave, and only the rows that lead to this person.
    """
    data: dict[str, list[dict[str, Any]]] = {}
    for entry in registry.entries():
        rows = list(entry.rows_of(user).order_by("pk").values("pk", *entry.export))
        if rows:
            data[entry.label] = [{"id": row.pop("pk"), **row} for row in rows]
    return {"exported_at": timezone.now(), "user_id": user.pk, "data": data}


def export_user_json(user: AbstractBaseUser, *, registry: Registry = default_registry) -> str:
    return json.dumps(
        export_user_data(user, registry=registry),
        cls=DjangoJSONEncoder,
        ensure_ascii=False,
        indent=2,
    )
