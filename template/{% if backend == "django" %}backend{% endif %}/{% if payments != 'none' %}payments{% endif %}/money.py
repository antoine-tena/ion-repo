"""Integer-cent money arithmetic, proration and display formatting ([MONEY])."""

PERCENT_BASE = 100
CENTS_PER_EURO = 100
NARROW_NBSP = "\u202f"


def prorate(total_cents: int, weights: list[int]) -> list[int]:
    """Split `total_cents` proportionally to `weights`, putting any remainder on the last share."""
    if not weights:
        return []
    base = sum(weights)
    if not total_cents or not base:
        return [0] * len(weights)
    shares = [total_cents * weight // base for weight in weights]
    shares[-1] += total_cents - sum(shares)
    return shares


def cents_to_euros(cents: int) -> float:
    """Convert integer cents to a euro float for API contracts or display only."""
    return round(cents / CENTS_PER_EURO, 2)


def format_euros(cents: int, *, is_compact: bool = False, is_signed: bool = False) -> str:
    """Format integer cents as French euros (`1 250,00 €`; compact `30 €` when whole)."""
    sign = "-" if cents < 0 else ("+" if is_signed and cents > 0 else "")
    euros, rest = divmod(abs(cents), CENTS_PER_EURO)
    whole = f"{euros:,}".replace(",", NARROW_NBSP)
    if is_compact and rest == 0:
        return f"{sign}{whole} €"
    return f"{sign}{whole},{rest:02d} €"
