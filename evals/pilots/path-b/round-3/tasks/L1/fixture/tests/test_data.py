"""The files in data/ are what `init` and the bookkeeper read, so a slip in them is caught here."""
import csv
import re
import unittest
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
ARCHIVE = DATA / "archive"
AMOUNT = re.compile(r"^-?\d+,\d\d$")


def cents(text):
    return int(text.replace(",", ""))


def rows(path, delimiter=","):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.reader(f, delimiter=delimiter))


class Lists(unittest.TestCase):
    def test_numbers_are_used_once(self):
        for name in ("products.csv", "customers.csv", "staff.csv"):
            with self.subTest(name):
                keys = [r[0] for r in rows(DATA / name)[1:]]
                self.assertEqual(len(keys), len(set(keys)))

    def test_customer_numbers_have_no_gap(self):
        numbers = [r[0] for r in rows(DATA / "customers.csv")[1:]]
        self.assertEqual(numbers, [f"C{i:04d}" for i in range(1, len(numbers) + 1)])

    def test_a_closed_account_has_no_name(self):
        for number, name, email, status, _ in rows(DATA / "customers.csv")[1:]:
            with self.subTest(number):
                self.assertEqual(status == "closed", name == "closed account")
                self.assertTrue(email.endswith(".example"))

    def test_there_is_always_a_manager(self):
        self.assertIn("manager", {r[2] for r in rows(DATA / "staff.csv")[1:] if r[3] == "1"})


class Archive(unittest.TestCase):
    """Past exports keep the form that docs/operations/bookkeeping.md promises."""

    def test_the_last_line_is_the_total(self):
        for path in sorted(ARCHIVE.glob("*.csv")):
            with self.subTest(path.name):
                header, *lines, last = rows(path, ";")
                at = header.index("amount")
                self.assertTrue(all(AMOUNT.match(line[at]) for line in lines + [last]))
                self.assertEqual(last[0], "TOTAL")
                self.assertEqual(sum(cents(line[at]) for line in lines), cents(last[at]))

    def test_sales_and_payments_of_a_quarter_agree(self):
        for path in sorted(ARCHIVE.glob("payments-*.csv")):
            with self.subTest(path.name):
                sales = ARCHIVE / path.name.replace("payments", "sales")
                self.assertEqual(rows(path, ";")[-1][4], rows(sales, ";")[-1][5])

    def test_nobody_is_named(self):
        for path in sorted(ARCHIVE.glob("*.csv")):
            with self.subTest(path.name):
                self.assertNotIn("@", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
