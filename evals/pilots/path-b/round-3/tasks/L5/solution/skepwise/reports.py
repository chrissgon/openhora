"""The year in numbers. Rules: docs/product/reports.md."""
from skepwise import dates, hives, units


def year(book, wanted, unit="kg"):
    """Honey per apiary, and what else was done in a year."""
    units.check(unit)
    begins = f"{wanted}-"
    honey = {}
    for row in book.harvests:
        if row["day"].startswith(begins):
            apiary = hives.apiary_on(book, row["hive"], dates.parse(row["day"]))
            honey.setdefault(apiary, []).append(float(row["kg"]))
    rows = [{"apiary": a["id"], "name": a["name"], "harvests": len(honey[a["id"]]), "honey": units.total(honey[a["id"]], unit)}
            for a in book.apiaries if a["id"] in honey]
    everything = [kg for weights in honey.values() for kg in weights]
    count = lambda table, column="day": sum(1 for r in book.tables[table] if r[column].startswith(begins))
    return {
        "year": wanted,
        "unit": unit,
        "apiaries": rows,
        "honey": units.total(everything, unit),
        "best_hive": best_hive(book, begins),
        "inspections": count("inspections"),
        "treatments": count("treatments", "first_day"),
        "hives_lost": sum(1 for h in book.hives if h["closed"].startswith(begins) and h["reason"] == "dead"),
    }


def best_hive(book, begins):
    per_hive = {}
    for row in book.harvests:
        if row["day"].startswith(begins):
            per_hive[row["hive"]] = per_hive.get(row["hive"], 0) + float(row["kg"])
    return min(per_hive, key=lambda h: (-per_hive[h], h)) if per_hive else None
