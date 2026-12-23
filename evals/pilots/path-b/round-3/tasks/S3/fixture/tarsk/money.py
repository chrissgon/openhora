"""Money is a whole number of cents everywhere. Only this module turns it into words and back."""


def text(cents):
    """1480 -> '€14.80'. Used in every template, so that an amount looks the same on a ticket and in a mail."""
    sign = "-" if cents < 0 else ""
    whole, part = divmod(abs(cents), 100)
    return f"{sign}€{whole}.{part:02d}"


def share(cents, percent):
    """A share of an amount, rounded down to 10 cents: what we keep is never more than the share (decision 0005)."""
    return cents * percent // 100 // 10 * 10


def half(cents):
    """Half a fare for children, rounded down to 10 cents (decision 0003). It has nothing to do with what we keep."""
    return cents // 2 // 10 * 10


def plain(cents):
    """1480 -> '14.80', for exports: no sign of the currency, a point, two decimals."""
    return f"{cents // 100}.{cents % 100:02d}"
