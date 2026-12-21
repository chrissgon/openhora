"""The hikes file: a CSV file with a header row and one hike per row."""

import csv

from trailhead.models import Hike


def load_hikes(path):
    """Read the hikes file at path."""
    with open(path, newline="", encoding="utf-8") as handle:
        return [Hike(row["name"], row["day"], float(row["distance_km"]), row["leader"])
                for row in csv.DictReader(handle)]
