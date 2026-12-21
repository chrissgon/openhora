"""The records of the allotments."""

from dataclasses import dataclass


@dataclass
class Plot:
    section: str
    number: int
    holder: str
    size_m2: int
