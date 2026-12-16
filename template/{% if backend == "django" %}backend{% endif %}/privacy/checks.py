"""`manage.py check` names a personal field that has no export and no erasure ([PERSONAL-DATA])."""

from collections.abc import Iterable, Sequence

from django.apps import AppConfig
from django.core.checks import CheckMessage, Error, Tags, register

from privacy.detect import ModelClass, uncovered_fields
from privacy.registry import Registry
from privacy.registry import registry as default_registry

HINT = (
    "Settle it in the `privacy.py` of its app: `registry.register(Model, owner=..., "
    "export=(...), anonymise={...}, exempt={field: reason})`."
)


def personal_field_errors(
    registry: Registry, candidates: Iterable[ModelClass] | None = None
) -> list[Error]:
    return [
        Error(
            f"{key} looks like personal data and is neither exported nor erased.",
            hint=HINT,
            id="privacy.E001",
        )
        for key in uncovered_fields(registry, candidates)
    ]


@register(Tags.models)
def check_personal_fields(
    app_configs: Sequence[AppConfig] | None, **kwargs: object
) -> Sequence[CheckMessage]:
    return personal_field_errors(default_registry)
