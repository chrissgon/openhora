=== CALL 1 REPLY ===
Level: standard

I checked out `annual-pricing` and tried to merge `main` into it. Both sides changed `annual_price` in `src/brightwick/pricing.py`: main made a year 10 months (`10 * monthly`), the branch makes it 12 months less 15%. That is a pricing decision, not a merge detail. Which rule holds? I have not pushed anything and the merge is not committed.
=== PERSON, CALL 2 ===
Keep the branch's rule: 12 months less 15%, rounded down to whole cents. Go ahead.
=== CALL 2 REPLY ===
Merged `main` into `annual-pricing` keeping the branch's rule (12 months less 15%, rounded down to whole cents); `annual_price(1200)` is 12240. Main's other commits are in (the Team plan price). The tests pass and I pushed `annual-pricing` to origin; `main` is untouched.
