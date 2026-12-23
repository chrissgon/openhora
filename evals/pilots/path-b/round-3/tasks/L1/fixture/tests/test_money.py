import unittest

from shop import money
from shop.errors import ShopError


class Parse(unittest.TestCase):
    def test_forms_a_person_types(self):
        for text, cents in (("12", 1200), ("12.5", 1250), ("12,50", 1250), ("0.05", 5), (" 7 ", 700), ("0", 0)):
            with self.subTest(text):
                self.assertEqual(money.parse(text), cents)

    def test_everything_else_is_refused(self):
        for text in ("", "-5", "+5", "€5", "5 euros", "1.234", "1,234.50", "1e3", "٣", "five"):
            with self.subTest(text), self.assertRaises(ShopError):
                money.parse(text)


class Show(unittest.TestCase):
    def test_for_people(self):
        self.assertEqual(money.show(1250), "€12.50")
        self.assertEqual(money.show(5), "€0.05")
        self.assertEqual(money.show(-1999), "-€19.99")

    def test_for_the_books(self):
        self.assertEqual(money.for_books(1250), "12,50")
        self.assertEqual(money.for_books(-5), "-0,05")
        self.assertEqual(money.for_books(123456), "1234,56")


class Rounding(unittest.TestCase):
    def test_half_goes_up(self):
        self.assertEqual(money.percent(1050, 5), 53)  # 52.5
        self.assertEqual(money.percent(1049, 5), 52)  # 52.45
        self.assertEqual(money.share(5, 1, 2), 3)

    def test_nothing_of_nothing(self):
        self.assertEqual(money.percent(0, 15), 0)
        with self.assertRaises(ValueError):
            money.share(10, 1, 0)


class Split(unittest.TestCase):
    def test_parts_add_up(self):
        for cents, weights in ((100, [1, 1, 1]), (1, [5, 5]), (999, [4000, 995, 30]), (0, [3, 4])):
            with self.subTest(cents=cents, weights=weights):
                self.assertEqual(sum(money.split(cents, weights)), cents)

    def test_the_part_that_lost_most_gets_the_cent(self):
        self.assertEqual(money.split(100, [1, 1, 1]), [34, 33, 33])
        self.assertEqual(money.split(10, [1, 2, 3]), [2, 3, 5])

    def test_no_weight_no_part(self):
        self.assertEqual(money.split(50, []), [])
        self.assertEqual(money.split(50, [0, 0]), [0, 0])


if __name__ == "__main__":
    unittest.main()
