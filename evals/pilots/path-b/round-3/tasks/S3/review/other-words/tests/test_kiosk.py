import unittest

from tests.helpers import OfficeTest


class KioskTest(OfficeTest):
    def look(self, now, reference):
        return self.run_json(now, "kiosk", "--booking", reference)

    def test_in_time_everything_lights_up(self):
        found = self.look("2027-04-14T03:00", self.book())
        self.assertEqual(found["buttons"], ["ticket", "change", "cancel"])
        self.assertIn("free of charge", found["screen"])

    def test_later_a_trip_can_only_be_cancelled(self):
        found = self.look("2027-04-14T03:01", self.book())
        self.assertEqual(found["buttons"], ["ticket", "cancel"])
        self.assertIn("we keep €7.40", found["screen"])
        self.assertIn("€22.20", found["screen"])

    def test_the_ship_has_left(self):
        found = self.look("2027-04-14T09:00", self.book())
        self.assertEqual(found["buttons"], [])
        self.assertIn("has left", found["screen"])

    def test_a_vehicle_goes_to_the_counter(self):
        found = self.look("2027-04-02T10:00", self.book("2027-04-01T10:00", self.MORNING, 1, 0, "--vehicle", "car"))
        self.assertEqual(found["buttons"], ["ticket"])
        self.assertIn("at the counter", found["screen"])

    def test_lines_fit_the_screen(self):
        reference = self.book()
        for now in ("2027-04-02T10:00", "2027-04-14T08:00", "2027-04-14T10:00"):
            for line in self.look(now, reference)["screen"].splitlines():
                self.assertLessEqual(len(line), 48, line)
            self.assertLessEqual(len(self.look(now, reference)["screen"].splitlines()), 9)


if __name__ == "__main__":
    unittest.main()
