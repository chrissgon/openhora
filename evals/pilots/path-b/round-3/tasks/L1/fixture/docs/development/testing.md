# Testing

    python3 -m unittest discover -s tests -t .

It takes less than a second. Run it before a change, so that you know it was green, and after it.

## How a test looks

- `tests/helper.py` has `ShopTest`: a database in memory, six products, four customers, four members of staff, and the clock at 10 November 2026, two in the afternoon. Most tests start there.
- `self.buy("TD-G1", "EV-HEX")` places an order and gives the answer.
- `self.refused("code", call, ...)` checks that a rule says no, and with which code.
- A test of a rule is named after the rule: `test_the_window_is_30_days`.
- A test moves the clock with `clock.fix("2026-12-10")`. A test that waits is wrong.

## What we test

- **Both sides of every limit.** The last day and the day after. The amount that just fits and one cent more. Nearly every mistake we had was at an edge.
- **That nothing happened** when a rule said no: the stock, the orders, the money are as before.
- **That things add up**: the parts of a line, the lines of an order, the ways of paying, the day.
- The commands from the outside, in `tests/test_cli.py`, one road through each. The till sees only those.

## What we do not test

- The text of a message. It may change.
- SQL, module by module. A test asks for the behaviour.
- The payment company. `shop/payments.py` stands in its place, with its limits.

## A database that already exists

An empty database is the easiest customer. When a change has a migration, try it on a database that was made before it, with orders and refunds in it. The way we do it: stop the clock, build the old state with the old
SQL files, then open it with the new code.

## Data in a test

Invent people. Do not copy a customer from the real shop, not even "just the first name". The names in `data/customers.csv` are invented too: that file is for trying things out.
