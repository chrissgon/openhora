# 0006 Exports carry customer numbers only

- Status: Accepted
- Date: 2024-10-15
- Who: Runa, Nadia

## Why it came up

Nadia takes the exports home on a laptop and loads them into the bookkeeping program, which keeps its data at another company.
The first exports had the name and the e-mail address of every customer. Nobody needed them there.

## What we decided

A file that leaves the application names a customer by number only. No name, no e-mail address.

The same goes for **text that somebody typed**: remarks, reasons, notes. Sofie once wrote "sorry about the divorce, enjoy the
game" with a refund. Such a sentence stays in the shop. An export may hold codes from a fixed list and never free text.

## What follows

- When the bookkeeper has a question about a customer, she asks with the number, and somebody at the counter looks it up.
- Every new export is checked against this decision before it goes out for the first time.
- The files of before October 2024 were destroyed. The files in `data/archive/` are from after.
