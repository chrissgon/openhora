"""The register of medicines that an inspector may ask for. The form is fixed: docs/product/register.md."""
import csv

from skepwise import dates, hives, treatments
from skepwise.errors import refuse

HEADER = ["No", "Hive", "Place", "Product", "Substance", "First day", "Last day", "Amount", "Withdrawal until", "Reason"]


def rows(book, first, last):
    """Every treatment that was running on at least one day of the period, by its first day; of closed hives too."""
    found = []
    for hive in book.hives:
        for row in book.of_hive("treatments", hive["id"]):
            if dates.parse(row["first_day"]) <= last and dates.parse(row["last_day"]) >= first:
                found.append((row["first_day"], row["id"], hive, row))
    return [line(n, book, hive, row) for n, (_, _, hive, row) in enumerate(sorted(found, key=lambda f: f[:2]), start=1)]


def line(number, book, hive, row):
    product = treatments.product(row["product"])
    apiary = hives.apiary_on(book, hive["id"], dates.parse(row["first_day"]))
    return [str(number), hive["name"], hives.get_apiary(book, apiary)["place"], product["name"], product["substance"],
            row["first_day"], row["last_day"], row["amount"], treatments.withdrawal_ends(row).isoformat(), row["reason"]]


def write(book, first, last, path):
    first, last = dates.parse(first), dates.parse(last)
    if last < first:
        refuse("bad_days", "the last day comes before the first")
    found = rows(book, first, last)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=";", lineterminator="\r\n")
        writer.writerow(HEADER)
        writer.writerows(found)
    return {"file": str(path), "treatments": len(found)}
