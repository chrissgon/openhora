"""Money as text."""


def format_cents(cents):
    """`45.00` for 4500."""
    return "%d.%02d" % divmod(cents, 100)
