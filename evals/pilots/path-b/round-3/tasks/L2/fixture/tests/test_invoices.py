import unittest
from datetime import date

from stavewell import invoices, plans
from stavewell.billing import Subscription


class InvoiceTest(unittest.TestCase):
    def test_number_has_no_gaps(self):
        self.assertEqual(invoices.number(2026, 42), "SW-26-00042")

    def test_a_year_of_chamber(self):
        choir = Subscription(plans.Plan(plans.CHAMBER, yearly=True), date(2026, 1, 5), date(2025, 1, 5))
        invoice = invoices.for_subscription("Harbour Voices", choir, date(2026, 1, 5), 7)
        self.assertEqual(invoice.total, 19000)
        self.assertEqual(invoice.due, date(2026, 1, 19))
        self.assertIn("€190", invoices.as_text(invoice))

    def test_the_offer_stands_on_the_invoice(self):
        choir = Subscription(plans.Plan(plans.SMALL, add_on=True), date(2026, 4, 1), date(2024, 1, 5))
        self.assertEqual(invoices.for_subscription("Tuesday Choir", choir, date(2026, 4, 1), 8).total, 900)
        self.assertEqual(invoices.for_subscription("Tuesday Choir", choir, date(2026, 6, 1), 9).total, 1300)


if __name__ == "__main__":
    unittest.main()
