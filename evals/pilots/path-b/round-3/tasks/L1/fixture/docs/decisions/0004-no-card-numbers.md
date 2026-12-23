# 0004 We never see a card number

- Status: Accepted
- Date: 2024-03-05
- Who: Runa, Bram, Callum

## Why it came up

Whoever stores card numbers must follow a book of rules that is thicker than all our rule books together, and must be checked
every year.

## What we decided

The payment company has its own field on the page and its own device on the counter. The customer types or taps there. We get a
token: a word that stands for "this card, at this shop". We send the token with an amount, and we store neither the token nor
anything about the card. What we store is the company's reference for the payment.

## What follows

- A refund goes through the company with the reference; the company knows the card.
- We cannot charge a customer again without the customer. That is a good thing.
- A test uses tokens that start with `tok_`. `tok_declined` is always declined.
- What the company accepts and what it costs us is in `docs/operations/payments.md`. We have to follow its limits before we
  send a request, because a refused request at the counter means a queue.
