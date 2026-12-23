import unittest
from datetime import date, datetime

from tarsk import timetable
from tarsk.errors import NotFound


class TimetableTest(unittest.TestCase):
    def test_a_weekday_in_spring(self):
        found = timetable.sailings_on(date(2027, 4, 14), "TARSK")
        self.assertEqual(found[0], "TARSK-OUT-20270414-0700")
        self.assertEqual(len(found), 8)

    def test_a_weekend_has_other_times(self):
        self.assertIn("TARSK-OUT-20270417-1830", timetable.sailings_on(date(2027, 4, 17)))
        self.assertNotIn("TARSK-OUT-20270417-0700", timetable.sailings_on(date(2027, 4, 17)))

    def test_they_come_in_the_order_of_the_day(self):
        times = [timetable.departure(s) for s in timetable.sailings_on(date(2027, 7, 1))]
        self.assertEqual(times, sorted(times))

    def test_no_ship_on_christmas_day(self):
        self.assertEqual(timetable.sailings_on(date(2027, 12, 25)), [])

    def test_no_season_no_ship(self):
        self.assertEqual(timetable.sailings_on(date(2030, 1, 1)), [])

    def test_the_way_back_begins_on_the_island(self):
        trip = timetable.find("TARSK-BACK-20270414-1100")
        self.assertEqual((trip["from"], trip["to"]), ("Tarsk", "Wendle Quay"))
        self.assertEqual(trip["arrival"], datetime(2027, 4, 14, 11, 55))

    def test_a_ship_that_is_not_in_the_timetable(self):
        for name in ("TARSK-OUT-20270414-0905", "nonsense", "TARSK-OUT-2027-0900"):
            with self.subTest(name), self.assertRaises(NotFound):
                timetable.find(name)

    def test_seasons_follow_each_other_without_a_gap(self):
        from tarsk import config
        seasons = config.timetable()["seasons"]
        for one, two in zip(seasons, seasons[1:]):
            gap = date.fromisoformat(two["from"]) - date.fromisoformat(one["to"])
            self.assertEqual(gap.days, 1, two["name"])


if __name__ == "__main__":
    unittest.main()
