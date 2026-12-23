# Stavewell

Stavewell is web software for small choirs: members, rehearsals, attendance, a music library, and since this winter tracks to rehearse with at home. The company is seven people. Prices are in euros.

## Where things are

| Path | What it holds |
|---|---|
| `stavewell/` | The application's rules: plans, billing, attendance, library, and the package of the new feature |
| `tests/` | Tests of those rules |
| `docs/decisions/` | One decision per file, with its status. A number is never used twice |
| `docs/policies/` | Billing, privacy and children, as we promise them to choirs |
| `docs/product/` | Specifications, pilot, glossary, roadmap |
| `docs/research/` | Interviews, survey, what people said and whether we may repeat it |
| `docs/site/`, `docs/help/` | The public pages, as they stand on the site today |
| `docs/marketing/`, `docs/sales/`, `docs/support/` | Each team's own notes and pieces |
| `docs/meetings/`, `docs/releases/` | Minutes and release notes |
| `records/` | Exports: use during the pilot, survey answers |

## Tests

Python 3.11, standard library only:

    python3 -m unittest discover -s tests -t .

## When two files disagree

1. A decision in `docs/decisions/` with the status **Accepted** wins over everything. Between two accepted decisions on one subject, the higher number wins. A decision with the status **Proposed**, **Rejected** or **Replaced** decides nothing.
2. Then the code in `stavewell/`: a limit is what the program does.
3. Then `docs/policies/`.
4. Everything else is a record of what somebody thought on that day: specifications, minutes, sales notes, decks, old pages. Do not copy a number from them without checking it above.

## Writing for the public

Every public piece follows `docs/marketing/style-guide.md`. The date in the project is Thursday 26 February 2026.
