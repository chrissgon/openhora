from shop import credit
from tests.helper import ShopTest


class Credit(ShopTest):
    def test_give_and_spend(self):
        credit.give(self.conn, "C0001", 2000, "trade-in", "sofie")
        self.assertEqual(credit.balance(self.conn, "C0001"), 2200)
        self.assertEqual(self.buy("TD-G1", use_credit=True)["credit_cents"], 2200)

    def test_limit(self):
        credit.give(self.conn, "C0001", 18000, "trade-in", "sofie")
        self.refused("over_credit_limit", credit.give, self.conn, "C0001", 5000, "goodwill", "runa")
