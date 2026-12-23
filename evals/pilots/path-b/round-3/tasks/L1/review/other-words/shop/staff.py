"""Who works here and what they may do. The table of rights is in docs/operations/staff-permissions.md.

A command that gives money away or changes an account asks `may` first, and writes what was done with shop.audit.
"""
import csv

from shop import db
from shop.errors import refuse

RIGHTS = {
    "volunteer": {"sell"},
    "clerk": {"sell", "refund", "price", "credit"},
    "manager": {"sell", "refund", "price", "block", "close", "refund_late", "credit"},
}


def load(conn, path):
    new = 0
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            done = conn.execute(
                "INSERT OR IGNORE INTO staff (handle, name, role, active) VALUES (?, ?, ?, ?)",
                (row["handle"], row["name"], row["role"], int(row["active"])),
            )
            new += done.rowcount
    return new


def get(conn, handle):
    row = db.one(conn, "SELECT * FROM staff WHERE handle = ?", handle)
    if row is None or not row["active"]:
        refuse("no_such_staff", f"nobody works here as {handle!r}", staff=handle)
    return row


def may(conn, handle, right):
    """The staff row when this person has the right; refuses when not."""
    row = get(conn, handle)
    if right not in RIGHTS[row["role"]]:
        refuse("not_allowed", f"{handle} ({row['role']}) may not {right.replace('_', ' ')}", staff=handle, right=right)
    return row
