"""The records of a sailing."""

from dataclasses import dataclass, field
from typing import List


@dataclass
class Passenger:
    name: str
    seat: str
    fare_cents: int


@dataclass
class Sailing:
    route: str
    passengers: List[Passenger] = field(default_factory=list)
