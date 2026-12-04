"""The tools file and the loans file (CSV, one header row)."""

import csv
from datetime import date

from toolshed.models import Loan, Tool


def _day(text):
    return date.fromisoformat(text) if text else None


def load_tools(path):
    """The tools of the tools file, in file order."""
    with open(path, newline="", encoding="utf-8") as handle:
        return [Tool(row["code"], row["name"]) for row in csv.DictReader(handle)]


def load_loans(path):
    """The loans of the loans file, in file order."""
    with open(path, newline="", encoding="utf-8") as handle:
        return [Loan(row["tool"], row["member_no"], row["member_name"], _day(row["lent_on"]), _day(row["due_on"]),
                     _day(row["returned_on"])) for row in csv.DictReader(handle)]
