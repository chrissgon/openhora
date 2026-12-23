# What the numbers in the report mean

For Odile, for Hedda, and for whoever sits here after them.

## The report of a month

| Field | Meaning |
|---|---|
| `bookings` | bookings that were **made** in this month, whenever the trip is |
| `sold_cents` | what was paid for them |
| `cancelled_free` | cancellations by passengers in this month for which we kept nothing |
| `cancelled_late` | cancellations by passengers for which we kept a part of the fare |
| `kept_cents` | how much that was |
| `refunded_cents` | what went back, also for sailings that we cancelled ourselves |
| `stopped_by_line` | bookings that ended because we did not sail or were an hour late |

A booking that is cancelled in the month after it was made is in `bookings` of the first and in `cancelled_...` of the second month.

## The export of cancellations

One line for each cancellation, in the order of the booking numbers. The columns:

`reference, kind, cancelled_at, departure, hours_before, by, late, paid, kept, refunded`

- `kind`: passenger, resident, vehicle, group, partner
- `hours_before`: whole hours between the cancellation and the departure, rounded down
- `by`: passenger, or line if we did not sail
- `late`: yes or no, see above

There are no names in it.

## A closed month

A month is closed when Odile has printed it, on the first Thursday of the next one. From then on it says the same for ever, whatever we change afterwards (decision 0012). The files are in `data/records/`. If a file from there and a new export of the same month are different, the program is wrong.

## What Odile looks at

1. `kept_cents` compared with the year before. If it rises suddenly, somebody at the counter does not say the sentence about the time limit.
2. People who did not come. They are not in the report; she counts them from the passenger lists.
3. Every line with `late` yes and `kept` under €1.00. Those were usually mistakes.
