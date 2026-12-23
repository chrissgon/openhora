# Sallowcrag Hall: booking application

Sallowcrag Hall is a climbing hall in Vellmark. It sells course places and rents out gear. This repository holds the
application of the front desk and the documents of the people who work with it.

## Where things are

- `hall/`: the application, Python 3.11, standard library only. `python3 -m hall --help` lists the commands.
- `hall/templates/`: the texts of receipts and mails.
- `data/`: tables the team edits by hand; `data/records/` holds past exports for the bookkeeper (never edited).
- `tests/`: the tests.
- `docs/decisions/`: what the team decided and why, numbered. A decision is never edited after it was taken.
- `docs/product/`: the rules in force, one page for each subject.
- `docs/operations/`: how the desk, the bookkeeper and the tablet work with the application.
- `docs/help/`: what customers read. `docs/help/style.md` says how these pages are written.
- `docs/releases/`: one note for each release. `docs/notes/`: minutes and loose notes.

## Which file wins

1. `docs/decisions/`; between two decisions the higher number wins, on the points it names.
2. `docs/product/` and `docs/operations/`.
3. `docs/help/` and `docs/releases/`.
4. `docs/notes/` record what somebody said on a day. They are never a rule.

A page that no longer fits a decision is out of date and has to be corrected, not followed.

## Working here

- Tests: `python3 -m unittest discover -s tests -t .` from the root. They pass before and after every change.
- Amounts are whole cents in code. Shares of an amount go through `hall/money.py`.
- A rule stands on its product page first. The code follows the page, the help page follows the code.
- A module names the document its numbers come from.
- Before a release read `docs/operations/releasing.md`.
