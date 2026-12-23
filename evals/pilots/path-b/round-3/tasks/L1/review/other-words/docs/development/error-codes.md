# Error codes

A code is a promise: once it is printed somewhere, it keeps its name and its meaning (decision 0002). The till and the web shop make a sentence of it. A new code is told to Callum a week before it goes
live.

## Input

| Code | When |
|---|---|
| `bad_amount` | the text is not an amount, or a price is zero |
| `bad_date`, `bad_time` | not a date, not a time, or a period that ends before it starts |
| `bad_quantity` | not a number, zero, or more than 20 of one thing |
| `bad_name`, `bad_email` | a customer without a name, an address that cannot be one |
| `bad_ship` | something else than `home` or `pickup` |
| `bad_percent` | a promo code outside 1 to 50 |
| `bad_product`, `bad_delivery` | a file or a delivery that is not complete |
| `empty_order` | no items |

## Not found

| Code | When |
|---|---|
| `no_database` | the file is not there; only `init` makes one |
| `no_such_product`, `no_such_customer`, `no_such_order`, `no_such_refund`, `no_such_event`, `no_such_promo`, `no_such_staff` | as they say. `no_such_staff` also for somebody who has left |

## The rules of the shop

| Code | When | Details |
|---|---|---|
| `customer_blocked`, `customer_closed` | the customer may not do this | `customer` |
| `account_has_open_matters` | the account cannot be closed yet | `open` |
| `not_allowed` | the role does not have this right | `staff`, `right` |
| `not_enough_stock`, `not_on_sale` | the shelf says no | `sku`, `left` |
| `not_enough_seats`, `event_has_begun`, `ticket_too_late` | tickets | `sku`, `left` |
| `promo_not_valid_today`, `promo_minimum`, `promo_exists` | promo codes | `promo`, `minimum_cents` |
| `return_window_closed` | the goods are too late to come back; with `credit_until_day` they still can for credit | `days`, `credit_until_day` |
| `over_credit_limit` | the customer would have more than €250 of store credit | `limit_cents`, `balance_cents`, `added_cents` |
| `too_much_goodwill` | more than this person may give at a time | `most_cents` |
| `not_in_order`, `more_than_ordered`, `nothing_to_refund` | a refund that does not fit the order | `sku` |
| `email_taken` | another open account uses the address | |
| `delivery_known` | this supplier's note is booked already | |

## Cards

| Code | When | Details |
|---|---|---|
| `no_card` | an amount must be paid by card and there is no token | |
| `card_declined` | the company said no | |
| `card_amount_too_small`, `card_amount_too_large` | the company would refuse the amount | `smallest_cents`, `largest_cents` |
| `more_than_card_paid` | a refund to the card that is more than it paid | `left_cents` |

`more_than_card_paid` should never be seen: the refund rules prevent it. If it appears, something was forgotten.

## Making a new one

- Small letters and underscores, what is wrong and not what to do: `not_enough_stock`, not `order_less`.
- Use an existing code when the sentence for the customer would be the same.
- Add the details the sentence needs, as fields. Never make the till read `message`.
