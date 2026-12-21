"""The records of the hall's donations."""

from dataclasses import dataclass
from datetime import date


@dataclass
class Donation:
    day: date
    donor: str
    cents: int
