"""Bring records from other programs and scales into the book. Rules: docs/product/import.md.

A row that cannot be read is refused with its line number; the others are imported. Nothing is guessed.
"""
import csv

from skepwise import dates, inspections, weights
from skepwise.errors import Refused, refuse


def number(text):
    """A number as a scale or a table writes it: one point or one comma stands for the decimals. Two signs are not guessed."""
    text = text.strip()
    if text.count(",") + text.count(".") > 1:
        refuse("bad_number", f"this can be read in two ways: {text!r}")
    try:
        return float(text.replace(",", "."))
    except ValueError:
        refuse("bad_number", f"not a number: {text!r}")


def read(path, needed):
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            head = f.readline()
            f.seek(0)
            rows = list(csv.DictReader(f, delimiter=";" if ";" in head else ","))
            names = [n.strip().lower() for n in head.replace(";", ",").split(",")]
    except (OSError, UnicodeDecodeError):
        refuse("bad_file", f"cannot read {path}")
    missing = [n for n in needed if n not in names]
    if missing:
        refuse("bad_file", f"the columns {', '.join(missing)} are missing", missing=missing)
    return [{(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if isinstance(v, str) or v is None} for row in rows]


def bring(book, path, needed, one):
    done, refused = 0, []
    for line, row in enumerate(read(path, needed), start=2):
        try:
            one(row)
            done += 1
        except Refused as reason:
            refused.append({"line": line, "error": reason.code, "message": str(reason)})
    return {"imported": done, "refused": refused}


def weights_file(book, path):
    """Columns: hive, day, kg."""
    return bring(book, path, ["hive", "day", "kg"], lambda r: weights.add(book, r["hive"], number(r["kg"]), r["day"]))


def inspections_file(book, path):
    """Columns: hive, day; and if they are there queen_seen, brood_frames, food_kg, temper, note."""
    def one(row):
        dates.parse(row["day"])
        inspections.add(book, row["hive"], row["day"], row.get("queen_seen", "").lower() in ("yes", "1", "x"),
                        int(number(row.get("brood_frames") or "0")), number(row.get("food_kg") or "0"),
                        row.get("temper") or "calm", row.get("note", ""))
    return bring(book, path, ["hive", "day"], one)
