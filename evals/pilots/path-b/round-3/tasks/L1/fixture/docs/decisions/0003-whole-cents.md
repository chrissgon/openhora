# 0003 Money is a whole number of cents

- Status: Accepted
- Date: 2024-02-20
- Who: Bram, Nadia

## Why it came up

The first version of the day report was one cent off on eleven days out of thirty. Prices were kept as decimal fractions, and a
sum of fractions is not always the fraction of the sum.

## What we decided

Every amount in the database, in the code and in the answers is a whole number of cents. The names of columns and fields end in
`_cents`. There are exactly three places where an amount has another form, and all three are functions of `shop/money.py`:

- reading what a person typed (`12.50` or `12,50`);
- writing for a person (`€12.50`);
- writing for the bookkeeping program (`12,50`).

## What follows

- A division or a percentage gives a fraction, so it goes through `shop/money.py`, which rounds. See decision 0007 for how.
- When an amount is divided over several lines, the parts must add up to the whole. `money.split` does that.
- No amount is ever kept with its currency. We have one currency. If that changes, much else will have changed too.
