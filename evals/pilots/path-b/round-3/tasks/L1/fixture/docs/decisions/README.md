# Decisions

One file per decision that had a real alternative. A decision has a number, a status, a date, and three parts: why it came up,
what we decided, and what follows.

| Status | Means |
|---|---|
| Proposed | somebody wrote it down; nobody agreed yet. It is not a rule. |
| Accepted | it is the rule from its date on. |
| Superseded by NNNN | it was the rule once. Read the newer one. |

An accepted decision is not rewritten. When we change our mind we write a new one, and the old one gets the new status. When a
new decision changes only one point of an older one, it says which point, and everything else of the older one stays.

| Number | Title | Status |
|---|---|---|
| 0001 | One SQLite file | Accepted |
| 0002 | Every command prints one JSON object | Accepted |
| 0003 | Money is a whole number of cents | Accepted |
| 0004 | We never see a card number | Accepted |
| 0005 | A promo code does not work on tickets | Accepted |
| 0006 | Exports carry customer numbers only | Accepted |
| 0007 | Half a cent goes up, once | Accepted |
| 0008 | Paper store credit | Superseded by 0012 |
| 0009 | Tables that hold money only grow | Accepted |
| 0010 | Money goes back the way it came | Accepted |
| 0011 | Free shipping looks at the goods after the discount | Accepted |
| 0012 | Store credit in the application | Accepted, changed on one point by 0014 |
| 0013 | A late return is possible, for store credit | Accepted |
| 0014 | A higher limit for store credit | Accepted |
| 0015 | Store credit for three years, and for tickets | Proposed |
