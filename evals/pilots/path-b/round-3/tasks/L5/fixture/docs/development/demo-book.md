# The demo book

`samples/demo-book/` belongs to nobody; the keeper is called "Demo keeper, Skepwise". We show it to visitors, the course practises with it, and we look at it before each release.

## What is in it

Three apiaries, fourteen hives, three seasons. Three hives are closed: two have died, one was sold. Three went to the heath in summer, and one of them came back. There are medicines in both winters, counts of mites with every advice, and one hive with a scale.

## How it came about

Elsbeth and Tobiah typed it in, week by week, with the program of that day, so that it looks like a book that has grown. This is why it also contains what older versions did: rows in an order that nobody would choose, and batches that a later version would have numbered differently.

**It stays as it is.** It is the only book that we have that is as crooked as the books of our keepers. If a repair changes what the commands show for it, look at whether the new answer is right, by hand, with a pencil. Do not make the book fit to the program.

## Before a release

| Command | Look at |
|---|---|
| `report 2025`, `report 2026` | the total stays, whatever else changes |
| `register --from 2025-01-01 --to 2026-12-31 --out /tmp/register.csv` | every row of `treatments.csv` has to be in it |
| `--today 2026-06-20 reminders` | is it a list that a person can work through? |
| `hive show` for one hive that has moved | where it stands now |
| `gain` for the hive with the scale, for May | compare with the honey of this time |

Work on a copy. Twice somebody has harvested honey from the demo book that nobody has ever eaten.
