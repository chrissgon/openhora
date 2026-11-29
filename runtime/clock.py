#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The runtime's one clock (ADR-1303): the zone the runtime counts its days in, and the bounds of a day in that zone.

  zone(now=None)    {"zone", "approximate", "offset_minutes"}: the key of TZ (a leading ":" dropped) when ZoneInfo accepts it, else the part after
                    "/zoneinfo/" of the real path of /etc/localtime when ZoneInfo accepts it, else "Etc/GMT+N" or "Etc/GMT-N" of the current offset
                    with POSIX's inverted sign (UTC-3 is "Etc/GMT+3"); an offset that is not whole hours gives the nearest whole hour (a half hour
                    rounds away from zero), "approximate": true and the exact offset in minutes
  day_bounds(day)   (start, end) of the day "YYYY-MM-DD": local midnight to the next local midnight, as UTC text in the store's format
                    (providers/store/sqlite.py `iso`), so a stored time t is in the day when start <= t < end; 23 or 25 hours on a day the clock changes
  today(now=None)   "YYYY-MM-DD": the local day of now

Every call resolves the zone again, so a zone changed while the runtime runs shows at the next call. With no zone name, days are counted at the
exact offset and daylight saving is not followed. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import os
import re
import time
import zoneinfo

LOCALTIME = "/etc/localtime"            # the local-time file; a test replaces it
STAMP = "%Y-%m-%dT%H:%M:%S.%fZ"         # providers/store/sqlite.py `iso`: fixed-width UTC, so stored times compare as text
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def _utcnow() -> datetime.datetime:
    """The time now, aware, in UTC (a test replaces it)."""
    return datetime.datetime.now(datetime.timezone.utc)


def _minutes(offset) -> int:
    """Whole minutes of a UTC offset (a timedelta, or None for zero)."""
    return int(offset.total_seconds() // 60) if offset else 0


def _accepted(key: str):
    """key when ZoneInfo knows it, else None."""
    if not key:
        return None
    try:
        zoneinfo.ZoneInfo(key)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
        return None
    return key


def _resolve(now: datetime.datetime):
    """(answer, tzinfo) at the aware time now: answer is zone()'s dict; tzinfo is the zone days are counted in."""
    for found in (os.environ.get("TZ", "").lstrip(":"), os.path.realpath(LOCALTIME).partition("/zoneinfo/")[2]):
        key = _accepted(found)
        if key is not None:
            tz = zoneinfo.ZoneInfo(key)
            return {"zone": key, "approximate": False, "offset_minutes": _minutes(now.astimezone(tz).utcoffset())}, tz
    if hasattr(time, "tzset"):
        time.tzset()                     # the C library reads TZ and /etc/localtime again, so a changed offset shows at this call
    minutes = _minutes(now.astimezone().utcoffset())
    hours = (abs(minutes) + 30) // 60 * (1 if minutes >= 0 else -1)
    name = "Etc/GMT" if hours == 0 else f"Etc/GMT{-hours:+d}"
    answer = {"zone": name, "approximate": minutes % 60 != 0, "offset_minutes": minutes}
    return answer, datetime.timezone(datetime.timedelta(minutes=minutes))


def zone(now=None) -> dict:
    """{"zone": str, "approximate": bool, "offset_minutes": int} at now (an aware datetime; None is the time now)."""
    answer, _tz = _resolve(now if now is not None else _utcnow())
    return answer


def day_bounds(day: str) -> tuple:
    """(start, end): local midnight of day and of the next day, UTC, in STAMP's format. ValueError when day is not YYYY-MM-DD."""
    if not isinstance(day, str) or not DAY.fullmatch(day):
        raise ValueError(f"a day is YYYY-MM-DD, got: {day!r}")
    first = datetime.date.fromisoformat(day)
    following = first + datetime.timedelta(days=1)
    _answer, tz = _resolve(_utcnow())
    start = datetime.datetime(first.year, first.month, first.day, tzinfo=tz)
    end = datetime.datetime(following.year, following.month, following.day, tzinfo=tz)
    return start.astimezone(datetime.timezone.utc).strftime(STAMP), end.astimezone(datetime.timezone.utc).strftime(STAMP)


def today(now=None) -> str:
    """The local day of now (an aware datetime; None is the time now), YYYY-MM-DD."""
    moment = now if now is not None else _utcnow()
    _answer, tz = _resolve(moment)
    return moment.astimezone(tz).date().isoformat()
