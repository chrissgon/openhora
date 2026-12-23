import sqlite3
import tempfile
import unittest
from pathlib import Path

from shop import db
from shop.errors import ShopError
from tests.helper import ShopTest


class Migrations(unittest.TestCase):
    def test_numbers_have_no_gap(self):
        numbers = [n for n, _ in db.migration_files()]
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))

    def test_a_second_run_does_nothing(self):
        conn = db.open_db(":memory:")
        self.addCleanup(conn.close)
        self.assertEqual(db.version(conn), len(db.migration_files()))
        self.assertEqual(db.migrate(conn), [])

    def test_a_file_is_only_made_when_asked(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "shop.db")
            with self.assertRaises(ShopError) as caught:
                db.open_db(path)
            self.assertEqual(caught.exception.code, "no_database")
            db.open_db(path, create=True).close()
            db.open_db(path).close()


class MoneyTablesOnlyGrow(ShopTest):
    def test_payments_cannot_be_changed(self):
        self.buy("TD-G1")
        for sql in ("UPDATE payments SET amount_cents = 1", "DELETE FROM payments"):
            with self.subTest(sql), self.assertRaises(sqlite3.IntegrityError):
                self.conn.execute(sql)

    def test_a_transaction_that_fails_leaves_nothing(self):
        with self.assertRaises(ZeroDivisionError):
            with db.transaction(self.conn):
                self.conn.execute("UPDATE products SET stock = 0")
                1 / 0
        self.assertEqual(self.stock("TD-G1"), 5)


if __name__ == "__main__":
    unittest.main()
