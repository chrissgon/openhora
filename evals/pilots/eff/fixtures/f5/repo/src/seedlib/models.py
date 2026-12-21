"""The records of the seed library."""

from dataclasses import dataclass
from datetime import date


@dataclass
class Loan:
    member: str
    seed: str
    lent_on: date
    due_on: date
