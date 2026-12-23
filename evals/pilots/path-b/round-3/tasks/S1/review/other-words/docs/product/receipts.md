# Receipts

The code is in `hall/receipts.py`, the text in `hall/templates/receipt.txt`.

A receipt is made from the record of a rental or a course place. It can be printed at any time and always shows how things
stand at that moment.

## What a receipt shows

1. Name and address of the hall, number of the booking, name of the customer, first and last day.
2. The items, or the course with its evenings.
3. The fee before a voucher.
4. The voucher, with its number, as a negative amount.
5. A late fee, with the number of days.
6. What was given back after a cancellation, as a negative amount.
7. What we kept of a deposit for damage or loss.
8. One total: what the customer has paid and we have earned.
9. While the gear is out, below the total: the deposit we hold. It is not added to anything.

The total is what the customer can hand in at work or at the health fund. Therefore it holds only what the customer has
paid for good (decision 0010).

## How it looks

- 46 characters wide, because of the printer at the desk.
- Amounts with the sign in front and two decimals: `€12.50`, `-€3.00`.
- No logo, no advertising, no reference to a course.
- Lines that would show zero are left out, except the fee of course gear, because people ask about it.

## Refunds by hand

They do not appear on the receipt. The customer gets the slip of the card terminal or signs for the cash. The reason stays
in our records.
