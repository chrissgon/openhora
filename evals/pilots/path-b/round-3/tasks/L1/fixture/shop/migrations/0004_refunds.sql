-- What came back, line by line, and the rule that money tables only grow (decision 0009).
CREATE TABLE refunds (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number  INTEGER NOT NULL REFERENCES orders (number),
    amount_cents  INTEGER NOT NULL CHECK (amount_cents > 0),
    staff         TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE refund_lines (
    refund_id     INTEGER NOT NULL REFERENCES refunds (id),
    sku           TEXT NOT NULL,
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    amount_cents  INTEGER NOT NULL,
    PRIMARY KEY (refund_id, sku)
);

CREATE TRIGGER payments_no_update BEFORE UPDATE ON payments
BEGIN SELECT RAISE(ABORT, 'payments only grow: write a new row'); END;
CREATE TRIGGER payments_no_delete BEFORE DELETE ON payments
BEGIN SELECT RAISE(ABORT, 'payments only grow: write a new row'); END;
CREATE TRIGGER refunds_no_update BEFORE UPDATE ON refunds
BEGIN SELECT RAISE(ABORT, 'refunds only grow: write a new row'); END;
CREATE TRIGGER refunds_no_delete BEFORE DELETE ON refunds
BEGIN SELECT RAISE(ABORT, 'refunds only grow: write a new row'); END;
