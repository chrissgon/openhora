import unittest

from toollib import api
from tests.helper import LibraryTest


class Interface(LibraryTest):
    def setUp(self):
        super().setUp()
        for old, new in (("T-1", "T-001"), ("T-8", "T-208")):
            self.store.tools[new] = self.store.tools.pop(old)
        self.store.members["M-001"] = self.store.members.pop("M-1")

    def call(self, method, path, **body):
        return api.handle(self.store, method, path, body)

    def test_a_loan_from_beginning_to_end(self):
        status, loan = self.call("POST", "/v1/loans", member="M-001", tool="T-001")
        self.assertEqual((status, loan["loan"], loan["due_on"]), (201, "L-0001", "2026-11-17"))
        self.assertEqual(self.call("POST", "/v1/loans/L-0001/renew")[1]["due_on"], "2026-11-24")
        self.day("2026-11-27")
        status, loan = self.call("POST", "/v1/loans/L-0001/return")
        self.assertEqual((status, loan["days_late"], loan["pause_days"], loan["late_fee_cents"]), (200, 3, 3, 0))
        status, member = self.call("GET", "/v1/members/M-001")
        self.assertEqual((member["paused_until"], member["reason"], member["loans"]), ("2026-11-29", "paused", []))

    def test_the_member_is_not_named(self):
        self.assertNotIn("name", self.call("GET", "/v1/members/M-001")[1])

    def test_what_is_refused(self):
        self.call("POST", "/v1/loans", member="M-001", tool="T-001")
        self.assertEqual(self.call("POST", "/v1/loans", member="M-001", tool="T-001")[0], 409)
        self.assertEqual(self.call("GET", "/v1/loans/L-0009")[0], 404)
        self.assertEqual(self.call("POST", "/v1/loans", member="M-001")[0], 400)
        self.assertEqual(self.call("DELETE", "/v1/loans/L-0001")[0], 405)
        self.assertEqual(self.call("GET", "/v2/tools")[0], 404)

    def test_the_rules_as_numbers(self):
        status, rules = self.call("GET", "/v1/policy")
        self.assertEqual(status, 200)
        self.assertEqual((rules["loan_days"], rules["grace_days"], rules["pause_max_days"]), (14, 2, 30))
        for ended in ("late_fee_cents_per_day", "late_fee_max_cents", "no_borrowing_over_cents"):
            self.assertIsNone(rules[ended])
        self.assertEqual(rules["partner_late_fee_cents_per_day"], 200)

    def test_tools(self):
        self.assertEqual(len(self.call("GET", "/v1/tools")[1]["tools"]), 6)
        self.assertEqual(self.call("GET", "/v1/tools/T-208")[1]["owner"], "vale")


if __name__ == "__main__":
    unittest.main()
