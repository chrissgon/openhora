# Stock

The application knows one number per product: how many copies can be sold now. It goes down when an order is placed and up when
something comes back or a delivery arrives.

- An order takes everything it needs or nothing: if one line is not available, the whole order is refused, and the customer
  sees which line it was and how many are left.
- The counter and the web shop share the number. There is no part of the stock that is only for one of them.
- A copy that is damaged is booked out by hand by a clerk. It leaves the number when it leaves the shelf, not when somebody
  notices the damage.
- We never sell what we do not have. "Expected next week" is a sentence on the product page, not a stock.

## Low stock

A product with three copies or fewer is on the list that `product low` prints. Joost looks at it on Monday morning and orders
what sells. A game that is out of print is retired: it disappears from the search, and old orders keep it.

## Counting

Twice a year, in the first week of February and of August, we count everything. The difference is booked with the reason
"count". In August 2026 it was four copies on 1,460, all of them pocket games.

## Used games

The *second table* is not in the application. Used games have a sticker with a price and are sold as one product, "second table",
at the counter. That will change one day; it is on the list and has been for two years.
