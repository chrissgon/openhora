# 0008: Yearly payment

- **Status:** Accepted
- **Date:** 2 December 2025
- **Decided by:** Hollis Wren, after asking Signe Aldous

## Decision

A choir pays by the month or by the year. Whoever pays by the year pays **ten months and gets twelve**. This holds for the three plans and for anything that we ever sell beside them.

A yearly payment can be taken back in full within 30 days. After that it runs to its end. It is not prolonged silently: we write 30 days before, and if nobody answers, the choir goes on by the month.

## Why

Choirs collect their members' fees once a year, mostly in September. One invoice is less work for a treasurer than twelve. For us it is less work too, and the money arrives at the time when we have the most to do.

Two months is a round number that a person can check without a calculator.

## What it changes

- `stavewell/billing.py` works out the yearly amount from the monthly one. Nobody types yearly prices by hand.
- Someone who changes to a larger plan in the middle of a paid year gets the months that have not begun credited. A month that has begun counts as used. The new year starts on the day of the change.
- Going down to a smaller plan happens at the end of the paid year.

## What we looked at and left

- **Prolonging by itself.** Common, and hated. A treasurer who changes in June finds an invoice in September that nobody asked for.
- **Two years in advance.** Choirs do not know if they will exist in two years. Neither do we.
