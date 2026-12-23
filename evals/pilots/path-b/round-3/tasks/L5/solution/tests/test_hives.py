import unittest

from skepwise import dates, harvests, hives, inspections, queens
from tests.helper import BookTest


class Hives(BookTest):
    def test_a_new_hive(self):
        hive = hives.describe(self.book, self.red)
        self.assertEqual((hive["hive"], hive["name"], hive["apiary"], hive["since"]), ("H-001", "Red", "A-001", "2025-04-01"))
        self.assertEqual((hive["queen"], hive["last_inspection"], hive["honey_from"], hive["closed"]), (None, None, None, None))

    def test_names(self):
        self.refused("name_is_taken", hives.add, self.book, " red ", self.heath)
        self.refused("bad_name", hives.add, self.book, "  ", self.heath)
        self.refused("no_such_apiary", hives.add, self.book, "Yellow", "A-009")
        hives.close(self.book, self.red, "sold")
        self.assertEqual(hives.add(self.book, "Red", self.heath)["hive"], "H-004")

    def test_moving_is_written_down(self):
        self.assertEqual(hives.move(self.book, self.red, self.heath, "2026-07-20")["apiary"], self.heath)
        self.assertEqual(self.book.moves, [{"hive": "H-001", "from": "A-001", "to": "A-002", "day": "2026-07-20"}])
        self.refused("is_there_already", hives.move, self.book, self.red, self.heath)

    def test_where_it_stood_on_a_day(self):
        hives.move(self.book, self.red, self.heath, "2026-07-20")
        hives.move(self.book, self.red, self.orchard, "2026-09-14")
        for day, apiary in (("2026-07-20", self.orchard), ("2026-07-21", self.heath), ("2026-09-14", self.heath), ("2026-09-15", self.orchard)):
            with self.subTest(day):
                self.assertEqual(hives.apiary_on(self.book, self.red, dates.parse(day)), apiary)
        self.assertEqual(hives.apiary_on(self.book, self.blue, dates.parse("2026-08-01")), self.orchard)

    def test_a_closed_hive_takes_nothing_new_and_keeps_what_it_has(self):
        inspections.add(self.book, self.red, "2026-02-01")
        hive = hives.close(self.book, self.red, "dead", "2026-02-16")
        self.assertEqual((hive["closed"], hive["reason"], hive["last_inspection"]), ("2026-02-16", "dead", "2026-02-01"))
        for call in ((inspections.add, self.book, self.red), (harvests.add, self.book, self.red, 5),
                     (hives.move, self.book, self.red, self.heath), (hives.close, self.book, self.red, "dead")):
            self.refused("hive_is_closed", *call)
        self.refused("bad_reason", hives.close, self.book, self.blue, "tired")

    def test_the_list(self):
        hives.close(self.book, self.blue, "merged")
        self.assertEqual([h["name"] for h in hives.listed(self.book)], ["Red", "Green"])
        self.assertEqual([h["name"] for h in hives.listed(self.book, True)], ["Red", "Blue", "Green"])

    def test_no_record_about_tomorrow(self):
        self.refused("day_in_the_future", hives.add, self.book, "Yellow", self.heath, "2026-10-21")
        self.refused("bad_date", hives.add, self.book, "Yellow", self.heath, "20.10.2026")


class Queens(BookTest):
    def test_the_colour_of_her_year(self):
        for year, colour in ((2021, "white"), (2022, "yellow"), (2023, "red"), (2024, "green"), (2025, "blue")):
            with self.subTest(year):
                self.assertEqual(queens.add(self.book, self.red, year)["colour"], colour)

    def test_r201_every_year_has_a_colour(self):
        self.assertEqual([queens.colour(year) for year in range(2019, 2031)],
                         ["green", "blue", "white", "yellow", "red", "green", "blue", "white", "yellow", "red", "green", "blue"])

    def test_the_one_that_came_last(self):
        queens.add(self.book, self.red, 2025, True, "bred", "2026-06-20")
        queens.add(self.book, self.red, 2023, day="2025-04-01")
        self.assertEqual(queens.of_hive(self.book, self.red), {"born": 2025, "age": 1, "marked": True, "colour": "blue", "origin": "bred"})

    def test_what_cannot_be(self):
        self.refused("bad_year", queens.add, self.book, self.red, 2027)
        self.refused("bad_year", queens.add, self.book, self.red, 2018)
        self.refused("bad_origin", queens.add, self.book, self.red, 2025, origin="post")


class Inspections(BookTest):
    def test_an_inspection(self):
        self.assertEqual(inspections.add(self.book, self.red, "2026-06-12", True, 7, 8.5, "calm", " saw eggs "), {
            "inspection": "I-001", "hive": "H-001", "day": "2026-06-12", "queen_seen": True, "brood_frames": 7, "food_kg": 8.5,
            "temper": "calm", "note": "saw eggs"})

    def test_the_latest_first(self):
        for day in ("2026-05-20", "2026-06-12", "2026-06-01"):
            inspections.add(self.book, self.red, day)
        self.assertEqual([i["day"] for i in inspections.listed(self.book, self.red)], ["2026-06-12", "2026-06-01", "2026-05-20"])

    def test_r216_the_last_one_is_the_one_with_the_latest_day(self):
        inspections.add(self.book, self.red, "2026-06-12")
        inspections.add(self.book, self.red, "2026-05-20")
        self.assertEqual(hives.describe(self.book, self.red)["last_inspection"], "2026-06-12")
        inspections.add(self.book, self.red, "2026-06-12", food_kg=9)
        self.assertEqual(inspections.last(self.book, self.red)["id"], "I-003")

    def test_limits(self):
        self.refused("bad_frames", inspections.add, self.book, self.red, brood_frames=31)
        self.refused("bad_food", inspections.add, self.book, self.red, food_kg=61)
        self.refused("bad_temper", inspections.add, self.book, self.red, temper="angry")


if __name__ == "__main__":
    unittest.main()
