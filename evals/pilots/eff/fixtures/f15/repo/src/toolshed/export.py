"""The loans export for the committee: a CSV file with a header row."""

import csv

HEADER = ["tool", "lent_on", "due_on", "returned_on"]


def export_rows(tools, loans):
    """The header, then one row per loan, by the day it was lent."""
    names = {tool.code: tool.name for tool in tools}
    rows = [[names.get(loan.tool, loan.tool), loan.lent_on.isoformat(), loan.due_on.isoformat(),
             loan.returned_on.isoformat() if loan.returned_on else ""]
            for loan in sorted(loans, key=lambda loan: loan.lent_on)]
    return [HEADER] + rows


def write_export(path, tools, loans):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(export_rows(tools, loans))
