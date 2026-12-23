# 0007 Half a cent goes up, once

- Status: Accepted
- Date: 2024-11-12
- Who: Bram, Nadia

## Why it came up

Ten per cent of €59.85 is 5.985. The till made €5.98 of it and the web shop €5.99, because two programming languages round in
two ways: one goes to the even cent, the other goes up.

## What we decided

- Half a cent goes up. Always, in both directions of money: for a discount, for a bonus, for a share of a line.
- A percentage is taken once, from the total, and rounded once. We do not round per line and add up.
- The work is done with whole numbers. `money.percent` and `money.share` are the only places that round.

## What follows

- For a discount this is in the customer's favour by at most half a cent per order. Nadia worked out that it costs us about €2 a
  year.
- When a rounded amount is spread over lines, `money.split` gives the cents that are left to the lines that lost most.
