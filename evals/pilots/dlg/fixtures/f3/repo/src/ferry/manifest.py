"""Summaries of a sailing's passenger list."""


def passenger_count(sailing):
    return len(sailing.passengers)


def total_fares_cents(sailing):
    return sum(p.fare_cents for p in sailing.passengers)
