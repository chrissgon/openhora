# What went wrong

One entry per incident, newest first. What happened, why, what we changed. No names of customers, no blame.

## 2026-08-22: a refund larger than the payment

A customer brought back three equal items one by one and got one cent more than they had paid. The third refund was refused by the payment company, and the till showed red.

**Why.** Each piece was rounded for itself. **Changed.** The amount of a line is counted from the running total (2.6.1 had repaired the sum; this was an order from before). A test brings a line back piece by piece.

## 2026-05-04: the backup was not finished

The clubs' list was mailed without the tickets of the day before.

**Why.** The database was busy with the backup, and the job gave up after five seconds. The backup had grown from six to fourteen minutes, because the second disk is slow. **Changed.** The list runs at 02:50, and 02:40 stays empty.

## 2026-01-17: free shipping for the wrong orders

Two weeks after decision 0011, the web shop still showed "free shipping" from the list price while the application asked €4.95. Nine customers called.

**Why.** The web shop had its own sum for the sentence above the basket. **Changed.** The web shop only shows what `quote` says. Bram and Callum now talk a week before a rule changes.

## 2025-11-29: a queue of forty minutes

The device lost its connection on the busiest Saturday of the year.

**Why.** The cable. **Changed.** There is a second cable in the drawer, and the first point of the list on the page about the payment company is now the cable.

## 2025-03-22: a payment that nobody could explain

A payment had been corrected in the table. The export of that week no longer matched the file that Nadia had loaded.

**Why.** There was no other way to correct it. **Changed.** Decision 0009: money tables only grow. The database refuses anything else.

## 2024-10-11: names in the books

The company that keeps Nadia's program had a break-in. Our files were there, with the names and addresses of 1,900 customers. We wrote to all of them.

**Why.** Nobody had asked whether the names were needed. **Changed.** Decision 0006. This was the worst week of the shop, and it cost nobody money. It is on this page so that we do not forget how it felt.

## 2024-06-15: the day that was typed twice

A release went wrong on a Saturday at noon. The copy of the night was put back, and the morning was typed in again from the statement.

**Why.** A migration that worked on an empty database and failed on ours. **Changed.** A release with a migration is made on a Monday, and it is tried on a copy of the real file first.
