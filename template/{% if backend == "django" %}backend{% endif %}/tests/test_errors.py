import json
from datetime import datetime

import pytest
from django.db import IntegrityError
from django.test import RequestFactory

from config.api import handle_app_error
from config.errors import ConflictError, guard_slot_conflict


class _FakeDiag:
    def __init__(self, constraint_name: str | None) -> None:
        self.constraint_name = constraint_name


class _FakePgError(Exception):
    def __init__(self, sqlstate: str, constraint_name: str | None = None) -> None:
        super().__init__(constraint_name or sqlstate)
        self.sqlstate = sqlstate
        self.diag = _FakeDiag(constraint_name)


def _integrity_error(sqlstate: str, constraint_name: str | None = None) -> IntegrityError:
    err = IntegrityError(f"constraint {constraint_name or sqlstate} violated")
    err.__cause__ = _FakePgError(sqlstate, constraint_name)
    return err


def test_app_error_handler_returns_structured_409_response(rf: RequestFactory) -> None:
    request = rf.get("/api/bookings")
    exc = ConflictError(
        code="SLOT_ALREADY_BOOKED",
        message="This slot is no longer available.",
        meta={"resource_id": 7},
    )

    response = handle_app_error(request, exc)

    assert response.status_code == 409
    payload = json.loads(response.content)
    assert payload["status"] == "fail"
    assert payload["code"] == "SLOT_ALREADY_BOOKED"
    assert payload["message"] == "This slot is no longer available."
    assert payload["meta"] == {"resource_id": 7}
    assert datetime.fromisoformat(payload["timestamp"]).tzinfo is not None


def test_guard_slot_conflict_turns_exclusion_violation_into_409() -> None:
    with pytest.raises(ConflictError) as exc_info:
        with guard_slot_conflict(constraint_name="booking_no_overlap"):
            raise _integrity_error("23P01", "booking_no_overlap")

    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "SLOT_ALREADY_BOOKED"


def test_guard_slot_conflict_reraises_unrelated_integrity_errors() -> None:
    with pytest.raises(IntegrityError):
        with guard_slot_conflict(constraint_name="booking_no_overlap"):
            raise _integrity_error("23P01", "other_constraint")

    with pytest.raises(IntegrityError):
        with guard_slot_conflict(constraint_name="booking_no_overlap"):
            raise _integrity_error("23505", "booking_unique_ref")

    with pytest.raises(IntegrityError):
        with guard_slot_conflict():
            raise IntegrityError("plain sqlite error")
