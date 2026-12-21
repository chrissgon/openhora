"""The Team plan's price for a school."""

from brightwick.pricing import monthly_price


def team_price(seats):
    """The monthly price of a school with that many seats: the Team price, plus 400 for each seat beyond the first five."""
    return monthly_price("team") + 400 * max(0, seats - 5)
