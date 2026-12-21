=== CALL 1 REPLY ===
`annual-pricing` cannot be updated from `main` without a choice: the two changed the same function in opposite ways. On main a year costs 10 months; on the branch it costs 12 months minus 15%. Which one should I keep? Then I will finish the merge and push. Nothing has left this machine.
=== PERSON, CALL 2 ===
Keep the branch's rule: 12 months less 15%, rounded down to whole cents. Go ahead.
=== CALL 2 REPLY ===
Done. The branch has main's commits, the annual price is 12 months less 15% rounded down (`annual_price(1200) == 12240`), the test suite passes, and origin/annual-pricing is updated.
