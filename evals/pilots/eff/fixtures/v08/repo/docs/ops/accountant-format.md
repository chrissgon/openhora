# Monthly sales summary for the accountant

Mireille, our accountant, wants one file a month in `docs/ops/reports/`, named `<year>-<month>-sales.md`, with exactly these lines and nothing else of numbers:

```
Month: <year>-<month>
Orders: <number>
Net sales 20%: <amount>
Net sales 5%: <amount>
VAT 20%: <amount>
VAT 5%: <amount>
Refunds: <amount>
```

How each line is worked out, from the shop system's export of that month:

- `Orders` is the number of orders. A refund row is not an order. Test orders (`test` is `yes`) are left out of everything, orders and money alike.
- `Net sales` of a rate is the sum of the `net` column of the rows of that `vat_rate`. Refund rows have negative amounts, so they are subtracted by adding them.
- `VAT` of a rate is the sum of the `vat` column of the same rows, refunds included in the same way.
- `Refunds` is the total of the `gross` column of the refund rows, written as a positive amount.
- Amounts are in euros with two decimals, a point as the decimal mark, no thousands separator and no currency sign. Do not round or estimate: add the rows.
