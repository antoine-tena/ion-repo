"""HelloAsso refund reconciliation helpers."""

from typing import Any

FAILED_REFUND_STATES = ("Error", "Refused", "Aborted", "Canceled")


def refunded_cents(payment: dict[str, Any]) -> int:
    """Cumulative refunded amount in integer cents, excluding failed refund operations."""
    operations = payment.get("refundOperations") or []
    return sum(
        int(op.get("amount", 0))
        for op in operations
        if isinstance(op, dict) and op.get("status") not in FAILED_REFUND_STATES
    )
