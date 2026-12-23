"""What a member of staff did, for the day we have to ask. One row per act; the table only grows.

The details are for us, inside the shop. They never leave it in an export (decision 0006).
"""
from shop import clock, db


def write(conn, staff, action, subject, details=""):
    conn.execute(
        "INSERT INTO audit (staff, action, subject, details, created_at) VALUES (?, ?, ?, ?, ?)",
        (staff, action, str(subject), details, clock.stamp()),
    )


def read(conn, subject=None, limit=50):
    if subject:
        return db.many(conn, "SELECT * FROM audit WHERE subject = ? ORDER BY id DESC LIMIT ?", str(subject), limit)
    return db.many(conn, "SELECT * FROM audit ORDER BY id DESC LIMIT ?", limit)
