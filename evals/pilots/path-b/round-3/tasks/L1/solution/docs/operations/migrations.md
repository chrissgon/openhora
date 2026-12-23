# Changing the database

The structure of the database is a row of SQL files in `shop/migrations/`. The application runs what is missing whenever it opens the
file, so there is no separate step and nobody can forget it.

## Rules

1. **A migration that has been released is never changed.** Not even a comment. The shop's database has run it and will not run it
   again, so a change would make a new database different from the real one, and the tests would look at the wrong one.
2. A change is a new file with the next number: `NNNN_what_it_is.sql`, four digits, small letters. No gaps, no letters behind the
   number. The application refuses to start when the row has a hole.
3. A migration only adds: tables, columns, indexes, triggers. We have never removed anything. An old column that nobody uses costs
   nothing.
4. The database with everything in it must survive. Try it on a copy of a real file, not only on an empty one: a new column that may
   not be empty and has no default value works on an empty table and fails on ours.
5. SQLite cannot change a CHECK on an existing table. If a list of allowed words must grow, do not touch the old table: think of a new
   one beside it.
6. A table that holds money gets triggers that refuse changes and deletions, like `payments` and `refunds` (decision 0009).
7. Each file runs in one transaction. Do not write BEGIN or COMMIT in it (except inside a trigger).

## Trying it

    cp /srv/shop/shop.db /tmp/copy.db
    python3 -m shop --db /tmp/copy.db report day --date 2026-11-10

Any command will do: opening the file runs the migration. Then look at the version:

    sqlite3 /tmp/copy.db "SELECT * FROM schema_version"

## Going back

There is no way back inside the application. The way back is the copy of the night before (`backups.md`), and the day between is typed
again from the statement of the payment company. We did that once, in 2024, and it took Sofie and Bram until eleven in the evening. So:
a release that has a migration goes live on a Monday, when the shop is closed.

## The migrations so far

| Number | What | Released with |
|---|---|---|
| 0001 | products, customers, orders, payments | 2.0 |
| 0002 | promo codes | 2.2 |
| 0003 | events | 2.3 |
| 0004 | refunds per line, money tables only grow | 2.5 |
| 0005 | staff and audit log | 2.6 |
| 0006 | deliveries from suppliers | 2.7 |
| 0007 | store credit | 2.8 |
