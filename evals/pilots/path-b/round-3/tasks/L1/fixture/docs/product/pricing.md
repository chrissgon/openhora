# What an order costs

The price of an order is worked out in this order, and never in another:

1. **Goods at list price.** The price of the product at the moment of the order, times the quantity.
2. **The promo code.** At most one per order. Its percentage is taken from all goods together and rounded once.
3. **Tickets.** At full price: no code works on them (decision 0005).
4. **Shipping.** Decided by what the goods cost after the discount (`shipping.md`).

The total is the goods, minus the discount, plus the tickets, plus the shipping. It includes the value added tax: a
customer sees one price.

## Paying comes after the price

How a customer pays never changes what an order costs. The total is fixed before anyone asks for a card. So a way of paying
is not a discount: it does not bring an order under the limit for free shipping, does not make a promo code fall below its
minimum, and does not change what a line cost when it comes back later.

We wrote this down after the paper gift cards of 2023. The till took the gift card off before it looked at shipping, and a
customer with a gift card of 20 euros paid shipping that everybody else got for free.

## Rounding

- Amounts are whole cents everywhere (decision 0003).
- A percentage is rounded once, on the total it is taken from, and half a cent goes up (decision 0007). This holds for
  every percentage in the shop, whether it is taken off or added.
- The discount is then spread over the goods lines, so that the lines add up to the total exactly. This matters when one
  line comes back.

## Example

A customer orders one *Hex and Harbour* for €49.95, two packs of standard card sleeves for €4.95 each, and a ticket for the
tournament of €15.00, sent home, with the code HARVEST10.

| Step | Amount |
|---|---|
| Goods: 49.95 + 9.90 | €59.85 |
| HARVEST10, 10 per cent: 5.985, rounded half up | −€5.99 |
| Ticket | €15.00 |
| Shipping: goods after the discount are €53.86, under €75 | €4.95 |
| **Total** | **€73.81** |

The discount of €5.99 is spread as €5.00 on the game and €0.99 on the sleeves. If the game comes back, the customer gets
€44.95 for it.

## Prices that change

A price can be changed by a clerk or a manager. The new price counts for the next order. An order keeps the prices it was
placed at, forever: a refund looks at the order and not at the shelf.

We do not match prices of other shops, and we do not pay back a difference when something becomes cheaper later.
