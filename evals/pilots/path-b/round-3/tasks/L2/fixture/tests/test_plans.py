import unittest

from stavewell import plans
from stavewell.errors import PlanLimit


class Prices(unittest.TestCase):
    def test_monthly(self):
        self.assertEqual([plans.monthly_price(plans.Plan(k)) for k in plans.ORDER], [900, 1900, 3400])

    def test_the_add_on_costs_the_same_all_year(self):
        small = plans.Plan(plans.SMALL, add_on=True)
        self.assertEqual(plans.monthly_price(small), 1300)
        self.assertEqual(plans.yearly_price(small), 13000)

    def test_ten_months_for_twelve(self):
        self.assertEqual([plans.yearly_price(plans.Plan(k)) for k in plans.ORDER], [9000, 19000, 34000])

    def test_nobody_buys_what_the_plan_has(self):
        with self.assertRaises(ValueError):
            plans.Plan(plans.CHAMBER, add_on=True)

    def test_who_has_practice_tracks(self):
        self.assertFalse(plans.Plan(plans.SMALL).has_practice_tracks)
        self.assertTrue(plans.Plan(plans.SMALL, add_on=True).has_practice_tracks)
        self.assertTrue(plans.Plan(plans.FULL).has_practice_tracks)

    def test_euros(self):
        self.assertEqual(plans.euros(900), "€9")
        self.assertEqual(plans.euros(7505), "€75.05")


class Singers(unittest.TestCase):
    def test_edges(self):
        found = [plans.smallest_plan_for(n) for n in (1, 20, 21, 45, 46, 90, 91)]
        self.assertEqual(found, ["small", "small", "chamber", "chamber", "full", "full", None])

    def test_the_message_names_a_plan_and_a_price(self):
        with self.assertRaises(PlanLimit) as caught:
            plans.check_singers(plans.Plan(plans.CHAMBER), 46)
        self.assertEqual(caught.exception.details["fits"], plans.FULL)
        self.assertIn("€34 per month", caught.exception.message)

    def test_above_ninety(self):
        with self.assertRaises(PlanLimit) as caught:
            plans.check_singers(plans.Plan(plans.FULL), 91)
        self.assertIsNone(caught.exception.details["fits"])


if __name__ == "__main__":
    unittest.main()
