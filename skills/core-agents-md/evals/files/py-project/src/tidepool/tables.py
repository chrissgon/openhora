import csv
from datetime import datetime


def next_low_tide(path: str, after: datetime) -> datetime | None:
    """Return the first low tide in the CSV file after the given time."""
    with open(path, newline="") as handle:
        for row in csv.DictReader(handle):
            when = datetime.fromisoformat(row["time"])
            if row["kind"] == "low" and when > after:
                return when
    return None
