-- What suppliers bring, and what we count twice a year. Both change the stock, so both keep a line that says why.
CREATE TABLE deliveries (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier     TEXT NOT NULL,
    note_number  TEXT NOT NULL,
    staff        TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    UNIQUE (supplier, note_number)
);

CREATE TABLE stock_changes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sku          TEXT NOT NULL REFERENCES products (sku),
    quantity     INTEGER NOT NULL CHECK (quantity <> 0),
    reason       TEXT NOT NULL CHECK (reason IN ('delivery', 'damaged', 'count')),
    delivery_id  INTEGER REFERENCES deliveries (id),
    staff        TEXT NOT NULL,
    created_at   TEXT NOT NULL
);

CREATE INDEX stock_changes_by_sku ON stock_changes (sku);
