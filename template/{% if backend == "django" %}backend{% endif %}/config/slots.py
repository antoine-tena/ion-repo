"""Database-level slot exclusion constraints preventing double bookings ([EXCLUSION-CONSTRAINTS]).

PostgreSQL enforces non-overlapping `[starts_at, ends_at)` ranges per resource via a GiST
`ExclusionConstraint` on `tstzrange(starts_at, ends_at, '[)')` and the resource column. The
app's migration must create the `btree_gist` extension before the constraint, with `RunSQL`.
"""

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db.models import F, Func, Q, Value

HALF_OPEN_RANGE_BOUNDS = "[)"
TSTZRANGE_FUNCTION = "tstzrange"
GIST_INDEX_TYPE = "GIST"


def slot_exclusion_constraint(
    *,
    name: str,
    resource_field: str = "resource",
    start_field: str = "starts_at",
    end_field: str = "ends_at",
    condition: Q | None = None,
) -> ExclusionConstraint:
    """Build a PostgreSQL GiST exclusion constraint forbidding overlapping slots for a resource."""
    slot_range = Func(
        F(start_field),
        F(end_field),
        Value(HALF_OPEN_RANGE_BOUNDS),
        function=TSTZRANGE_FUNCTION,
        output_field=DateTimeRangeField(),
    )
    return ExclusionConstraint(
        name=name,
        expressions=[
            (slot_range, RangeOperators.OVERLAPS),
            (F(resource_field), RangeOperators.EQUAL),
        ],
        index_type=GIST_INDEX_TYPE,
        condition=condition,
    )
