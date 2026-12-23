import unittest
from datetime import date

from stavewell import billing, plans
from stavewell.billing import Subscription


def small(add_on=False, yearly=False, paid=date(2026, 2, 1), joined=date(2024, 9, 1), trial=False):
    return Subscription(plans.Plan(plans.SMALL, add_on=add_on, yearly=yearly), paid, joined, trial)


class Months(unittest.TestCase):
    def test_the_last_day_of_a_short_month(self):
        self.assertEqual(billing.add_months(date(2026, 1, 31), 1), date(2026, 2, 28))

    def test_a_month_begins_on_the_day_of_payment(self):
        self.assertEqual(billing.months_begun(date(2026, 1, 10), date(2026, 1, 10)), 1)
        self.assertEqual(billing.months_begun(date(2026, 1, 10), date(2026, 2, 9)), 1)
        self.assertEqual(billing.months_begun(date(2026, 1, 10), date(2026, 2, 10)), 2)

    def test_next_payment(self):
        self.assertEqual(billing.next_payment(small()), date(2026, 3, 1))
        self.assertEqual(billing.next_payment(small(yearly=True)), date(2027, 2, 1))


class Offer(unittest.TestCase):
    def test_free_until_the_last_day_of_may(self):
        choir = small(add_on=True)
        self.assertEqual(billing.amount_due(choir, date(2026, 5, 31)), 900)
        self.assertEqual(billing.amount_due(choir, date(2026, 6, 1)), 1300)

    def test_a_choir_that_came_with_the_launch_has_no_offer(self):
        self.assertFalse(billing.offer_applies(small(joined=billing.LAUNCH), date(2026, 4, 1)))

    def test_silence_costs_nothing(self):
        self.assertFalse(billing.after_the_offer(small(add_on=True), wants_to_keep=None).add_on)
        self.assertTrue(billing.after_the_offer(small(add_on=True), wants_to_keep=True).add_on)


class Changes(unittest.TestCase):
    def test_moving_up_in_a_paid_year(self):
        choir = small(yearly=True, paid=date(2025, 10, 5))
        change = billing.change_to_larger(choir, plans.Plan(plans.FULL, yearly=True), date(2026, 2, 6))
        # Five months have begun, seven are left: 90 euros * 7 / 12.
        self.assertEqual(change.credit, 5250)
        self.assertEqual(change.to_pay, 34000 - 5250)

    def test_moving_up_by_the_month_credits_nothing(self):
        change = billing.change_to_larger(small(), plans.Plan(plans.CHAMBER), date(2026, 2, 20))
        self.assertEqual((change.credit, change.to_pay), (0, 1900))

    def test_moving_down_waits(self):
        full = Subscription(plans.Plan(plans.FULL), date(2026, 2, 1), date(2024, 1, 1))
        with self.assertRaises(ValueError):
            billing.change_to_larger(full, plans.Plan(plans.SMALL), date(2026, 2, 3))

    def test_taking_back_a_yearly_payment(self):
        choir = small(yearly=True)
        self.assertTrue(billing.can_take_back(choir, date(2026, 3, 3)))
        self.assertFalse(billing.can_take_back(choir, date(2026, 3, 4)))
        self.assertFalse(billing.can_take_back(small(), date(2026, 2, 2)))

    def test_a_trial_costs_nothing_and_lasts_thirty_days(self):
        self.assertEqual(billing.amount_due(small(trial=True), date(2026, 2, 2)), 0)
        self.assertEqual(billing.trial_ends(date(2026, 2, 1)), date(2026, 3, 3))


if __name__ == "__main__":
    unittest.main()
