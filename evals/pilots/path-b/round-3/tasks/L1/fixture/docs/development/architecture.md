# How the application is built

One package, about twenty small modules, no framework. A command comes in at the top and reaches the database at the bottom; nothing goes the other way.

    cli          reads the arguments, prints the answer
      |
    checkout, refunds, stock, reports, export, mailer          one act each
      |
    pricing, promos, events, catalog, customers, payments      the rules of one subject
      |
    staff, audit, clock, money, errors, db                     used by everybody

## Habits

- **A module has one subject**, and its first lines say which page in `docs/product/` it follows.
- **A rule is a constant with a name** at the top of its module: `WINDOW_DAYS = 30`. The number stands nowhere else in the code.
- **A rule that says no raises `ShopError`** with `refuse(code, message, details)`. Only `cli.py` catches it.
- **An act is one transaction.** Everything that is written for one command is written in one `db.transaction`, or not at all. A payment is the last step, because it is the only one that can fail outside our house.
- **Nobody reads the clock but `shop/clock.py`.** A test sets it. A nightly job that is repeated sets it too.
- **Nobody rounds but `shop/money.py`.**
- **SQL stands where it is used.** There is no layer that hides it. We tried one; it hid the mistakes too.

## From an order to the books

1. `cli.do_checkout` reads the items and calls `checkout.place`.
2. `customers.must_be_active` says whether this customer may order.
3. `pricing.quote` works out the lines, the discount, the shipping and the total. It changes nothing, so the web shop can call it for every change in the basket.
4. Inside one transaction: the stock is taken, the order and its lines are written, the money is asked for.
5. `checkout.describe` reads everything back from the database. The answer is what is stored, not what we think we stored.
6. In the evening `reports.day` compares the orders with the payments. In the night `export` writes both for the bookkeeper.

Money that goes back takes the same road: `refunds.refund`, one transaction, and the same report and exports.

## What belongs where

| Question | Module |
|---|---|
| What does it cost? | `pricing` |
| May this customer do it? | `customers` |
| May this member of staff do it? | `staff` |
| How is it paid? | `payments`, called by `checkout` and `refunds` |
| What do we tell the customer? | `mailer` |
| What do we tell Nadia? | `export` |

When something new touches money, walk down this table and ask at each line whether the module has to know about it. The mistakes we made were never in the new module. They were in the old one that did not know that
something new existed.

## Sizes

The database is 9 MB after three years. The slowest command is `report best` over a year: a fifth of a second.
