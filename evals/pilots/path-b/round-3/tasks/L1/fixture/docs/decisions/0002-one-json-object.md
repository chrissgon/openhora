# 0002 Every command prints one JSON object

- Status: Accepted
- Date: 2024-02-20
- Who: Callum, Bram

## Why it came up

Callum builds the till screen and the web shop as separate programs. In the first weeks the commands printed text for people,
and the till screen searched for numbers in sentences. When Bram changed "Total:" into "Together:", the till showed empty
totals for half a day.

## What we decided

Every command prints exactly one JSON object on standard output, and nothing else.

- When it worked, the exit code is 0 and the object says what happened.
- When a rule of the shop refused it, the exit code is 2 and the object has `error` (a short code that never changes) and
  `message` (a sentence for the log, which may change).
- Any other exit code is a bug. The till shows "please call Bram".

Amounts are whole cents in fields whose name ends in `_cents`. Dates are ISO text. A field that has once been printed keeps its
name and its meaning; new fields may be added at any time.

## What follows

- The till screen decides on the code, never on the message.
- Sentences for customers are made by the till screen and the web shop, not here. The e-mails are the exception.
- `docs/development/cli.md` lists each command with its answer. A change of a command changes that page in the same step.
