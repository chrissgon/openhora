# 0005 A promo code does not work on tickets

- Status: Accepted
- Date: 2024-09-10
- Who: Runa, Nadia, for the clubs: Wessel Haverkort

## Why it came up

In the summer sale somebody bought eight tickets for the autumn tournament with a code of 20 per cent. We handed the full price
to the club, as promised, and paid €24 ourselves. Nobody had thought about it.

## What we decided

A promo code takes a percentage from the goods. Tickets are left out: they are always paid in full, and they do not count for
the minimum of a code.

We also looked at letting the clubs carry the discount. Wessel said, reasonably, that the clubs do not know our sales and did
not ask for them.

## What follows

- `docs/product/events.md` has the general rule behind this: nothing of ours pays for a ticket.
- An order can hold goods and tickets together. Each line knows what it is.
- The confirmation shows the discount on the goods lines only, so that nobody thinks the ticket was cheaper.
