"""The records of the co-op's payments."""

from dataclasses import dataclass
from datetime import date


@dataclass
class Payment:
    day: date
    member: str
    cents: int
    source: str
