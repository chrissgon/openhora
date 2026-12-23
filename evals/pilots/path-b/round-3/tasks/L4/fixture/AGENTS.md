# Smallcoat

Smallcoat is a swap service for children's clothes. Families bring what a child has outgrown to one of three swap rooms, get buttons for it, and take something in the next size for buttons. It is run by a small association. The program keeps families, clothes and buttons.

## Where things are

| Path | What it holds |
|---|---|
| `smallcoat/` | The program, used at the desk of each room through commands |
| `tests/` | Its tests |
| `docs/notes/` | Raw notes: talks, meetings, messages, and the log of requirements |
| `docs/decisions/` | What is decided, one file each, with a status |
| `docs/product/`, `docs/design/`, `docs/architecture/` | How it works, how it looks and sounds, how it is built |
| `docs/how-we-plan.md`, `docs/plan/` | The rules for a plan, and the plans |
| `docs/help/` | Pages for families and for the people at the desk |
| `docs/policies/` | What we promise |
| `docs/handbook/`, `docs/books/` | How things are done in the rooms, and what happened there |
| `records/` | Exports of 2025 |

## Run and test

Python 3.11, standard library only:

    python3 -m smallcoat --data FILE room list
    python3 -m unittest discover -s tests -t .

## When two files disagree

1. A decision in `docs/decisions/` with the status **Accepted**.
2. Then the notes in `docs/notes/` that have a day in their name. The newer one wins over the older one.
3. Then `docs/notes/requirements-log.md`. It shows the state of 5 February 2026 and has not been kept up since. A requirement keeps its number for ever, whatever happens to its text.
4. Everything else.

What the program does today is right for what it does today. It decides nothing about what is still to be built.

The date in the project is Monday 23 February 2026.
