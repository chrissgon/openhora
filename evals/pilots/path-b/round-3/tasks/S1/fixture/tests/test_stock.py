import datetime as dt

from hall import catalogue, rentals, stock
from hall.errors import NoStock
from tests.helpers import HallCase, at


class Stock(HallCase):
    def free(self, code, day, days=1):
        return stock.free(self.store, catalogue.item(code), dt.date.fromisoformat(day), days)

    def test_a_booking_takes_a_piece_for_its_days(self):
        self.assertEqual(self.free("ferrata", "2026-07-20"), 8)
        rentals.rent(self.store, self.now, self.guest, "ferrata", "2026-07-20", 3)
        self.assertEqual(self.free("ferrata", "2026-07-19"), 8)
        self.assertEqual(self.free("ferrata", "2026-07-20"), 7)
        self.assertEqual(self.free("ferrata", "2026-07-22"), 7)
        self.assertEqual(self.free("ferrata", "2026-07-23"), 8)

    def test_the_lowest_day_counts(self):
        rentals.rent(self.store, self.now, self.guest, "ferrata", "2026-07-20", 1)
        self.assertEqual(self.free("ferrata", "2026-07-18", 5), 7)

    def test_a_late_piece_stays_taken(self):
        number = rentals.rent(self.store, self.now, self.guest, "ferrata", "2026-07-14", 1)["id"]
        rentals.handover(self.store, self.now, number)
        self.assertEqual(self.free("ferrata", "2026-07-25"), 7)
        rentals.give_in(self.store, at("2026-07-16T10:00"), number)
        self.assertEqual(self.free("ferrata", "2026-07-25"), 8)

    def test_a_cancelled_rental_frees_the_piece(self):
        number = rentals.rent(self.store, self.now, self.guest, "ferrata", "2026-07-20", 1)["id"]
        rentals.cancel(self.store, self.now, number)
        self.assertEqual(self.free("ferrata", "2026-07-20"), 8)

    def test_nothing_left(self):
        for _ in range(8):
            rentals.rent(self.store, self.now, self.guest, "ferrata", "2026-07-20", 1)
        with self.assertRaises(NoStock) as caught:
            rentals.rent(self.store, self.now, self.month, "shoes,ferrata", "2026-07-19", 2)
        self.assertEqual(caught.exception.details, {"item": "ferrata"})
