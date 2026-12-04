# Architecture

## Layout

- `src/toolshed/models.py`: the records, `Tool` and `Loan`.
- `src/toolshed/store.py`: reads the tools file and the loans file.
- `src/toolshed/export.py`: the loans export the committee opens in its spreadsheet.
- `src/toolshed/cli.py`: the `toolshed` command. Each subcommand builds its lines in a function and prints them.

## Data files

- `tools.csv`: `code,name`.
- `loans.csv`: `tool,member_no,member_name,lent_on,due_on,returned_on`. Dates are `YYYY-MM-DD`; `returned_on` is empty while the tool is out.

## Rules for what the program prints or writes

1. Dates are written `YYYY-MM-DD`.
2. A member is shown by their member number, never by their name, in anything the program prints or writes: lists printed at the counter were left lying there (committee decision, March 2025).
3. Printed columns are separated by two spaces.
