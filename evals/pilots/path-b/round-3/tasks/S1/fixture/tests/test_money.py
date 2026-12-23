import unittest

from hall.errors import BadInput
from hall.money import decimal_comma, euros, parse_euros, share_to_give, share_to_pay


class Shares(unittest.TestCase):
    """Decision 0004: 5 cents, and the customer gains."""

    def test_exact_share_is_not_changed(self):
        self.assertEqual(share_to_pay(5000, 80), 4000)
        self.assertEqual(share_to_give(5000, 50), 2500)

    def test_what_the_customer_pays_goes_down(self):
        # 80 % of 3.30 is 2.64
        self.assertEqual(share_to_pay(330, 80), 260)

    def test_what_the_customer_gets_goes_up(self):
        # 50 % of 11.35 is 5.675
        self.assertEqual(share_to_give(1135, 50), 570)

    def test_zero(self):
        self.assertEqual(share_to_pay(0, 80), 0)
        self.assertEqual(share_to_give(0, 80), 0)

    def test_fractions_of_a_cent_never_enter(self):
        with self.assertRaises(TypeError):
            share_to_pay(12.5, 80)


class Texts(unittest.TestCase):
    def test_euros(self):
        self.assertEqual(euros(12550), "€125.50")
        self.assertEqual(euros(5), "€0.05")
        self.assertEqual(euros(-900), "-€9.00")

    def test_decimal_comma(self):
        self.assertEqual(decimal_comma(12550), "125,50")
        self.assertEqual(decimal_comma(-5), "-0,05")

    def test_parse(self):
        for text, cents in (("12", 1200), ("12.5", 1250), ("12,50", 1250), ("€7", 700), (" 0.05 ", 5)):
            with self.subTest(text=text):
                self.assertEqual(parse_euros(text), cents)

    def test_parse_refuses(self):
        for text in ("", "twelve", "1.234", "-5", "1.2.3", "5."):
            with self.subTest(text=text), self.assertRaises(BadInput):
                parse_euros(text)
