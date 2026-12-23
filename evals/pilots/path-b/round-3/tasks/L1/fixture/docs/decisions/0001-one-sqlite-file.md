# 0001 One SQLite file

- Status: Accepted
- Date: 2024-02-06
- Who: Runa, Bram

## Why it came up

The old till wrote its sales in a spreadsheet, the web shop had its own database at the hosting company, and on Sunday
evenings Runa typed one into the other. We need one place for products, customers and orders.

We looked at three ways: a database server at the hosting company, a ready-made shop package, and one SQLite file on the small
computer in the office.

## What we decided

One SQLite file on the office computer. The counter and the web shop call the commands of this application, which is the only
program that opens the file.

- We have between ten and sixty orders a day. SQLite handles that a thousand times over.
- A backup is a copy of one file.
- Bram can look at it with one tool, and so can whoever comes after Bram.
- A server would need somebody who looks after a server. Nobody here wants to be that person.

## What follows

- No other program writes in the file, not even "just once". A correction is a command, and if there is no command for it, we
  write one.
- Every command is short: it opens the file, does one thing, and closes it. Nothing keeps the file open.
- The structure of the database is changed by numbered migrations only.
- If we ever have two shops, this decision is the first to be looked at again.
