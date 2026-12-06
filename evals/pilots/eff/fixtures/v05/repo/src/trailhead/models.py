"""The records of the walking club."""

from dataclasses import dataclass


@dataclass
class Hike:
    name: str
    day: str
    distance_km: float
    leader: str
