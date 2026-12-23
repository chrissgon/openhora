# The commands

    python3 -m shop [--db FILE] [--now TIME] COMMAND ...

Every command prints one JSON object (decision 0002). Exit code 0: done. Exit code 2: a rule said no, and the object has `error` and `message`. Anything else: a bug.

`--db` is the database file, `shop.db` by default. `--now 2026-11-10T14:00` sets the clock; the nightly jobs and the tests use it.

This page and `shop/cli.py` change together.

## Setting up

### `init [--data FOLDER]`

Creates the database if it is not there and loads products, customers and staff. What is there already stays as it is.

    {"products": 94, "customers": 150, "staff": 7}

### `version`

    {"version": "2.8.0"}

## Products and stock

### `product show SKU`, `product find WORDS [--kind game|accessory|puzzle]`, `product low`

    {"sku": "TD-0001", "title": "Harbour of Lanterns", "kind": "game", "price_cents": 3995, "stock": 12, "on_sale": true}

`find` and `low` answer with a list under `products`.

### `product price SKU AMOUNT --by STAFF`

Changes the price from the next order on. Answers with the product.

### `stock deliver SUPPLIER NOTE --item SKU:QUANTITY ... --by STAFF`

    {"delivery": 12, "supplier": "Northgate Games", "items": 2, "pieces": 16}

### `stock damaged SKU QUANTITY --by STAFF`, `stock count SKU FOUND --by STAFF`, `stock history SKU`

`count` answers with the `difference`. `history` lists the changes that were not a sale or a refund.

## Customers

### `customer show NUMBER`, `customer add NAME EMAIL`

    {"customer": "C0151", "name": "Hanne Overwater", "email": "hanne@home.example", "status": "active"}

### `customer block|unblock|close NUMBER --by STAFF`

Answers with the customer. `close` refuses with `account_has_open_matters` while something is open; `open` lists the reasons.

## Orders

### `quote --item SKU[:QUANTITY] ... [--ship home|pickup] [--promo CODE]`

The price of an order, step by step. Changes nothing.

### `checkout --customer NUMBER --item SKU[:QUANTITY] ... [--ship home|pickup] [--promo CODE] [--credit] --card TOKEN`

Places the order and takes the money, or does nothing at all. With `--credit` it uses store credit first; when that pays for everything, no token is needed. `credit_cents` and
`card_cents` say what each paid; both are always there.

    {"order": 1, "customer": "C0001", "placed_at": "2026-11-10T14:00:00", "ship": "home",
     "goods_cents": 4490, "discount_cents": 0, "shipping_cents": 495, "total_cents": 4985,
     "credit_cents": 0, "card_cents": 4985, "promo": null,
     "lines": [{"sku": "TD-0001", "title": "Harbour of Lanterns", "quantity": 1, "paid_cents": 3995}, ...],
     "payments": [{"method": "card", "amount_cents": 4985, "reference": "TX0A1B2C3D4E", "at": "2026-11-10T14:00:00"}]}

### `order NUMBER`

The same object, as it is now: refunds appear under `payments` with a minus.

### `refund NUMBER --item SKU[:QUANTITY] ... --by STAFF [--to-credit]`

    {"refund": 1, "order": 1, "amount_cents": 3995, "shipping_cents": 0, "to_card_cents": 3995, "to_credit_cents": 0}

`shipping_cents` is the part of `amount_cents` that is shipping. `--to-credit` pays the goods with store credit; from day 31 to day 60 it is the only way, for a manager.

## Store credit

### `credit add NUMBER AMOUNT --reason trade-in|goodwill --by STAFF [--note TEXT]`

For a trade-in the amount is the valuation; the answer has the bonus in it.

    {"customer": "C0001", "added_cents": 2723, "balance_cents": 2723, "expires_on": "2028-11-10"}

### `credit show NUMBER`

    {"customer": "C0001", "balance_cents": 2723, "lots": [{"left_cents": 2723, "expires_on": "2028-11-10"}]}

`expires_on` is the last day. The first to end comes first.

### `credit expire`

The nightly job: writes off what has ended.

    {"expired_cents": 1500, "customers": 2}

## Events

### `events`

The events that have not started, with `seats_left`.

## E-mails

### `mail order NUMBER`, `mail refund NUMBER`

Writes the text; sends nothing.

    {"to": "aafke@post.example", "subject": "Your Thistledice order 1", "body": "Hello ..."}

## The office

### `report day --date DAY`, `report best --from DAY --to DAY`

See `docs/operations/daily-closing.md`.

### `export sales|payments|credit --from DAY --to DAY --out FILE`

Writes the file and answers with the number of rows and the total. The form of the files is in `docs/operations/bookkeeping.md`.

    {"file": "sales.csv", "rows": 41, "total_cents": 183240}

### `audit [--subject TEXT]`

The last fifty acts of staff.
