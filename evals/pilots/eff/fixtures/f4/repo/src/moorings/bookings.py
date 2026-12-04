"""Mooring bookings."""

from moorings.dates import days_between

DAILY_RATE_CENTS = 1800


def booking_days(arrival, departure):
    """Days a boat is charged for: the arrival day and the departure day both count."""
    return days_between(arrival, departure)


def booking_price_cents(arrival, departure):
    """Price of a booking in cents."""
    return booking_days(arrival, departure) * DAILY_RATE_CENTS
