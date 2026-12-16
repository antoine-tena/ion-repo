"""Business exceptions, structured API error payloads, and database conflict guards ([ERRORS])."""

from collections.abc import Iterator
from contextlib import contextmanager

from django.db import IntegrityError
from django.utils import timezone

HTTP_BAD_REQUEST = 400
HTTP_CONFLICT = 409
EXCLUSION_VIOLATION_SQLSTATE = "23P01"
DEFAULT_SLOT_CONFLICT_CODE = "SLOT_ALREADY_BOOKED"
DEFAULT_SLOT_CONFLICT_MESSAGE = "This slot is no longer available."


class AppError(Exception):
    """Base business exception translated into a structured JSON error by the API handler."""

    status_code: int = HTTP_BAD_REQUEST
    code: str = "APP_ERROR"
    message: str = "The request could not be completed."

    def __init__(
        self,
        *,
        code: str | None = None,
        message: str | None = None,
        status_code: int | None = None,
        meta: dict[str, object] | None = None,
    ) -> None:
        if code is not None:
            self.code = code
        if message is not None:
            self.message = message
        if status_code is not None:
            self.status_code = status_code
        self.meta: dict[str, object] = dict(meta) if meta is not None else {}
        super().__init__(self.message)


class ConflictError(AppError):
    """Refusal (HTTP 409) when a resource state or database constraint rejects a concurrent write."""

    status_code = HTTP_CONFLICT
    code = "CONFLICT"
    message = "This resource was modified concurrently."


def build_error_payload(exc: AppError) -> dict[str, object]:
    """Format an `AppError` into the standard `[ERRORS]` response body."""
    return {
        "status": "fail",
        "code": exc.code,
        "message": exc.message,
        "timestamp": timezone.now().isoformat(),
        "meta": exc.meta,
    }


def is_exclusion_violation(exc: IntegrityError, *, constraint_name: str | None = None) -> bool:
    """Return True when `exc` wraps a PostgreSQL exclusion constraint violation (`23P01`)."""
    cause = exc.__cause__
    if getattr(cause, "sqlstate", None) != EXCLUSION_VIOLATION_SQLSTATE:
        return False
    if constraint_name is None:
        return True
    diag = getattr(cause, "diag", None)
    diag_constraint = getattr(diag, "constraint_name", None)
    if diag_constraint is not None:
        return bool(diag_constraint == constraint_name)
    return constraint_name in str(exc)


@contextmanager
def guard_slot_conflict(
    *,
    constraint_name: str | None = None,
    code: str = DEFAULT_SLOT_CONFLICT_CODE,
    message: str = DEFAULT_SLOT_CONFLICT_MESSAGE,
    meta: dict[str, object] | None = None,
) -> Iterator[None]:
    """Turn a PostgreSQL exclusion violation (`23P01`) into a `ConflictError` (HTTP 409)."""
    try:
        yield
    except IntegrityError as exc:
        if is_exclusion_violation(exc, constraint_name=constraint_name):
            raise ConflictError(code=code, message=message, meta=meta) from exc
        raise
