"""The book of a beekeeper: a folder with one CSV file per kind of record. docs/development/book-format.md describes it.

A command reads what it needs and writes the files it has changed. A file is written beside the old one and then takes its
place. A command that is refused writes nothing.
"""
import csv
import json
import os
from pathlib import Path

from skepwise.errors import refuse

COLUMNS = {
    "apiaries": ["id", "name", "place"],
    "hives": ["id", "name", "apiary", "since", "closed", "reason"],
    "moves": ["hive", "from", "to", "day"],
    "queens": ["hive", "born", "marked", "origin", "day"],
    "inspections": ["id", "hive", "day", "queen_seen", "brood_frames", "food_kg", "temper", "note"],
    "treatments": ["id", "hive", "product", "first_day", "last_day", "amount", "reason"],
    "mites": ["id", "hive", "kind", "first_day", "last_day", "mites", "bees"],
    "harvests": ["id", "hive", "day", "kg", "water_percent", "batch"],
    "feeds": ["id", "hive", "day", "kind", "kg"],
    "weights": ["hive", "day", "kg"],
}
LETTER = {"apiaries": "A", "hives": "H", "inspections": "I", "treatments": "T", "mites": "M", "harvests": "V", "feeds": "F"}


class Book:
    def __init__(self, folder, info, tables):
        self.folder = Path(folder) if folder else None
        self.info = info
        self.tables = tables
        self.changed = set()

    @classmethod
    def new(cls, keeper="", folder=None):
        book = cls(folder, {"version": 2, "keeper": keeper}, {name: [] for name in COLUMNS})
        book.changed = set(COLUMNS)
        return book

    @classmethod
    def open(cls, folder):
        folder = Path(folder)
        if not (folder / "book.json").exists():
            refuse("no_book", f"there is no book in {folder}; run init first")
        info = json.loads((folder / "book.json").read_text(encoding="utf-8"))
        tables = {}
        for name, columns in COLUMNS.items():
            path = folder / f"{name}.csv"
            rows = []
            if path.exists():
                with open(path, encoding="utf-8", newline="") as f:
                    rows = [{c: row.get(c) or "" for c in columns} for row in csv.DictReader(f)]
            tables[name] = rows
        return cls(folder, info, tables)

    def __getattr__(self, name):
        if name in COLUMNS:
            return self.tables[name]
        raise AttributeError(name)

    def add(self, table, **values):
        """Write a record; gives its number for the tables that have one."""
        row = {c: "" for c in COLUMNS[table]}
        if table in LETTER:
            row["id"] = f"{LETTER[table]}-{max((int(r['id'][2:]) for r in self.tables[table]), default=0) + 1:03d}"
        row.update({k: "" if v is None else str(v) for k, v in values.items()})
        self.tables[table].append(row)
        self.changed.add(table)
        return row

    def of_hive(self, table, hive):
        return [r for r in self.tables[table] if r["hive"] == hive]

    def save(self):
        if self.folder is None:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        if not (self.folder / "book.json").exists():
            (self.folder / "book.json").write_text(json.dumps(self.info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        for name in sorted(self.changed):
            beside = self.folder / f"{name}.new"
            with open(beside, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, COLUMNS[name], lineterminator="\n")
                writer.writeheader()
                writer.writerows(self.tables[name])
            os.replace(beside, self.folder / f"{name}.csv")
        self.changed.clear()
