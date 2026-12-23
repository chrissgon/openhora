import datetime as dt

from hall import vouchers
from hall.errors import BadInput, NotFound, WrongState
from tests.helpers import HallCase


class Vouchers(HallCase):
    def test_sold(self):
        voucher = vouchers.issue(self.store, self.now, 5000, "cash")
        self.assertEqual(voucher["valid_until"], "2029-12-31")
        line = self.store["ledger"][-1]
        self.assertEqual((line["kind"], line["amount_cents"], line["method"]), ("voucher_sale", 5000, "cash"))

    def test_value(self):
        for cents in (900, 25100):
            with self.subTest(cents=cents), self.assertRaises(BadInput):
                vouchers.issue(self.store, self.now, cents)

    def test_used_in_parts(self):
        code = vouchers.issue(self.store, self.now, 5000)["id"]
        vouchers.use(self.store, code, 1500)
        self.assertEqual(vouchers.usable_cents(self.store, code, self.now.today), 3500)
        with self.assertRaises(WrongState):
            vouchers.use(self.store, code, 3600)
        vouchers.use(self.store, code, 3500)
        with self.assertRaises(WrongState):
            vouchers.usable_cents(self.store, code, self.now.today)

    def test_ended_or_unknown(self):
        code = vouchers.issue(self.store, self.now, 5000)["id"]
        with self.assertRaises(WrongState):
            vouchers.usable_cents(self.store, code, dt.date(2030, 1, 1))
        with self.assertRaises(NotFound):
            vouchers.get(self.store, "V0999")

    def test_never_more_than_its_value(self):
        code = vouchers.issue(self.store, self.now, 5000)["id"]
        self.assertEqual(vouchers.give_back(self.store, code, 400)["left_cents"], 5000)
