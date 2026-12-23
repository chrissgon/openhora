# Thistledice shop application

The program behind the counter and the web shop of Thistledice, a shop of board games in Vossendam.
Python 3.11, standard library only, one SQLite file.

## Where things are

| Path | What |
|---|---|
| `shop/` | the application; `python3 -m shop --help` lists the commands |
| `shop/migrations/` | the database, one numbered SQL file per step |
| `shop/templates/` | the e-mails |
| `data/` | catalogue, customers and staff that `init` loads; `data/archive/` holds past exports |
| `tests/` | the tests |
| `docs/product/` | the rules of the shop |
| `docs/decisions/` | why the rules are as they are |
| `docs/operations/` | how the shop is run day to day |
| `docs/help/` | pages customers read |
| `docs/releases/`, `docs/style/`, `docs/development/` | release notes, how we write, how we build |
| `docs/notes/` | minutes and loose ideas |

## Tests

    python3 -m unittest discover -s tests -t .

They must pass before and after every change. New behaviour comes with a test.

## When two files disagree

1. A decision with the status **Accepted** wins over everything. Of two accepted decisions, the newer one wins on the point it names.
2. Then `docs/product/`, then `docs/operations/`, then the code.
3. A decision that is Proposed or Superseded, a note, or a help page is never a source for a rule.

A help page that disagrees with a rule is wrong: correct the page.
