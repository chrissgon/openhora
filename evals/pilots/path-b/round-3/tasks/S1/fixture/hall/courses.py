"""The course programme, from ``data/courses.csv``. The rules are in ``docs/product/courses.md``."""

import datetime as dt

from hall.errors import NotFound
from hall.staff import person
from hall.tables import keyed

LEVELS = ("child", "first", "second", "third")


class Course:
    def __init__(self, row):
        self.code = row["code"]
        self.name = row["name"]
        self.level = row["level"]
        self.first_day = dt.date.fromisoformat(row["first_day"])
        self.weeks = int(row["weeks"])
        self.weekday = row["weekday"]
        self.starts_at = row["starts_at"]
        self.places = int(row["places"])
        self.min_age = int(row["min_age"])
        self.price_cents = int(row["price_cents"])
        self.instructor = row["instructor"]
        self.gear = [code for code in row["gear"].split(",") if code]
        if self.level not in LEVELS:
            raise ValueError(f"data/courses.csv: unknown level '{self.level}' for {self.code}")

    @property
    def last_day(self):
        return self.first_day + dt.timedelta(weeks=self.weeks - 1)

    def as_dict(self):
        return {
            "code": self.code,
            "name": self.name,
            "level": self.level,
            "first_day": self.first_day.isoformat(),
            "last_day": self.last_day.isoformat(),
            "weekday": self.weekday,
            "starts_at": self.starts_at,
            "places": self.places,
            "min_age": self.min_age,
            "price_cents": self.price_cents,
            "instructor": person(self.instructor)["name"],
            "gear": self.gear,
        }


def all_courses():
    return {code: Course(row) for code, row in keyed("courses.csv", "code").items()}


def get(code):
    found = all_courses().get(code)
    if found is None:
        raise NotFound(f"There is no course '{code}'")
    return found


def upcoming(day, level=None):
    """Courses that have not begun yet, the next one first."""
    out = [c for c in all_courses().values() if c.first_day >= day and (level is None or c.level == level)]
    return sorted(out, key=lambda c: (c.first_day, c.starts_at, c.code))
