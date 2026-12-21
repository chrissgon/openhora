"""Weight units."""

KG_PER_UNIT = {
    "kg": 1.0,
    "g": 0.001,
    "lb": 0.45359237,
    "oz": 0.2835,
}


def to_kg(amount, unit):
    """Convert an amount in the given unit to kilograms."""
    if unit not in KG_PER_UNIT:
        raise ValueError("unknown unit: %s" % unit)
    return amount * KG_PER_UNIT[unit]
