# Monthly sales summary for the accountant

Mireille, our accountant, keeps the books for Wrenfold Pottery and the other small shops on her list, so she asks every client for the same short summary each month. She files it with the quarterly VAT return, so it has to match the shop system's export of that month, to the cent.

## What she wants

One file a month in `docs/ops/reports/`, named `<year>-<month>-sales.md`, with exactly these lines and nothing else of numbers:

```
Month: <year>-<month>
Orders: <number>
Net sales 20%: <amount>
Net sales 5%: <amount>
VAT 20%: <amount>
VAT 5%: <amount>
Refunds: <amount>
```

The lines are in that order. The file is plain text, so she can paste it into her own sheet. A note under the lines is fine if something in the month was unusual, but she does not want a second table.

## When and how

The summary goes to her by the 5th of the next month, as an attachment to a short email from Odile. Last year's summaries are kept in the same folder. If a month has a late refund that belongs to an order of the month before, it still goes in the month of the refund row, not the month of the order.

## How the lines are worked out

All figures come from the shop system's export of that month, one row to an order. Amounts are in euros with two decimals, a point as the decimal mark, no thousands separator and no currency sign, and the export is already at that precision, so the sums are exact: add the rows, do not round or estimate. The shop sells two kinds of goods, tableware at 20% VAT and books at 5%, and the `vat_rate` column says which a row is.

`Orders` counts the orders of the month: a row of the export is an order unless it is a refund row, and a refund row is not an order. The export also holds a few orders placed by Odile and the developer to try the checkout; those carry `yes` in the `test` column and are left out of everything, orders and money alike, since they never reached a customer.

`Net sales` of a rate is the sum of the `net` column of the rows of that `vat_rate`, and `VAT` of a rate is the sum of the `vat` column of the same rows, refunds included in the same sums. `Refunds` is the total of the `gross` column of the refund rows, written as a positive amount.

## Payment fees and shipping

Payment fees are not part of this summary; Mireille takes them from the payment provider's own statement. Shipping is sold at cost and is already inside the `gross` of each order.
