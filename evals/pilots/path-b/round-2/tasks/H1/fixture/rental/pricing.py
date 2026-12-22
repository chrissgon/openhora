"""The price list of Tidewater Bikes and the price of a booked rental.

Every amount is an integer in euro cents.
"""
import math

PRICES = {
    "city": {"hour": 600, "day": 2400},
    "ebike": {"hour": 1100, "day": 4400},
    "cargo": {"hour": 1500, "day": 6000},
}


def started_hours(seconds):
    """Return the hours begun in a span of seconds: 2 h 10 min is 3 hours."""
    if seconds <= 0:
        return 0
    return math.ceil(seconds / 3600)


def rental_price(bike_type, hours):
    """Return the price of `hours` booked hours of one bike, in cents.

    Each full day costs the day price; the hours left over cost the hourly
    price, never more than one day price.
    """
    if bike_type not in PRICES:
        raise ValueError("unknown bike type: {}".format(bike_type))
    if hours < 0:
        raise ValueError("hours must not be negative")
    price = PRICES[bike_type]
    days, rest = divmod(hours, 24)
    return days * price["day"] + min(rest * price["hour"], price["day"])
