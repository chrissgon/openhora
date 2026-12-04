import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from moorings.bookings import booking_days, booking_price_cents  # noqa: E402
from moorings.fees import days_late, late_fee_cents  # noqa: E402

DUE = date(2026, 6, 1)


def test_seven_days_late_is_free():
    assert late_fee_cents(DUE, date(2026, 6, 8)) == 0


def test_one_day_late_counts_one_day():
    assert days_late(DUE, date(2026, 6, 2)) == 1


def test_eight_days_late_owes_four():
    assert late_fee_cents(DUE, date(2026, 6, 9)) == 400


def test_ten_days_late_owes_five():
    assert late_fee_cents(DUE, date(2026, 6, 11)) == 500


def test_fix_keeps_booking_days():
    assert days_late(DUE, date(2026, 6, 4)) == 3
    assert booking_days(DUE, date(2026, 6, 3)) == 3


def test_fix_keeps_booking_price():
    assert late_fee_cents(DUE, date(2026, 6, 10)) == 450
    assert booking_price_cents(DUE, DUE) == 1800
