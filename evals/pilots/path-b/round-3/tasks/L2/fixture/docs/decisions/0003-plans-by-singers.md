# 0003: Plans go by the number of singers

- **Status:** Accepted
- **Date:** 21 March 2023
- **Decided by:** Hollis Wren

## Decision

There are three plans, **Small**, **Chamber** and **Full**. What separates them is how many active singers a choir has: up to 20, up to 45, up to 90. Members on leave are kept in the list and do not count.

## Why

A choir knows how many people sing in it. It does not know how many "seats" it has, nor how many gigabytes. A limit that a person can check by looking round the room needs no help page.

We chose 20 and 45 after looking at the first 60 choirs that wrote to us. There are two humps, one at 14 to 18 singers and one at 30 to 40, and a long tail. The two limits stand in the gaps between the humps, so few choirs live close to an edge.

## What it changes

- `stavewell/plans.py` holds the three limits, and only that file.
- When a choir adds the singer that takes it over the limit, the program explains which plan fits and what it costs, and lets the leader decide. It never moves a choir to another plan alone.
- A choir that shrinks can move down at the next payment.

## What we looked at and left

- **By features.** Every feature costs an argument about which plan it belongs to. We may still do it for things that cost us a lot to run, but it is not what a plan *is*.
- **A price per singer.** Fair on paper. In real life the treasurer sees a different invoice each month and writes to Bettina.
