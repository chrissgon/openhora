"""The database: one SQLite file, brought up to date by numbered SQL files.

`open_db` runs every migration the file has not seen, in order, each in its own transaction. The number of the last one
is in the table schema_version. How to write a migration: docs/operations/migrations.md.
"""
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from shop import clock
from shop.errors import refuse

MIGRATIONS = Path(__file__).parent / "migrations"
_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")


def migration_files():
    """[(number, path)], sorted. A gap or a double number is a mistake we want to see at once."""
    found = []
    for path in sorted(MIGRATIONS.glob("*.sql")):
        name = _NAME.match(path.name)
        if not name:
            raise RuntimeError(f"bad migration name: {path.name}")
        found.append((int(name.group(1)), path))
    if [n for n, _ in found] != list(range(1, len(found) + 1)):
        raise RuntimeError("migrations must be numbered 0001, 0002, ... without a gap")
    return found


def version(conn):
    row = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'").fetchone()
    if row is None:
        return 0
    return conn.execute("SELECT COALESCE(MAX(number), 0) FROM schema_version").fetchone()[0]


def migrate(conn):
    """Run what is missing; returns the numbers that ran."""
    done, ran = version(conn), []
    for number, path in migration_files():
        if number <= done:
            continue
        script = path.read_text(encoding="utf-8")
        conn.executescript(
            "BEGIN;\n"
            "CREATE TABLE IF NOT EXISTS schema_version (number INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);\n"
            f"{script}\n"
            f"INSERT INTO schema_version VALUES ({number}, '{clock.stamp()}');\n"
            "COMMIT;"
        )
        ran.append(number)
    return ran


def open_db(path, create=False):
    """Open the file and bring it up to date. Only `init` may create one: a mistyped path must not become a new shop."""
    if path != ":memory:" and not create and not Path(path).exists():
        refuse("no_database", f"no database at {path}; run init first")
    conn = sqlite3.connect(path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    migrate(conn)
    return conn


@contextmanager
def transaction(conn):
    """All or nothing. Every command that writes more than one row does it inside one of these."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def one(conn, sql, *values):
    return conn.execute(sql, values).fetchone()


def many(conn, sql, *values):
    return conn.execute(sql, values).fetchall()
