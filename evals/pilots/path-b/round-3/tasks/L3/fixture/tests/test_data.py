"""The lists in data/ and the years in data/archive/: slips in them are found here and not at the desk."""
import csv
import unittest
from datetime import date
from pathlib import Path

from toollib import api, members, tools

DATA = Path(__file__).parent.parent / "data"


def rows(name):
    with open(DATA / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Lists(unittest.TestCase):
    def test_tools(self):
        found = rows("tools.csv")
        self.assertEqual([r["id"] for r in found], [f"T-{i:03d}" for i in range(1, len(found) + 1)])
        for row in found:
            with self.subTest(row["id"]):
                self.assertIn(row["state"], tools.STATES)
                self.assertIn(row["owner"], ("own", "vale"))
                self.assertGreater(int(row["value_cents"]), 0)

    def test_eight_machines_belong_to_the_ring(self):
        self.assertEqual(sum(r["owner"] == "vale" for r in rows("tools.csv")), 8)

    def test_members(self):
        found = rows("members.csv")
        self.assertEqual(len({r["email"] for r in found}), len(found))
        self.assertEqual(sum(r["kind"] == "group" for r in found), 6)
        for row in found:
            with self.subTest(row["id"]):
                self.assertIn(row["kind"], members.KINDS)
                self.assertLess(date.fromisoformat(row["joined"]), date.fromisoformat(row["paid_until"]))


class Archive(unittest.TestCase):
    """Past years are not touched. The report of a year and its list belong together."""

    def test_the_days_late_are_right(self):
        for year in ("2025", "2026"):
            for row in rows(f"archive/loans-{year}.csv"):
                with self.subTest(row["loan"]):
                    late = (date.fromisoformat(row["returned"]) - date.fromisoformat(row["due"])).days
                    self.assertEqual(int(row["days_late"]), max(0, late))

    def test_the_year_2025_as_it_was_read_out(self):
        found = rows("archive/loans-2025.csv")
        ring = {r["id"] for r in rows("tools.csv") if r["owner"] == "vale"}
        self.assertEqual((len(found), sum(r["days_late"] != "0" for r in found)), (430, 81))
        self.assertEqual(sum(int(r["fee_cents"]) for r in found if r["tool"] not in ring), 27450)
        self.assertEqual(sum(int(r["fee_cents"]) for r in found if r["tool"] in ring), 6400)


class Paths(unittest.TestCase):
    def test_every_path_is_in_the_reference(self):
        text = "\n".join(p.read_text(encoding="utf-8") for p in (DATA.parent / "docs" / "api").glob("*.md"))
        for _, pattern, _ in api.ROUTES:
            with self.subTest(pattern):
                self.assertIn(pattern.split("(")[0].rstrip("/"), text)


if __name__ == "__main__":
    unittest.main()
