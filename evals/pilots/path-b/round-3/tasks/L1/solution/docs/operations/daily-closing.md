# Closing the day

The counter closes at six, on Thursdays at ten. Whoever closes makes the day report:

    python3 -m shop report day --date 2026-11-10

| Field | Is |
|---|---|
| `orders`, `sold_cents` | the orders of that day, counter and web shop, with tickets and shipping |
| `refunds`, `refunded_cents` | what was taken back that day, whatever day it was bought |
| `card_cents` | what went over cards that day: payments minus refunds |
| `credit_cents` | what store credit paid that day, minus what went back to it |
| `difference_cents` | sold, minus refunded, minus what came and went over **all ways of paying** |
| `owed_to_clubs` | tickets, per club |

## The difference is zero

If it is not zero, the day is not closed. In three years it was not zero four times, and every time it was the application: once a price that
was changed in the middle of an order (2024), once a refund without its shipping, twice a new way of doing something that the report did not
know about yet. So when anything is added that moves money, the report must know it on the same day.

Do not "make it right" with a fake order. Write the number on the closing sheet and call Bram.

## The other things

1. Compare `card_cents` with the total on the device plus the total of the web shop page. A difference here is usually an order just before
   midnight.
2. Put the trade-in forms of the day in Nadia's tray.
3. Water the plant. It has survived three owners.
4. Lights, back door, alarm. The code is not on this page.

## The first day of the month

Make the month's best sellers and hang them behind the counter:

    python3 -m shop report best --from 2026-10-01 --to 2026-10-31

It counts pieces, leaves tickets out, and does not take returns off. It is meant for conversation, not for ordering.
