import csv
import tempfile
import unittest
from pathlib import Path

from skepwise import harvests, hives, mites, register, treatments
from tests.helper import BookTest


class Withdrawal(BookTest):
    def test_honey_after_fourteen_days(self):
        row = treatments.add(self.book, self.red, "thymella", "2026-06-02", "2026-06-30")
        self.assertEqual(row["honey_from"], "2026-07-15")

    def test_no_honey_before(self):
        treatments.add(self.book, self.red, "thymella", "2026-06-02", "2026-06-30")
        for day in ("2026-06-02", "2026-06-20", "2026-07-01", "2026-07-14"):
            with self.subTest(day):
                self.refused("withdrawal", harvests.add, self.book, self.red, 10, day)
        harvests.add(self.book, self.red, 10, "2026-06-01")
        harvests.add(self.book, self.red, 10, "2026-07-15")
        harvests.add(self.book, self.blue, 10, "2026-07-01")

    def test_r202_the_fourteenth_day_is_still_too_early(self):
        treatments.add(self.book, self.red, "thymella", "2026-06-30", "2026-07-28")
        self.assertEqual(self.refused("withdrawal", harvests.add, self.book, self.red, 22, "2026-08-11")["honey_from"], "2026-08-12")
        harvests.add(self.book, self.red, 22, "2026-08-12")

    def test_r202_every_medicine_of_the_table(self):
        for name, day in (("thymella", "2026-07-15"), ("acivap", "2026-07-08"), ("oxadrop", "2026-07-01"), ("strip-a", "2026-07-22")):
            with self.subTest(name):
                self.assertEqual(treatments.add(self.book, self.red, name, "2026-06-30")["honey_from"], day)

    def test_the_one_that_ends_last_counts(self):
        treatments.add(self.book, self.red, "strip-a", "2026-06-01", "2026-07-01")
        treatments.add(self.book, self.red, "acivap", "2026-07-05")
        self.day("2026-07-06")
        self.assertGreater(hives.describe(self.book, self.red)["honey_from"], "2026-07-20")

    def test_what_cannot_be(self):
        self.refused("no_such_product", treatments.add, self.book, self.red, "garlic")
        self.refused("bad_days", treatments.add, self.book, self.red, "thymella", "2026-06-10", "2026-06-09")


class Register(BookTest):
    def write(self, first, last):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "register.csv"
            answer = register.write(self.book, first, last, path)
            raw = path.read_bytes()
        rows = list(csv.reader(raw.decode("utf-8").splitlines(), delimiter=";"))
        self.assertEqual(answer["treatments"], len(rows) - 1)
        self.assertEqual(raw.count(b"\r\n"), len(rows))
        return rows

    def test_the_form_of_the_authorities(self):
        treatments.add(self.book, self.red, "thymella", "2026-06-02", "2026-06-30", "2 plates")
        rows = self.write("2026-01-01", "2026-12-31")
        self.assertEqual(rows, [
            ["No", "Hive", "Place", "Product", "Substance", "First day", "Last day", "Amount", "Withdrawal until", "Reason"],
            ["1", "Red", "Dunmarrow", "Thymella plates", "thymol", "2026-06-02", "2026-06-30", "2 plates", "2026-07-14", "mites"]])

    def test_what_was_running_in_the_period(self):
        treatments.add(self.book, self.blue, "acivap", "2026-07-20")
        treatments.add(self.book, self.red, "thymella", "2026-06-02", "2026-06-30")
        treatments.add(self.book, self.green, "oxadrop", "2025-12-14")
        self.assertEqual([r[1] for r in self.write("2026-06-30", "2026-07-20")[1:]], ["Red", "Blue"])
        self.assertEqual([r[1] for r in self.write("2025-12-01", "2026-06-02")[1:]], ["Green", "Red"])
        self.refused("bad_days", self.write, "2026-06-30", "2026-06-29")

    def test_r210_closed_hives_are_in_it(self):
        for hive in (self.red, self.blue, self.green):
            treatments.add(self.book, hive, "oxadrop", "2025-12-14")
        hives.close(self.book, self.blue, "dead", "2026-02-10")
        hives.close(self.book, self.green, "sold", "2026-02-20")
        self.assertEqual([r[1] for r in self.write("2025-12-01", "2026-10-13")[1:]], ["Red", "Blue", "Green"])

    def test_r205_the_place_is_the_one_of_the_first_day(self):
        treatments.add(self.book, self.red, "thymella", "2026-06-20", "2026-07-18")
        treatments.add(self.book, self.red, "acivap", "2026-07-21")
        hives.move(self.book, self.red, self.heath, "2026-07-20")
        self.assertEqual([r[2] for r in self.write("2026-01-01", "2026-10-13")[1:]], ["Dunmarrow", "Garrach Heath"])


class Mites(BookTest):
    def test_a_board(self):
        count = mites.add_board(self.book, self.red, 0, "2026-08-03", "2026-08-10")
        self.assertEqual((count["count"], count["kind"], count["per_day"], count["limit"], count["advice"]), ("M-001", "board", 0.0, 10, "none"))
        self.assertEqual(mites.add_board(self.book, self.red, 300, "2026-08-03", "2026-08-10")["advice"], "treat")
        self.refused("bad_days", mites.add_board, self.book, self.red, 5, "2026-08-03", "2026-08-03")
        self.refused("bad_count", mites.add_board, self.book, self.red, -1, "2026-08-03", "2026-08-10")

    def test_r203_the_days_are_the_nights_in_between(self):
        self.assertEqual(mites.add_board(self.book, self.red, 84, "2026-08-03", "2026-08-10")["per_day"], 12.0)
        count = mites.add_board(self.book, self.red, 77, "2026-08-03", "2026-08-10")
        self.assertEqual((count["per_day"], count["advice"]), (11.0, "treat"))

    def test_r215_the_limit_in_july_is_ten(self):
        count = mites.add_board(self.book, self.red, 98, "2026-07-10", "2026-07-17")
        self.assertEqual((count["per_day"], count["limit"], count["advice"]), (14.0, 10, "treat"))

    def test_the_limit_of_the_season(self):
        found = {last: mites.add_board(self.book, self.red, 1, first, last)["limit"]
                 for first, last in (("2026-02-20", "2026-02-28"), ("2026-02-22", "2026-03-01"), ("2026-05-20", "2026-05-31"),
                                     ("2026-05-28", "2026-06-01"), ("2026-08-28", "2026-08-31"), ("2026-08-28", "2026-09-01"))}
        self.assertEqual(list(found.values()), [1, 5, 5, 10, 10, 5])

    def test_a_wash(self):
        count = mites.add_wash(self.book, self.red, 9, 300)
        self.assertEqual((count["percent"], count["limit"], count["advice"]), (3.0, 3.0, "treat"))
        self.assertEqual([mites.add_wash(self.book, self.red, m, 300)["advice"] for m in (4, 5, 8)], ["none", "watch", "watch"])
        self.refused("too_few_bees", mites.add_wash, self.book, self.red, 1, 99)


if __name__ == "__main__":
    unittest.main()
