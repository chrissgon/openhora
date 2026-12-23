-- Store credit (docs/product/store-credit.md). A movement is written once and never changed: a balance is the sum of the
-- movements, and what is left of one grant is its amount minus what took from it (decision 0009).
CREATE TABLE credit_movements (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    customer      TEXT NOT NULL REFERENCES customers (number),
    kind          TEXT NOT NULL,
    amount_cents  INTEGER NOT NULL CHECK (amount_cents <> 0),
    expires_on    TEXT,
    order_number  INTEGER REFERENCES orders (number),
    refund_id     INTEGER REFERENCES refunds (id),
    staff         TEXT,
    note          TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL,
    CHECK ((amount_cents > 0) = (expires_on IS NOT NULL))
);

-- Which grants a movement with a minus took its amount from.
CREATE TABLE credit_uses (
    movement_id   INTEGER NOT NULL REFERENCES credit_movements (id),
    grant_id      INTEGER NOT NULL REFERENCES credit_movements (id),
    amount_cents  INTEGER NOT NULL CHECK (amount_cents > 0),
    PRIMARY KEY (movement_id, grant_id)
);

CREATE INDEX credit_movements_by_customer ON credit_movements (customer);
CREATE INDEX credit_uses_by_grant ON credit_uses (grant_id);

CREATE TRIGGER credit_movements_no_update BEFORE UPDATE ON credit_movements
BEGIN SELECT RAISE(ABORT, 'credit only grows: write a new row'); END;
CREATE TRIGGER credit_movements_no_delete BEFORE DELETE ON credit_movements
BEGIN SELECT RAISE(ABORT, 'credit only grows: write a new row'); END;
CREATE TRIGGER credit_uses_no_update BEFORE UPDATE ON credit_uses
BEGIN SELECT RAISE(ABORT, 'credit only grows: write a new row'); END;
CREATE TRIGGER credit_uses_no_delete BEFORE DELETE ON credit_uses
BEGIN SELECT RAISE(ABORT, 'credit only grows: write a new row'); END;
