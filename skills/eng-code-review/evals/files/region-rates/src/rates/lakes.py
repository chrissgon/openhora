"""Delivery to the lakes region. Prices are in cents."""

BASE = 540
PER_KG = 42


def cost(kg: int) -> int:
    """The price of one parcel of kg kilograms."""
    return BASE + PER_KG * kg
