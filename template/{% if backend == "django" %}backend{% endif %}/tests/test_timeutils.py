from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone
from hypothesis import given, settings
from hypothesis import strategies as st

from config.timeutils import NonexistentLocalTimeError, local_to_utc

PARIS = ZoneInfo("Europe/Paris")


def test_ordinary_time_converts() -> None:
    assert local_to_utc(datetime(2027, 1, 15, 14, 30), PARIS) == datetime(
        2027, 1, 15, 13, 30, tzinfo=UTC
    )
    assert local_to_utc(datetime(2027, 7, 15, 14, 30), PARIS) == datetime(
        2027, 7, 15, 12, 30, tzinfo=UTC
    )


def test_spring_hour_that_does_not_exist_is_refused() -> None:
    with pytest.raises(NonexistentLocalTimeError):
        local_to_utc(datetime(2027, 3, 28, 2, 30), PARIS)


def test_autumn_hour_seen_twice_takes_the_first_occurrence() -> None:
    assert local_to_utc(datetime(2027, 10, 31, 2, 30), PARIS) == datetime(
        2027, 10, 31, 0, 30, tzinfo=UTC
    )


def test_default_zone_is_the_current_one() -> None:
    with timezone.override(PARIS):
        assert local_to_utc(datetime(2027, 1, 15, 14, 30)) == datetime(
            2027, 1, 15, 13, 30, tzinfo=UTC
        )


def test_aware_datetime_is_refused() -> None:
    with pytest.raises(ValueError, match="naive"):
        local_to_utc(datetime(2027, 1, 15, 14, 30, tzinfo=UTC), PARIS)


@settings(backend="crosshair", deadline=None, max_examples=20)
@given(
    naive=st.datetimes(
        min_value=datetime(2000, 1, 1),
        max_value=datetime(2035, 12, 31),
        timezones=st.none(),
    )
)
def test_local_to_utc_preserves_wall_clock_in_utc(naive: datetime) -> None:
    converted = local_to_utc(naive, UTC)

    assert converted.tzinfo == UTC
    assert converted.replace(tzinfo=None) == naive
