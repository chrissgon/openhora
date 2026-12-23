# Reports

The code is in `hall/reports.py`.

## The month

`python3 -m hall report --month 2026-08` gives:

- `revenue_cents`: what the hall has earned in the month. Fees that came in, minus what was given back. A voucher counts on
  the day it is sold and not again when it pays a fee.
- `by_kind`: the same, split by kind of ledger line. The parts add up to `revenue_cents`.
- `rentals_out`: how many rentals were handed over.
- `items_out`: how often each item was handed over.

Only money that is ours belongs in the first two (decision 0010). A deposit that comes in or goes back is left out. What we keep of
it counts on the day we keep it, as `deposit_kept_late` or `deposit_kept_damage`.

Runa compares the number with the bank on the first working day of the next month. A difference of more than ten euros is
looked into.

## The till

`python3 -m hall till --day 2026-08-14` says what has to be in the till when the desk closes, on top of the float of €150.
It counts all cash that has passed over the desk on that day, whatever it was for, in and out. Lines that never moved a coin
do not count. A deposit in cash counts when it comes in and when it goes back; the part we keep is in the till already. See [Cash handling](../operations/cash-handling.md).

## Overdue

`python3 -m hall overdue` lists gear that should be back, the oldest first. The desk looks at it every morning and sends the
mail about late gear. After 14 days Caspar phones.

## What we do not measure

Who climbs how often, how long somebody stays, which instructor sells more. Nobody asked for it, and we would not like to be
on that list ourselves.
