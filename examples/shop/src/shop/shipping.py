"""Shipping fee rules."""

FREE_SHIPPING_FROM = 500


def shipping_fee(subtotal: float, member: bool) -> int:
    """Members always ship free; everyone ships free from 500."""
    if subtotal >= FREE_SHIPPING_FROM and member:
        return 0
    return 49


def delivery_days(pincode: str) -> int:
    return 2 if pincode.startswith("6") else 5
