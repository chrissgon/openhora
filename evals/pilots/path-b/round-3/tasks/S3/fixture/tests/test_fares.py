import unittest

from tarsk import fares, money
from tarsk.errors import NotAllowed


class FaresTest(unittest.TestCase):
    def total(self, *args, **kwargs):
        return fares.total(fares.price(*args, **kwargs))

    def test_a_family(self):
        self.assertEqual(self.total("TARSK", adults=2, children=2), 2 * 1480 + 2 * 740)

    def test_children_pay_half(self):
        self.assertEqual(self.total("ORRIN", adults=1, children=1), 960 + 480)

    def test_bike_and_dog(self):
        self.assertEqual(self.total("TARSK", adults=1, bikes=1, dogs=1), 1480 + 400 + 300)

    def test_a_car(self):
        self.assertEqual(self.total("TARSK", adults=2, vehicle="car"), 2960 + 4200)

    def test_little_orrin_has_no_car_deck(self):
        with self.assertRaises(NotAllowed):
            fares.price("ORRIN", adults=1, vehicle="car")

    def test_islanders(self):
        self.assertEqual(self.total("TARSK", adults=1, children=1, resident=True), 520 + 260)

    def test_twelve_people_are_a_group(self):
        self.assertEqual(self.total("TARSK", adults=10, children=2), 10 * 1180 + 2 * 590)
        self.assertEqual(self.total("TARSK", adults=11), 11 * 1480)

    def test_nobody_is_no_booking(self):
        with self.assertRaises(NotAllowed):
            fares.price("TARSK", dogs=1)

    def test_day_ticket(self):
        self.assertEqual(fares.day_ticket(2, 1), 2 * 3400 + 1700)


class MoneyTest(unittest.TestCase):
    def test_words(self):
        self.assertEqual(money.text(1480), "€14.80")
        self.assertEqual(money.text(5), "€0.05")
        self.assertEqual(money.text(-250), "-€2.50")

    def test_a_share_is_rounded_down_to_ten_cents(self):
        self.assertEqual(money.share(1490, 50), 740)
        self.assertEqual(money.share(1480, 33), 480)
        self.assertEqual(money.share(0, 50), 0)

    def test_half_a_fare(self):
        self.assertEqual(money.half(1180), 590)
        self.assertEqual(money.half(1190), 590)

    def test_for_an_export(self):
        self.assertEqual(money.plain(1805), "18.05")


if __name__ == "__main__":
    unittest.main()
