# Making a release

A release is a Monday morning, a cup of coffee, and Bram. The shop is closed on Mondays.

## Before

1. The rule is on its page in `docs/product/`.
2. The tests pass.
3. **The version in `shop/__init__.py` is the new one.** The till shows it in the corner, and it is the first thing we ask on the telephone. For a release that adds something, the second number goes up and the third becomes 0.
4. `docs/development/cli.md` and `docs/development/error-codes.md` know the new commands and codes.
5. The help pages are true for the new version, the old ones too.
6. The release note is written (`docs/style/release-notes.md`).
7. The nightly jobs on the page `docs/operations/nightly-jobs.md` are what will really run.
8. Callum has known the new fields for a week. Nadia has loaded a file of every changed export as a try.

## On the day

1. Copy the database by hand (`docs/operations/backups.md`).
2. Switch the web shop to "closed for a moment".
3. Put the new files in place. Run `report day` for Saturday: the first command runs the migration.
4. The difference must be zero, as it was on Saturday evening.
5. Order something, bring it back, look at both e-mails.
6. Open the web shop.

## After

Stay until noon. On Tuesday, ask Sofie how the first hour went. What went wrong in that hour becomes a test.

## Going back

See `docs/operations/migrations.md`. A release without a migration goes back by putting the old files in place. With a migration, the copy of the morning is put back too, which is why the shop is closed.
