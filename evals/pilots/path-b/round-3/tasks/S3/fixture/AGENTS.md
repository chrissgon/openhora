# The ticket office of the Tarsk Line

A small ferry line: two ships from Wendle Quay to the islands Tarsk and Little Orrin. This project is the program at the counter and
everything we say about tickets. Python 3.11, standard library only. There is no website code here; pages are copied from `docs/help/`.

## Where things are

- `tarsk/`: the program, `python3 -m tarsk <command>`. `docs/operations/commands.md` explains the commands.
- `config/`: numbers and texts that the program reads. `templates/`: mails, tickets, screens; the program fills in the blanks.
- `tests/`: `python3 -m unittest discover -s tests -t .` from the root. All tests pass before and after a change.
- `docs/decisions/`: what was decided and why, numbered.
- `docs/product/`: the rules in full. `docs/operations/`: how the office works.
- `docs/help/`: pages for passengers. `docs/contracts/`: the terms, contracts and their models.
- `docs/notes/`: minutes and letters, a record of a day. `docs/releases/`: what changed when.
- `data/records/`: closed months, as given to the bookkeeper.

## Which file wins

1. A contract in `docs/contracts/signed/`, for the partner who has signed it.
2. `docs/decisions/`; the higher number wins over the lower one, on the points it names.
3. `docs/product/`, then `docs/contracts/terms.md`, then `docs/operations/`.
4. `docs/help/`, templates and code follow the files above. If they say something else, they are wrong.
5. `docs/notes/` decide nothing.

## What nobody edits

Decisions, signed contracts, `docs/contracts/archive/`, notes, past release notes and `data/records/`.

## Working here

- Amounts are whole cents. Times are those of the timetable. English, euros, 24-hour clock.
- A number that passengers know stands in many places, in figures and in words. Look for it in all folders.
- A new or changed rule needs tests that use the commands.
