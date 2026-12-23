# How we write a release note

Each release has one note, `docs/releases/VERSION.md`, for the people who work here. It is read on a Monday, standing, in three minutes.

## What is in it

1. The version and the date on which it goes live.
2. **For the customer:** what they will notice.
3. **At the counter:** what is different at the till, with the commands or the buttons.
4. **In the office:** what changes in the books, the exports, the nightly jobs.
5. **Before you start:** what must be done first. A release with a migration names its number and says that a copy of the database is made first (`docs/operations/backups.md`).
6. What we did not do, if people expect it.

A part without content says "Nothing", so that nobody wonders whether it was forgotten.

## How

- A sentence per change. No names of modules or functions.
- Limits and terms with their numbers, the same as in `docs/product/`.
- No "various improvements".
- A mistake we repaired is described as what went wrong for whom, without blame.

## The version

Three numbers: `2.7.0`.

- The first changes when Callum's programs must change with us.
- The second changes when there is something new.
- The third changes when we only repaired something.

The file is named after the first two when the third is 0: `2.7.md`; otherwise after all three: `2.6.1.md`.
