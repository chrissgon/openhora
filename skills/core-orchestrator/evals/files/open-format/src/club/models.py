from dataclasses import dataclass
from datetime import date


@dataclass
class Visit:
    day: date
    member: str
