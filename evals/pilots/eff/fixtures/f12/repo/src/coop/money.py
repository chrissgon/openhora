"""Money as text. Amounts are whole cents everywhere in the co-op's code."""


def format_cents(cents):
    """`12.30` for 1230."""
    sign = "-" if cents < 0 else ""
    whole, part = divmod(abs(cents), 100)
    return "%s%d.%02d" % (sign, whole, part)
