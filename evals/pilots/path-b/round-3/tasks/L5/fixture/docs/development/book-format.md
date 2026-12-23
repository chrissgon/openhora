# The files of a book

A book is a folder (decision 0001). It has `book.json` with the version of the form and the name of the keeper, and one CSV file for each kind of record: UTF-8, commas, a heading, lines that end with a line feed.

| File | Columns |
|---|---|
| `apiaries.csv` | id, name, place |
| `hives.csv` | id, name, apiary, since, closed, reason |
| `moves.csv` | hive, from, to, day |
| `queens.csv` | hive, born, marked, origin, day |
| `inspections.csv` | id, hive, day, queen_seen, brood_frames, food_kg, temper, note |
| `treatments.csv` | id, hive, product, first_day, last_day, amount, reason |
| `mites.csv` | id, hive, kind, first_day, last_day, mites, bees |
| `harvests.csv` | id, hive, day, kg, water_percent, batch |
| `feeds.csv` | id, hive, day, kind, kg |
| `weights.csv` | hive, day, kg |

## Good to know

- **The rows stand in the order in which they were typed in**, and that is not the order of the days.
- `apiary` in `hives.csv` is where the hive stands today. Where it stood before is in `moves.csv`.
- An empty field is "not known" and never zero, except where a rule says something else.
- What can be worked out is not stored: mites per day, the day with honey again, the colour, the gain. The batch is stored, because it is printed.
- Days are 2026-06-30. Numbers have a point.
- The files are written new as a whole. Whoever adds a column of their own loses it. Nobody has complained so far.

## The version of the form

2, since program version 3.0.0. It goes up when an older program could not read the book any more, and then the first number of the program goes up as well (decision 0016).

## What a repair may do with it

Read it as it is. A program that is newer must not write anything into an old book only because it was opened, and it must not "correct" records: they are what the keeper has written, or what we have printed for them.
