from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db.models import F, Func, Q, Value

from config.slots import slot_exclusion_constraint


def test_slot_exclusion_constraint_uses_gist_tstzrange_and_resource() -> None:
    active_only = Q(cancelled_at__isnull=True)
    constraint = slot_exclusion_constraint(
        name="booking_no_overlap",
        resource_field="staff",
        start_field="starts_at",
        end_field="ends_at",
        condition=active_only,
    )

    assert isinstance(constraint, ExclusionConstraint)
    assert constraint.name == "booking_no_overlap"
    assert constraint.index_type == "GIST"
    assert constraint.condition == active_only

    range_expr, range_op = constraint.expressions[0]
    resource_expr, resource_op = constraint.expressions[1]
    assert range_op == RangeOperators.OVERLAPS
    assert resource_op == RangeOperators.EQUAL
    assert resource_expr == F("staff")
    assert isinstance(range_expr, Func)
    assert range_expr.extra["function"] == "tstzrange"
    assert isinstance(range_expr.output_field, DateTimeRangeField)
    assert list(range_expr.source_expressions) == [F("starts_at"), F("ends_at"), Value("[)")]
