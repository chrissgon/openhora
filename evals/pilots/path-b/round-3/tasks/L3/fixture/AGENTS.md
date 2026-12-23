# Hollowmere Tool Library

People of Hollowmere borrow tools here instead of buying them. This repository has the application of the library and everything we write about it.
Python 3.11, standard library only; the state is one JSON file.

## Where things are

| Path | What |
|---|---|
| `toollib/` | the application: desk commands, and the interface for the neighbourhood platform |
| `config/library.json` | the numbers of our rules, read by the application |
| `templates/` | receipts, messages and signs, filled in by the application |
| `data/` | tools and members to start with; `data/archive/` holds past years |
| `tests/` | the tests |
| `docs/policy/` | our rules |
| `docs/legal/` | the membership agreement and the contracts with others |
| `docs/help/`, `docs/desk/`, `docs/cards/` | what members read, what volunteers read, the cards on the tools |
| `docs/api/` | reference of the interface |
| `docs/decisions/`, `docs/minutes/`, `docs/reports/`, `docs/releases/`, `docs/letters/` | what was decided, said, counted, released and sent |
| `docs/development/`, `docs/style/` | how we build and write |

## Tests

    python3 -m unittest discover -s tests -t .

They pass before and after every change. A changed rule has a test.

## Which file wins

1. A signed contract with somebody else in `docs/legal/`. We cannot change it alone.
2. The newest decision with the status Accepted in `docs/decisions/`.
3. `docs/policy/`, then `config/` and the code. Everything else follows these.

Minutes are what was said, not what was decided.

**History is not rewritten:** decisions (only their Status line changes), minutes, reports, past release notes, letters that were sent, `data/archive/`.
