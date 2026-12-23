# Vouchers

The code is in `hall/vouchers.py`.

- A gift voucher is worth from €10 to €250. The buyer chooses the amount.
- It is valid until 31 December of the third year after the year it was sold.
- It pays the fee of gear rentals, in one go or in parts. What is left stays on the voucher.
- It does not pay for courses or for the entry.
- It is never paid out and never serves as security (decision 0006).

## At the booking

The desk types the number of the voucher with the rental. The voucher pays first, the customer pays the rest by card or in
cash. If the rental costs nothing, the voucher is not touched.

## When a rental is cancelled

The customer gets the same share back on the voucher as on the money: everything until 24 hours before the first day, half
after that. A voucher that has ended in the meantime is not extended.

## In the books

A voucher counts as income on the day it is sold. When it pays a fee later, the ledger has a line with the method
`voucher`. The month report leaves these lines out, otherwise the same money would count twice. The export of the rentals
shows them, because the VAT is due then.

## Lost vouchers

The number is what counts. If the buyer still has the receipt, the desk finds the number and prints the voucher again.
Without the number and without the receipt we cannot help.
