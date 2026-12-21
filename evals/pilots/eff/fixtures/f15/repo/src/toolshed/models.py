"""The records of the tool library."""

from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass
class Tool:
    code: str
    name: str


@dataclass
class Loan:
    tool: str
    member_no: str
    member_name: str
    lent_on: date
    due_on: date
    returned_on: Optional[date]
