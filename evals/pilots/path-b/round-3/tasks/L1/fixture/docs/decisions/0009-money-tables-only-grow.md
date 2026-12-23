# 0009 Tables that hold money only grow

- Status: Accepted
- Date: 2025-04-08
- Who: Bram, Nadia

## Why it came up

In March 2025 a payment was corrected directly in the table. A week later nobody could say what it had been before, and the
export that Nadia had already loaded was no longer true.

## What we decided

- In every table that holds movements of money, a row is written once and never changed or deleted. A mistake is corrected with a
  new row that turns the old one back.
- The database itself refuses changes and deletions, with triggers. Good intentions are not enough on a busy Saturday.
- **A balance is never stored.** It is the sum of its movements, worked out when somebody asks. A stored balance is a second
  truth, and one day the two are different.

## What follows

- This holds for `payments` and `refunds` now, and for every money table that will ever come.
- An export of a past period gives the same file today and next year.
- A question like "why is it this amount?" always has an answer: the list of movements.
- Working out a sum costs time. With our numbers it is not a time anybody can measure.
