"""All payments together."""


def merge(*groups):
    """Every payment of the groups, by day, then by member."""
    return sorted((p for group in groups for p in group), key=lambda p: (p.day, p.member))


def totals_by_member(payments):
    """{member: total cents}."""
    totals = {}
    for p in payments:
        totals[p.member] = totals.get(p.member, 0) + p.cents
    return totals
