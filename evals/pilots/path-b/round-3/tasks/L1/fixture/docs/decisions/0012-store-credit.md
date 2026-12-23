# 0012 Store credit in the application

- Status: Accepted, changed on one point by 0014
- Date: 2026-10-06
- Who: Runa, Nadia, Sofie, Bram

## Why it came up

The paper cards (0008) are gone, and people still ask for them: for used games, and instead of a refund. This time the
application keeps the amounts, so nothing can be copied or lost.

## What we decided

**What it is.** Store credit is an amount in euros that belongs to one customer number and can be spent on goods and shipping, at
the counter and in the web shop. It cannot be given to another customer.

**Where it comes from.** From a trade-in, from a refund when the customer chooses it, or as a gesture of goodwill. We do not sell
it: selling credit is selling gift cards, and those have rules of their own that we do not want.

**How much.** At most 200 euros per customer at any moment. When something new would bring a customer over the limit, it is refused
as a whole, not cut to what still fits: the clerk then offers a bank transfer or a smaller amount. **A refund is never refused
because of the limit**, for it is the customer's own money.

**How long.** 24 months from the day it was given. The last day it can be used is the same day of the month 24 months later: credit
of 10 November 2026 can be used until 10 November 2028, that day included. Every amount has its own end; new credit does not make
old credit last longer.

**What is used first.** The credit that ends first.

**How it is spent.** The customer says yes or no at the till. With a yes, the order takes as much credit as it can, and the card
pays the rest. We do not ask for an amount: it makes the queue longer.

**What it is not.** It is never paid out, not in cash, not to a card, not to a bank account.

**When it ends.** From the day after the last day it no longer counts, whether or not some program has looked at it since. A
program writes the loss in the books once a night.

## What follows

- The limit, the term and the order of use are in the code as named constants, and on a page in `docs/product/`.
- Credit that comes back with a refund is new credit, with a new term of 24 months. We do not look up which old credit paid for it.
- Nadia needs an export: store credit is a debt of the shop, and she has to know it to the cent.
