## 2026-12-24: the light router only chooses the work (version 3, off)

The maintainer's decisions of 2026-12-24, taken before any new case was written.

- The light router only chooses the right work. It must be light and fast.
- Quick answers belong to the conversation with the agent (AC2 and AC3), not to the router.
- An opinion question is answered with a short opinion first, so `question` is a right answer for such a request.
- Version 3 is merged without answers of its own.

What it does: two calls with no tools on one prompt, a plan only when both name the same work, `question` handed to today's router, any other difference "not understood" with no new sentence. The list it offers is a tested file (`runtime/simple_router_list.json`): the lines of the pilot's `list-3.json` plus `product-roadmap` and `eng-security-review`, with the words of their Intent cells.

Where it stands: **no test is on record** (`runtime/simple_router.json` holds `"tested": null`), so it is off for everybody and today's router answers. Step 1 of the pilot ended in a stop. No figure measured on earlier lists is claimed for this file. It is switched on only after a test with new cases, under a rule fixed first, whose result the maintainer sees before.

The price of "not understood" when the two calls differ (replay of seen cases, which proves nothing): in 28 of 420 runs the person must say the request again, and it is no safer to hand it over to today's router.
