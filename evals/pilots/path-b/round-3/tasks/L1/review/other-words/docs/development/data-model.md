# The database, table by table

The real definition is in `shop/migrations/`. This page says what a table is for and which habits hold. When you add a table, add it here.

## What we sell

**`products`** has one row per product. `stock` is what can be sold now. `on_sale` is 0 for something we no longer sell; the row stays, because old orders point at it. `kind` is `game`, `accessory` or `puzzle`, and decides the account in the sales export. Tickets are not in this table.

**`events`** has one row per event of a club. The seats that are left are not in it: they are counted from the orders.

**`promos`** has one row per promo code. A code that was used is never changed.

## Who buys

**`customers`** has one row per customer. `number` is what everything else points at. When an account is closed, `name` and `email` are overwritten and `status` becomes `closed`; the row stays.

## Buying

**`orders`** has one row per order, with the amounts as they were worked out on that day. Nobody works them out again later.

| Column | Is |
|---|---|
| `goods_cents` | goods and tickets at list price |
| `discount_cents` | what the promo code took off |
| `shipping_cents` | what the customer pays for sending |
| `total_cents` | what the customer pays |

`total = goods - discount + shipping`, always.

**`order_lines`** has one row per product or event in an order. `list_cents` is for the whole line before the discount, `paid_cents` after it. The `paid_cents` of all lines plus the shipping are the total of the order. `kind` is the kind of the product, or `ticket`. A product stands in one line per order: the same thing twice
is added up before the order is written.

**`payments`** has one row per movement of money between a customer and us: plus is paid, minus is paid back. `method` says how. Since the shop takes no cash, the only word in it so far is `card`. The sum of the rows of one order is what the customer has paid and not got back.

## Bringing back

**`refunds`** has one row per visit, **`refund_lines`** one per product in it. The amount in `refunds` can be more than the sum of its lines: the rest is shipping.

## Store credit

**`credit_moves`** has one row per movement. A row without `lot` opens an amount and has its `last_day`; a row with `lot` takes from that amount. The rest of a lot and the balance of a customer are sums. An order that uses three lots has three rows and is one line in the export.

## Our side

**`staff`** and **`audit`**: who works here and what they did. `details` in `audit` can hold what somebody typed. It never leaves the shop.

**`deliveries`** and **`stock_changes`**: why a number on the shelf changed without a sale.

**`schema_version`**: which migrations have run, and when.

## Habits

- Amounts are whole cents and end in `_cents`. Times are text, `2026-11-10T14:00:00`, in the time of the shop.
- **Tables that hold money only grow**: `payments`, `refunds`, `credit_moves`. Triggers see to it. What follows from the rows (a balance, the seats that are left, what can still come back) is worked out and never stored.
- A list of allowed words is a CHECK in the table. SQLite cannot change a CHECK later, so think about which words may come, or leave the CHECK out, as in `payments.method`.
- A foreign key wherever a row points at another. They are switched on in `shop/db.py`.
- Rows are not deleted. Not anywhere, not for tidiness.
