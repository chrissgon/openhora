"""Rows for the newsletter tool, which imports them as a table."""

COLUMNS = ["name", "day", "distance_km", "leader"]


def export_rows(hikes):
    """The header row, then one row per hike in date order."""
    rows = [list(COLUMNS)]
    for hike in sorted(hikes, key=lambda h: h.day):
        rows.append([hike.name, hike.day, "%.1f" % hike.distance_km, hike.leader])
    return rows
