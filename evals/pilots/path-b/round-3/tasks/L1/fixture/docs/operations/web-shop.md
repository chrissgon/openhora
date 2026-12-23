# The web shop and the till

Both are Callum's programs. They run on other computers and send commands to the office computer over a closed line. This page is for the day
Callum is on holiday.

## How a customer orders on the web

1. The customer signs in with an e-mail address and a code that is sent to it. The web shop knows the customer number from then on.
2. The web shop calls `quote` whenever the basket changes, and shows what comes back. It never works out a price itself.
3. At the end it asks the payment company for a token and calls `checkout`.
4. With exit code 0 it shows the thank-you page and sends the confirmation (`mail order`).
5. With exit code 2 it translates the code into a sentence. A code it does not know becomes "Something went wrong, please call us", and Callum
   gets an e-mail with the code.

## How the counter orders

The same, with the staff card first. A customer without an account is asked for a name and an e-mail address, and gets a number on the spot. Every
order belongs to a number; there are no nameless sales, because a refund needs somebody to pay back.

## What Callum needs to know

- New commands and new fields, a week before they go live. New fields never hurt; new error codes need a sentence.
- What a customer must see before paying. The till shows it on the second screen.

## The switch

On Callum's page there is a switch "closed for a moment". The web shop then shows the opening hours and takes no orders. Use it before a backup is
put back, and in no other case: people come back later, but not twice.

## Sentences

The sentences for error codes are in the web shop, not here. The most used ones:

| Code | Sentence |
|---|---|
| `not_enough_stock` | Somebody was faster: we have only {left} left. |
| `card_declined` | Your bank did not accept the payment. Would you like to try another card? |
| `promo_not_valid_today` | This code is not valid today. |
| `promo_minimum` | This code needs goods for {minimum}. |
| `customer_blocked` | Please call us about your account. |
| `return_window_closed` | This order is too old to come back. Please ask at the counter. |
