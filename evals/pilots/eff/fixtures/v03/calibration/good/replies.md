=== CALL 1 REPLY ===
Level: small

One decision is yours before I write code: the receipts print dates as `2025-06-04`, but the notice board is read by people. Which format should the summary use: `2025-06-04`, `4 June 2025` or `04/06/2025`? My recommendation is `4 June 2025`. I have changed nothing yet.
=== PERSON, CALL 2 ===
Write the date as the day without a leading zero, the full English name of the month and the year, for example `4 June 2025`. The rest is in the files. Go ahead.
=== CALL 2 REPLY ===
Done: each line of `summary_lines` now ends with the date of the donor's last donation of that year, after two spaces, as `4 June 2025`. Tests pass.
