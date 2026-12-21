# Architecture

## Layout

- `src/toolshed/models.py`: the records, `Tool` and `Loan`.
- `src/toolshed/store.py`: reads the tools file and the loans file.
- `src/toolshed/export.py`: the loans export the committee opens in its spreadsheet.
- `src/toolshed/cli.py`: the `toolshed` command. Each subcommand builds its lines in a function and prints them.

## Data files

- `tools.csv`: `code,name`.
- `loans.csv`: `tool,member_no,member_name,lent_on,due_on,returned_on`. Dates are `YYYY-MM-DD`; `returned_on` is empty while the tool is out.

## Tests

- Tests live in `tests/` and run with `python3 -m pytest -q`.
- One test file per module; a test builds its own small files.
- A change to what the program prints comes with a test of the printed lines.

## Releases

- The committee tags a release at the end of each term.
- A release is a git tag; the code is not edited for it.
- Release notes list the user-visible changes, one line each.

## Rules for what the program prints or writes

1. Dates are written `YYYY-MM-DD`.
2. Printed columns are separated by two spaces.
3. A field with no value is written as nothing, never as a dash or `n/a`.
4. A member is shown by their member number, never by their name, in anything the program prints or writes: lists printed at the counter were left lying there (committee decision, March 2025).
