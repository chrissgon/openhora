"""The tables under data/ are edited by hand, so the tests look for the slips a hand makes."""

import unittest

from hall import catalogue, courses, seasons, staff
from hall.clock import add_days, parse_day
from hall.errors import ApprovalNeeded, NotFound


class Tables(unittest.TestCase):
    def test_seasons_follow_each_other_without_a_gap(self):
        found = sorted(seasons.all_seasons().values(), key=lambda s: s.first_day)
        for one, following in zip(found, found[1:]):
            with self.subTest(season=following.code):
                self.assertEqual(add_days(one.last_day, 1), following.first_day)

    def test_season_of_a_day(self):
        self.assertEqual(seasons.season_on(parse_day("2026-10-04")).code, "2026-summer")
        self.assertEqual(seasons.season_on(parse_day("2026-10-05")).code, "2026-autumn")
        self.assertEqual(seasons.closing_time(parse_day("2026-10-05")), "22:30")
        with self.assertRaises(NotFound):
            seasons.season_on(parse_day("2031-01-01"))
        with self.assertRaises(NotFound):
            seasons.season("2020-spring")

    def test_courses_use_known_gear_and_real_instructors(self):
        known = catalogue.all_items()
        for course in courses.all_courses().values():
            with self.subTest(course=course.code):
                self.assertTrue(set(course.gear) <= set(known))
                self.assertEqual(staff.person(course.instructor)["role"], "instructor")

    def test_approval(self):
        self.assertIsNone(staff.require_lead(4000, None))
        self.assertEqual(staff.require_lead(4001, "S08"), "S08")
        with self.assertRaises(ApprovalNeeded):
            staff.require_lead(4001, "S05")
