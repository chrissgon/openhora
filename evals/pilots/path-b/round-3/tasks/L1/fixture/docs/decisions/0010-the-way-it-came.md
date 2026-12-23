# 0010 Money goes back the way it came

- Status: Accepted
- Date: 2025-06-17
- Who: Runa, Nadia, Bram

## Why it came up

A customer asked for a refund on another card than the one that had paid. The payment company calls that a payment to a stranger
and charges us for it, and it is also how stolen cards are turned into money. And we know that one day an order will be paid in
two ways at once, so we decide for that day too.

## What we decided

- A refund goes back the way the order was paid.
- **When an order was paid partly by card and partly in another way, the other way gets its money back first, and the card gets
  the rest.** Every refund to a card costs us 25 cents, the other way costs nothing, and most customers bring back a part of an
  order and not all of it.
- No way of paying ever gets back more than it put into that order.
- Tickets are the exception: they are paid by card and go back to the card (`docs/product/events.md`).

## What follows

- The application must be able to say, for each order, what each way of paying put in and got back.
- A customer may agree to something else than the way it came, if we offer it. Then the customer chooses, not we.

## Example

An order of €60 of goods, €25 paid in another way and €35 by card. The first thing that comes back cost €40: €25 goes back the
other way, €15 to the card. The rest comes back later, €20: all of it goes to the card.
