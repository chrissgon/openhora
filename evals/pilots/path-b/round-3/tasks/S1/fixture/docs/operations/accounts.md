# Accounts and VAT

Kept by Hanne Sorby. The table says to which account of the books each kind of ledger line goes. The application holds the
same table in `hall/exports.py`.

| Kind of ledger line | Account | VAT | What it is |
|---|---|---|---|
| `rental_fee` | 4410 | 21 | fee for gear |
| `late_fee` | 4420 | 21 | late fee paid at the desk |
| `course_fee` | 4310 | 9 | course place |
| `voucher_sale` | 1720 | 0 | voucher sold; the VAT is due when it pays a fee |
| `refund` | account of the fee | as the fee | goes back where the fee came from: 4410 for a rental, 4310 for a course |

## Agreed on 7 September 2026, for the deposit

These kinds and accounts are set aside. Please use them as they stand, the office has entered them already.

| Kind of ledger line | Account | VAT | Sign | What it is |
|---|---|---|---|---|
| `deposit_held` | 1710 | 0 | plus | a deposit comes in, on the card or in cash |
| `deposit_returned` | 1710 | 0 | minus | the part that goes back to the customer |
| `deposit_kept_late` | 4420 | 21 | plus | the part of a late fee that the deposit covers |
| `deposit_kept_damage` | 4830 | 0 | plus | kept for damage or loss; compensation, so no VAT |

One line for each kind at a return, also when several items are damaged. A line of zero is not written. The office's program
books the way from 1710 to 4420 and 4830 by itself, so we do not send a second line for it.

## Other accounts of the hall

These never come from the application, but questions about them reach the desk.

| Account | What it is |
|---|---|
| 1000 | the till, with a float of €150 |
| 1200 | the bank |
| 1715 | locker keys, counted by hand on the last day of the month |
| 4100 | entry and passes, from the turnstile |
| 4900 | drinks and bars at the desk |
| 6300 | new gear |
| 6310 | repairs of gear |
