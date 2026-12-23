"""Reads the hall's own tables under ``data/``: semicolon, header line, UTF-8.

Lines that start with ``#`` are remarks of the person who keeps the table.
"""

import csv

from hall.config import data_file


def read_table(name):
    """A list of dictionaries, one for each line."""
    with open(data_file(name), encoding="utf-8", newline="") as f:
        lines = [line for line in f if line.strip() and not line.startswith("#")]
    return [dict(row) for row in csv.DictReader(lines, delimiter=";")]


def keyed(name, column):
    """The table as a dictionary by one column. A value that appears twice is a mistake in the table."""
    out = {}
    for row in read_table(name):
        key = row[column]
        if key in out:
            raise ValueError(f"data/{name}: '{key}' appears twice in the column '{column}'")
        out[key] = row
    return out
