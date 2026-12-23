"""Time in the office: the clock on the wall of the counter at Wendle Quay. No time zones, the islands have the same."""

from datetime import datetime, timedelta

FORMAT = "%Y-%m-%dT%H:%M"
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def parse(value):
    """'2027-05-05T09:00' -> datetime. Seconds are cut off: nobody at the counter thinks in seconds."""
    return datetime.fromisoformat(value).replace(second=0, microsecond=0)


def stamp(moment):
    return moment.strftime(FORMAT)


def now():
    return datetime.now().replace(second=0, microsecond=0)


def day_in_words(moment):
    """'Wednesday, 5 May 2027': how a day is written in every text for passengers."""
    return f"{WEEKDAYS[moment.weekday()]}, {moment.day} {MONTHS[moment.month - 1]} {moment.year}"


def in_words(moment):
    """'Wednesday, 5 May 2027, 9:00'."""
    return f"{day_in_words(moment)}, {moment.hour}:{moment.minute:02d}"


def hours(number):
    return timedelta(hours=number)


def left(departure, moment):
    """The time from a moment to the departure in the timetable. Negative when the ship has left."""
    return departure - moment
