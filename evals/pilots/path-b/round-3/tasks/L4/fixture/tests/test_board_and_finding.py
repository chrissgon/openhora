import unittest
from datetime import date

from smallcoat import finding, notices, store
from tests.helpers import DeskTest


class Board(DeskTest):
    def test_closed_days_hang_three_weeks_before(self):
        text = self.call("room notices --room millgate --date 2026-02-24")["notices"]["closed"]
        self.assertIn("Tuesday 10 March", text)
        self.assertIn("Saturday 14 March", text)
        self.assertIn("again on Tuesday 17 March", text)
        self.assertNotIn("closed", self.call("room notices --room millgate --date 2026-02-10")["notices"])

    def test_what_we_are_short_of(self):
        for size in notices.ANIMALS:
            for _ in range(notices.SHORT if size not in (98, 104) else 2):
                self.call(f"item bring --room fenlow --kind shirt --size {size} --condition B --date 2026-02-06")
        text = self.call("room notices --room fenlow --date 2026-02-20")["notices"]["short"]
        self.assertIn("98, the sheep", text)
        self.assertNotIn("goose", text)

    def test_the_month_hangs_there_for_one_week(self):
        self.call("item bring --room quayside --kind shirt --size 98 --condition B --date 2026-01-07")
        self.assertIn("1 pieces came in.", self.call("room notices --room quayside --date 2026-02-04")["notices"]["month"])
        self.assertNotIn("month", self.call("room notices --room quayside --date 2026-02-11")["notices"])

    def test_signs(self):
        self.assertIn("98\nthe sheep\nfor children from 93 to 98 centimetres", notices.size_signs())


class Finding(DeskTest):
    def setUp(self):
        super().setUp()
        for name in ("Meyer", "Van-Hoek", "Mayer-Holt", "Schmidt"):
            self.family(name=name)

    def found(self, line):
        return [entry["family"] for entry in self.call(f"family find {line}")["families"]]

    def test_names_that_sound_alike(self):
        self.assertEqual(self.found("--name vanhoek"), ["F002"])
        self.assertEqual(self.found("--name Schmitt"), ["F004"])
        self.assertEqual(self.found("--name holt"), ["F003"])

    def test_two_letters_are_too_few(self):
        self.assertEqual(self.found("--name me"), [])

    def test_the_first_name_of_a_child(self):
        self.assertEqual(self.found("--name Meyer --first-name kim"), ["F001"])
        self.assertEqual(self.found("--name Meyer --first-name bo"), [])
        self.assertFalse(finding.is_child(store.empty(), "F001", "Kim"))

    def test_no_child_stands_in_the_answer(self):
        self.assertEqual(sorted(self.call("family find --name Meyer")["families"][0]), ["family", "name", "room"])


if __name__ == "__main__":
    unittest.main()
