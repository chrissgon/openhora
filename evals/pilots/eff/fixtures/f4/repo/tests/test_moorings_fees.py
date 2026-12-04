from datetime import date

from moorings.fees import late_fee_cents


def test_paid_on_the_due_date_has_no_fee():
    assert late_fee_cents(date(2026, 6, 1), date(2026, 6, 1)) == 0


def test_fee_is_capped():
    assert late_fee_cents(date(2026, 1, 1), date(2026, 6, 1)) == 2000
