"""Customers, by number. The rules are in docs/product/customers.md.

    active   may do everything
    blocked  may not order; what we owe them we still pay back
    closed   the account has ended; name and address are gone, the number stays for the books
"""
import csv
import re

from shop import clock, credit, db
from shop.errors import refuse

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]+$")


def load(conn, path):
    new = 0
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            done = conn.execute(
                "INSERT OR IGNORE INTO customers (number, name, email, status, created_at) VALUES (?, ?, ?, ?, ?)",
                (row["number"], row["name"], row["email"], row["status"], row["since"]),
            )
            new += done.rowcount
    return new


def get(conn, number):
    row = db.one(conn, "SELECT * FROM customers WHERE number = ?", number)
    if row is None:
        refuse("no_such_customer", f"no customer {number}", customer=number)
    return row


def must_be_active(conn, number):
    """For everything a customer starts, and everything we give them that they are not owed."""
    row = get(conn, number)
    if row["status"] != "active":
        refuse("customer_" + row["status"], f"customer {number} is {row['status']}", customer=number)
    return row


def add(conn, name, email):
    """A new customer gets the next free number: C0001, C0002, ..."""
    if not name.strip():
        refuse("bad_name", "a customer has a name")
    if not _EMAIL.match(email):
        refuse("bad_email", f"not an e-mail address: {email!r}")
    if db.one(conn, "SELECT 1 FROM customers WHERE email = ? AND status <> 'closed'", email):
        refuse("email_taken", "another account uses this address")
    last = db.one(conn, "SELECT MAX(CAST(SUBSTR(number, 2) AS INTEGER)) FROM customers")[0] or 0
    number = f"C{last + 1:04d}"
    conn.execute(
        "INSERT INTO customers (number, name, email, created_at) VALUES (?, ?, ?, ?)",
        (number, name.strip(), email, clock.stamp()),
    )
    return number


def block(conn, number):
    if get(conn, number)["status"] == "closed":
        refuse("customer_closed", f"customer {number} is closed", customer=number)
    conn.execute("UPDATE customers SET status = 'blocked' WHERE number = ?", (number,))


def unblock(conn, number):
    if get(conn, number)["status"] == "closed":
        refuse("customer_closed", f"customer {number} is closed", customer=number)
    conn.execute("UPDATE customers SET status = 'active' WHERE number = ?", (number,))


def close(conn, number):
    """End an account: the name and the address go, the number and the orders stay.

    An account we owe something to, or that waits for something from us, cannot be closed: see `open_matters`.
    """
    get(conn, number)
    waiting = open_matters(conn, number)
    if waiting:
        refuse("account_has_open_matters", f"customer {number} cannot be closed yet", customer=number, open=waiting)
    conn.execute(
        "UPDATE customers SET status = 'closed', name = 'closed account', email = ? WHERE number = ?",
        (f"{number.lower()}@closed.example", number),
    )


def open_matters(conn, number):
    """The reasons an account must stay open for now, as short codes. Empty when there are none."""
    found = []
    upcoming = db.one(
        conn,
        "SELECT 1 FROM orders o JOIN order_lines l ON l.order_number = o.number JOIN events e ON e.code = l.sku"
        " WHERE o.customer = ? AND e.starts_at > ?"
        " AND l.quantity > (SELECT COALESCE(SUM(rl.quantity), 0) FROM refund_lines rl JOIN refunds r ON r.id = rl.refund_id"
        "                   WHERE r.order_number = o.number AND rl.sku = l.sku)",
        number,
        clock.stamp(),
    )
    if upcoming:
        found.append("ticket_for_a_coming_event")
    if credit.balance(conn, number):
        found.append("store_credit")
    return found


def describe(row):
    return {"customer": row["number"], "name": row["name"], "email": row["email"], "status": row["status"]}
