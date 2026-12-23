-- Store credit (decisions 0012 and 0014). One table for everything that happens with it.
--
-- A row without a `lot` opens a lot: an amount with a last day. A row with a `lot` takes something out of that lot. What is
-- left of a lot, and what a customer has, is the sum of the rows; it is never written down.
CREATE TABLE credit_moves (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    customer      TEXT NOT NULL REFERENCES customers (number),
    kind          TEXT NOT NULL CHECK (kind IN ('trade-in', 'goodwill', 'refund', 'spent', 'expired')),
    amount_cents  INTEGER NOT NULL CHECK (amount_cents <> 0),
    lot           INTEGER REFERENCES credit_moves (id),
    last_day      TEXT,
    order_number  INTEGER REFERENCES orders (number),
    refund_id     INTEGER REFERENCES refunds (id),
    staff         TEXT,
    note          TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL,
    CHECK ((lot IS NULL) = (amount_cents > 0)),
    CHECK ((lot IS NULL) = (last_day IS NOT NULL))
);

CREATE INDEX credit_moves_by_customer ON credit_moves (customer);
CREATE INDEX credit_moves_by_lot ON credit_moves (lot);
CREATE INDEX credit_moves_by_order ON credit_moves (order_number);

CREATE TRIGGER credit_moves_no_update BEFORE UPDATE ON credit_moves
BEGIN SELECT RAISE(ABORT, 'credit_moves only grow: write a new row'); END;
CREATE TRIGGER credit_moves_no_delete BEFORE DELETE ON credit_moves
BEGIN SELECT RAISE(ABORT, 'credit_moves only grow: write a new row'); END;
