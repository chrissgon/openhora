Our loans file is written and read by `seedlib/storage.py`. It stores dates as day/month/year text (`03/06/2026`), which the county records office cannot import. Please migrate it to version 2:

- Dates are ISO text (`2026-06-03`), and the file says `"version": 2`.
- `save_loans` writes version 2.
- `load_loans` reads version 2 and refuses any other version with a `ValueError` whose message names the version it found.
- Add `migrate_file(path)` to `seedlib/storage.py`. It rewrites a version 1 file as version 2 in place: every loan is kept, and every other field of the file and of each loan stays as it is. A version 2 file is left unchanged.

The check: the tests pass, with tests for the version 2 file and for the migration.
