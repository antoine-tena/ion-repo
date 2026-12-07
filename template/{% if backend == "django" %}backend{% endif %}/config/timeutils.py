"""Local time to instant ([TIME-ZONE]): the two daylight-saving cases are settled here.

Instants are stored in UTC. A wall-clock time typed by a person (a booking at 02:30) is turned
into an instant only through `local_to_utc`: the hour skipped in spring is refused, the hour
repeated in autumn takes its first occurrence (`fold=0`, summer time).
"""

from datetime import UTC, datetime, tzinfo

from django.utils import timezone


class NonexistentLocalTimeError(ValueError):
    """The wall-clock time does not exist: the clock jumps over it in spring."""


def local_to_utc(naive: datetime, tz: tzinfo | None = None) -> datetime:
    """Return the UTC instant of a naive wall-clock time in `tz` (default: current time zone).

    Raises `NonexistentLocalTimeError` for the skipped spring hour. An ambiguous autumn time
    resolves to its first occurrence (`fold=0`).
    """
    if naive.tzinfo is not None:
        raise ValueError("local_to_utc takes a naive datetime")
    zone = tz or timezone.get_current_timezone()
    instant = naive.replace(tzinfo=zone, fold=0).astimezone(UTC)
    # A time that exists survives the round trip through UTC; a skipped one comes back shifted.
    if instant.astimezone(zone).replace(tzinfo=None) != naive:
        raise NonexistentLocalTimeError(f"{naive.isoformat()} does not exist in {zone}")
    return instant
