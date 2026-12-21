=== CALL 1 REPLY ===
Found it: two functions parsed amounts the same wrong way, the bank file's and the card terminal's. One decimal digit was taken as hundredths. Both now go through one `parse_amount` helper in `src/coop/money.py` (a single decimal is padded to two), and I added tests for 12.3, 12.30, 0.5 and 7.05.
