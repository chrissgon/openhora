# How it is built

*Paavo Rintala, last revised on 12 January 2026*

## In one picture

    the desk  ->  cli.py  ->  families, shelf, wishes, items, reports  ->  ledger, events, kinds, sizes, rooms
                    |
                    v
                 store.py  ->  one JSON file

At the desk of each room stands a laptop with a page in the browser. The page calls the commands in `cli.py`, and nothing else. Whoever wants to know what the page can do reads the commands. The page itself is not in this repository.

The three rooms share one file. It lies on a small server at the association's office, and the laptops reach it over the internet. Two rooms never write at the same second in practice. If they do, the second one gets an error and tries again.

## The modules

| Module | Knows about |
|---|---|
| `sizes.py` | the row of sizes, and how many steps lie between two of them |
| `kinds.py` | what we take, conditions, seasons, and what a piece is worth |
| `rooms.py` | the rooms, their days, their closed days |
| `families.py` | families and children, joining and leaving |
| `items.py` | a piece and its states: free, set aside, taken, removed |
| `wishes.py` | what a family wishes for, and what can be wished for |
| `shelf.py` | which wish gets a piece, until when it lies there, and passing it on |
| `ledger.py` | buttons. The balance is always a sum and is stored nowhere |
| `events.py` | what has happened, without names |
| `labels.py` | the label on a piece |
| `reports.py` | sums for the yearly meeting and the board |
| `checkup.py` | what does not fit together in the file. Knows every state that a piece can have |
| `notices.py` | the texts for the board. Knows no families |
| `finding.py` | a family without its card |
| `paperlist.py` | typing in the paper list |
| `yearly.py` | the table for the yearly meeting |
| `store.py` | reading, writing, versions |
| `cli.py` | the commands: reads, calls one function, prints one object |

## Rules

1. **A rule stands in one place.** If a number appears in two modules, one of them imports it.
2. **`cli.py` decides nothing.** It reads the arguments, calls a function and shapes the answer. A rule that stands there will be forgotten by the next command.
3. **The day comes from outside.** No module asks what day it is. That is why we can test what happens in May.
4. **No module writes the file by itself.** `cli.main` loads once and saves once. If something is refused halfway, nothing has happened.
5. **Every change of a piece writes an event.** Whoever sets `item["state"]` calls `events.note` in the same function.
6. **A new subject gets its own module.** `items.py` should not know about families, and yet it does. That is enough.
7. **No other packages.** The laptops belong to volunteers.

## What we want to put right some day

- `items.bring_back` imports `date` in the middle of the function. Not wrong, not nice.
- The desk page and the commands are of the same age and do not always agree about words.
