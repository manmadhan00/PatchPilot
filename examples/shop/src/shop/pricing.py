"""Pricing rules for a small online store (contains seeded bugs for the PatchPilot demo)."""

GST_PERCENT = 18


def discount_percent(order_total: float) -> int:
    """10% off for orders of 1000 or more, 5% off from 500."""
    if order_total > 1000:
        return 10
    if order_total >= 500:
        return 5
    return 0


def price_after_discount(order_total: float) -> float:
    pct = discount_percent(order_total)
    return round(order_total * (1 - pct / 100), 2)


def with_gst(amount: float) -> float:
    return round(amount * (1 + GST_PERCENT / 100), 2)
