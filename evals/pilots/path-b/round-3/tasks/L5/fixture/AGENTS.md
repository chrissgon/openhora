# Skepwise

Records for beekeepers: hives, inspections, treatments, honey. Made by four people in Dunmarrow, used by about 900 keepers.
Python 3.11, standard library only; a book is a folder with CSV files.

## Where things are

| Path | What |
|---|---|
| `skepwise/` | the program |
| `config/` | limits and medicines, read by the program; the sentences of the screens |
| `templates/` | the label for the jar |
| `samples/` | a demo book and files as customers send them |
| `tests/` | the tests |
| `docs/product/` | the rules: what the program has to do, and why |
| `docs/decisions/` | what we have decided |
| `docs/help/`, `docs/course/` | the pages that keepers read; a course for associations |
| `docs/support/` | reports of customers, our replies, how we answer |
| `docs/changelog.md`, `docs/news/` | what keepers read about each version; letters that were sent |
| `docs/development/`, `docs/style/` | how we build, how we write |
| `docs/meetings/`, `docs/research/`, `docs/leaflets/` | what was said, what we heard, what the makers of medicines say |

## Tests

    python3 -m unittest discover -s tests -t .

They pass before and after every change.

## Which file wins

1. The newest accepted decision in `docs/decisions/`.
2. The rules in `docs/product/`.
3. `config/`, the program, its tests.
4. The help pages.

A report of a customer says what somebody saw. A note of ours under a report is a first guess. Neither says what is right; the rules do. The same goes for a test that fixes something else than the rule.
