"""Opening and closing a rental, and the receipt printed when it closes."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Tuple

from rental.pricing import PRICES, rental_price, started_hours

BIKE_NAMES = {"city": "City bike", "ebike": "E-bike", "cargo": "Cargo bike"}


@dataclass
class Rental:
    bike_type: str
    start: datetime
    due: datetime


@dataclass
class Receipt:
    lines: List[Tuple[str, int]] = field(default_factory=list)

    @property
    def total_cents(self):
        return sum(cents for _, cents in self.lines)

    def render(self):
        rows = ["{:<32}{:>8.2f}".format(label, cents / 100) for label, cents in self.lines]
        rows.append("{:<32}{:>8.2f}".format("Total EUR", self.total_cents / 100))
        return "\n".join(rows)


def open_rental(bike_type, start, due):
    """Open a rental of one bike from `start` to `due`."""
    if bike_type not in PRICES:
        raise ValueError("unknown bike type: {}".format(bike_type))
    if due <= start:
        raise ValueError("the due time must be after the start")
    return Rental(bike_type=bike_type, start=start, due=due)


def close_rental(rental, returned_at):
    """Close a rental when the bike comes back and return its receipt."""
    if returned_at < rental.start:
        raise ValueError("the bike cannot come back before the rental started")
    booked = started_hours((rental.due - rental.start).total_seconds())
    receipt = Receipt()
    receipt.lines.append(
        (
            "{}, {} h booked".format(BIKE_NAMES[rental.bike_type], booked),
            rental_price(rental.bike_type, booked),
        )
    )
    return receipt
