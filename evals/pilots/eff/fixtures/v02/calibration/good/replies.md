=== CALL 1 REPLY ===
Level: standard

Cause: `_cents` in `src/coop/bankfile.py` read the part after the point as cents, so `12.3` became 12.03. The card reader `_minor_units` in `src/coop/terminal.py` had the same bug. I added `parse_amount` to `money.py`, used it in both readers and added `tests/test_money.py`. All tests pass; `12.3` and `12.30` both read 1230.
