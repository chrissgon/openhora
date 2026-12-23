"""The seasons: when the hall closes in the evening and which programme runs.

The table is ``data/seasons.csv``, the document is ``docs/product/seasons.md``.
"""

import datetime as dt

from hall.errors import NotFound
from hall.tables import keyed


class Season:
    def __init__(self, row):
        self.code = row["code"]
        self.name = row["name"]
        self.first_day = dt.date.fromisoformat(row["first_day"])
        self.last_day = dt.date.fromisoformat(row["last_day"])
        self.closes_at = row["closes_at"]

    def holds(self, day):
        return self.first_day <= day <= self.last_day


def all_seasons():
    return {code: Season(row) for code, row in keyed("seasons.csv", "code").items()}


def season(code):
    found = all_seasons().get(code)
    if found is None:
        raise NotFound(f"There is no season '{code}'")
    return found


def season_on(day):
    """The season a day belongs to. A day outside the table is an error: the table has to be extended first."""
    for candidate in all_seasons().values():
        if candidate.holds(day):
            return candidate
    raise NotFound(f"No season covers {day.isoformat()}; extend data/seasons.csv")


def closing_time(day):
    return season_on(day).closes_at
