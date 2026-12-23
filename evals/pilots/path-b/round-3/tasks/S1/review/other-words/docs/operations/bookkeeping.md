# The monthly files for the bookkeeper

Hanne's office gets one file for each area, for the month that has ended, on the third working day. Perrin or Odile makes
them on the tablet and sends them.

```
python3 -m hall export-rentals --month 2026-08
python3 -m hall export-courses --month 2026-08
python3 -m hall export-vouchers --month 2026-08
python3 -m hall export-deposits --month 2026-10
```

The tablet saves the text as `rentals-2026-08.csv` and so on. Copies are in `data/records/`.

## The format of every export

The office reads all files with the same program. A file that differs is sent back, so every export has this form:

1. Text in UTF-8, one line for each line of the ledger, in the order of the ledger.
2. The fields are separated by a semicolon.
3. The first line is `date;reference;member;type;account;vat;amount`.
4. The date is written `31.08.2026`.
5. The amount has a comma and two decimals, no thousands separator, no currency: `1250,00`. Money that goes out has a minus.
6. `type` is the kind of ledger line, `account` and `vat` are from [Accounts](accounts.md).
7. The last line begins with `TOTAL`, has five empty fields and then the sum of the column. The sum is a check that nothing
   got lost on the way. It is not a figure anybody reads anything from.
8. A month without lines still gives a file, with the first and the last line.
9. No names, no addresses, no free text (decision 0008).

## Every line in one file, no line in two

The office adds the files up. A line of the ledger therefore belongs to exactly one export. When a new kind of line comes, we
decide first into which file it goes, and make sure that no other file takes it along.

Everything about deposits (`deposit_held`, `deposit_returned`, `deposit_kept_late`, `deposit_kept_damage`) is in the file of the
deposits and not in the file of the rentals. The first month with such a file is October 2026.

## When something is wrong

We never correct a file that has been sent. The correction is a new line in the ledger and appears in the next month. The
office writes the number of the old line next to it.
