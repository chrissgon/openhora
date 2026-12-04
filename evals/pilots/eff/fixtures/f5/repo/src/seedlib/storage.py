"""The loans file: the library's loans as JSON."""

import json
from datetime import datetime

from seedlib.models import Loan

VERSION = 1
DATE_FORMAT = "%d/%m/%Y"


def _parse(text):
    return datetime.strptime(text, DATE_FORMAT).date()


def _format(day):
    return day.strftime(DATE_FORMAT)


def load_loans(path):
    """Read the loans file at path."""
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return [Loan(row["member"], row["seed"], _parse(row["lent_on"]), _parse(row["due_on"])) for row in data["loans"]]


def save_loans(path, loans):
    """Write the loans to the file at path."""
    rows = [{"member": loan.member, "seed": loan.seed, "lent_on": _format(loan.lent_on), "due_on": _format(loan.due_on)}
            for loan in loans]
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"version": VERSION, "loans": rows}, handle, indent=2)
        handle.write("\n")
