"""Which ship leaves when. A sailing has a name that says everything: TARSK-OUT-20270505-0900."""

from datetime import date, datetime, timedelta

from tarsk import config
from tarsk.errors import NotFound


def season_of(day):
    for season in config.timetable()["seasons"]:
        if date.fromisoformat(season["from"]) <= day <= date.fromisoformat(season["to"]):
            return season
    return None


def sailings_on(day, route=None):
    """All sailings of a day, in the order in which they leave."""
    season = season_of(day)
    if season is None or day.isoformat() in config.timetable()["no_sailings"]:
        return []
    kind = "weekend" if day.weekday() >= 5 else "weekday"
    found = []
    for name in config.timetable()["routes"]:
        if route and name != route:
            continue
        for direction, times in season[name][kind].items():
            for time in times:
                found.append(f"{name}-{direction}-{day:%Y%m%d}-{time.replace(':', '')}")
    return sorted(found, key=lambda sailing: (departure(sailing), sailing))


def departure(sailing):
    """The departure in the timetable. A delay does not change it: every limit counts from this moment (decision 0002)."""
    try:
        _, _, day, time = sailing.split("-")
        return datetime.strptime(day + time, "%Y%m%d%H%M")
    except ValueError:
        raise NotFound(f"There is no sailing called {sailing}.") from None


def find(sailing):
    """The details of a sailing, or NotFound when the timetable does not have it."""
    leaves = departure(sailing)
    if sailing not in sailings_on(leaves.date()):
        raise NotFound(f"There is no sailing called {sailing}.")
    name, direction, _, _ = sailing.split("-")
    route = config.timetable()["routes"][name]
    start, end = route["harbours"] if direction == "OUT" else route["harbours"][::-1]
    return {
        "sailing": sailing,
        "route": name,
        "from": start,
        "to": end,
        "departure": leaves,
        "arrival": leaves + timedelta(minutes=route["minutes"]),
        "ship": route["ship"],
        "seats": route["seats"],
        "car_places": route["car_places"],
    }
