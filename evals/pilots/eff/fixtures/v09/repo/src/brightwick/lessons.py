"""Lesson times."""

from datetime import timedelta, timezone


def local_time(utc_time, utc_offset_hours):
    """A lesson's time shown in the teacher's own time zone."""
    return utc_time.astimezone(timezone(timedelta(hours=utc_offset_hours)))
