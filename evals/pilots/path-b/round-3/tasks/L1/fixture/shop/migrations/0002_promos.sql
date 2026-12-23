-- Promo codes, and the code an order used.
CREATE TABLE promos (
    code         TEXT PRIMARY KEY,
    percent      INTEGER NOT NULL CHECK (percent BETWEEN 1 AND 50),
    valid_from   TEXT NOT NULL,
    valid_until  TEXT NOT NULL,
    minimum_cents INTEGER NOT NULL DEFAULT 0
);

ALTER TABLE orders ADD COLUMN promo TEXT REFERENCES promos (code);

INSERT INTO promos VALUES ('HARVEST10', 10, '2026-09-01', '2026-11-30', 0);
INSERT INTO promos VALUES ('WINTER15', 15, '2026-12-01', '2027-01-31', 5000);
INSERT INTO promos VALUES ('CLUBNIGHT5', 5, '2026-01-01', '2027-12-31', 0);
