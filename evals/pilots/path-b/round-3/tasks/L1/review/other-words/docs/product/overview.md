# The shop in rules

This folder holds the rules of Thistledice: what we promise a customer, what we ask, and how an amount is worked out. The
application follows these pages. When a rule changes, it changes here first, then in `shop/`, then on the help page.

| Page | Decides |
|---|---|
| `pricing.md` | what an order costs, step by step |
| `promo-codes.md` | percentages off, their dates and minimums |
| `shipping.md` | what sending costs, when it is free, how long it takes |
| `events.md` | tickets we sell for the clubs, and whose money that is |
| `refunds.md` | what can come back, until when, and what is paid for it |
| `trade-in.md` | used games we take from customers |
| `store-credit.md` | an amount in the account: where it comes from, its limit and its end |
| `customers.md` | accounts: active, blocked, closed |
| `emails.md` | what each e-mail must say |
| `stock.md` | what is on the shelf and what is promised |
| `second-table.md` | selling the used games we took |
| `game-evenings.md` | the open shelf, the tables, the evenings |

## The words we use

- **Goods** are games, accessories and puzzles: the things we buy and sell ourselves.
- A **ticket** is a place at an event of a club. It is not goods: we pass the money on.
- An **order** is what one customer buys at one moment. It is paid at once and completely; we do not sell on account.
- A **line** is one product in an order, with its quantity.
- A **refund** is money for things that came back. It always belongs to an order.
- A **trade-in** is a used game that a customer brings and we take. It does not belong to an order.
- The **counter** is the shop itself; the **web shop** is the site. Both use the same rules and the same prices.

## What we do not do

- No sale on account and no paying in parts.
- No different price for the counter and the web shop.
- No reservation of goods without payment. A customer who calls may ask us to keep one copy until closing time; that is a
  courtesy of the counter and the application does not know about it.
- No cash. The counter stopped taking cash in January 2025; an order is paid by card or with store credit.

## How a rule becomes part of the application

1. Runa decides, usually on the Tuesday meeting. When there was a real choice, somebody writes a decision in
   `docs/decisions/`.
2. The page in this folder says the rule as it is from then on, without the history.
3. The code follows the page. A number that is a rule (a limit, a term, a percentage) stands once in the code, as a named
   constant, and the page names the same number.
4. The help page tells the customer what they need of it, and nothing that is only for us.
5. The bookkeeper hears about everything that moves money, before it goes live.

A page of this folder has one subject, says the rule in its first paragraph, and gives an example with amounts wherever a
reader could work it out in two ways.
