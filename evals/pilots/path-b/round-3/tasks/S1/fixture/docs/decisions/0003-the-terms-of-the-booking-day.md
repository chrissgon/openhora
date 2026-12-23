# 0003: The terms of the booking day stay

- **Date:** 8 April 2024
- **Decided by:** Runa Feld, Hanne Sorby

## The question

In April we raised the fee for ropes. A climber had booked a rope in March for a weekend in April. The desk asked for the
new fee, the climber showed the mail with the old one. Who is right?

## What we decided

The climber. Whoever books, books under the terms of that day. A later change of a price, a reduction, a fee or any other
condition that costs the customer something reaches only bookings made on or after the day it begins. It never reaches a
booking that already exists, not even when the gear is handed over or comes back after that day.

## What follows

- The application computes every amount once, at the booking, and writes it on the record. Nothing is looked up again
  later: not the price list, not the kind of member.
- A record made before a change has no trace of it. The code treats a missing amount as "nothing was agreed", which
  means zero, never as "compute it now".
- The one exception is a change in the customer's favour that we announce as such.
