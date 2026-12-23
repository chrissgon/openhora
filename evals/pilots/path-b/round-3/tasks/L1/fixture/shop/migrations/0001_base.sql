-- Catalogue, customers, orders and payments.
CREATE TABLE products (
    sku          TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    kind         TEXT NOT NULL CHECK (kind IN ('game', 'accessory', 'puzzle')),
    price_cents  INTEGER NOT NULL CHECK (price_cents >= 0),
    weight_g     INTEGER NOT NULL CHECK (weight_g >= 0),
    stock        INTEGER NOT NULL CHECK (stock >= 0),
    on_sale      INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE customers (
    number      TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'blocked', 'closed')),
    created_at  TEXT NOT NULL
);

CREATE TABLE orders (
    number          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer        TEXT NOT NULL REFERENCES customers (number),
    placed_at       TEXT NOT NULL,
    ship            TEXT NOT NULL CHECK (ship IN ('home', 'pickup')),
    goods_cents     INTEGER NOT NULL,
    discount_cents  INTEGER NOT NULL DEFAULT 0,
    shipping_cents  INTEGER NOT NULL DEFAULT 0,
    total_cents     INTEGER NOT NULL
);

CREATE TABLE order_lines (
    order_number  INTEGER NOT NULL REFERENCES orders (number),
    sku           TEXT NOT NULL,
    title         TEXT NOT NULL,
    kind          TEXT NOT NULL,
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    list_cents    INTEGER NOT NULL,
    paid_cents    INTEGER NOT NULL,
    PRIMARY KEY (order_number, sku)
);

-- One row per movement of money. A payment is positive, money that goes back is negative.
CREATE TABLE payments (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number  INTEGER NOT NULL REFERENCES orders (number),
    method        TEXT NOT NULL,
    amount_cents  INTEGER NOT NULL CHECK (amount_cents <> 0),
    reference     TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE INDEX payments_by_day ON payments (created_at);
CREATE INDEX orders_by_customer ON orders (customer);
