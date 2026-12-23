## 2026-12-23: the router pilot's texts are final after one round of tuning (R1; arms S and T2)

The texts of round 1 are final for both arms of the router pilot: the prompt of the simple router (S) and the better task text of today's router (T2). Each arm got one round, on the 24 development cases only. The blind cases were not seen.

Model `claude-haiku-5-5` through the adapter `claude-code`, on 2026-12-23. Right answers out of 48 runs (the 24 cases, run twice), as the test's supervisor reported them; the author of the texts ran no model:

| Texts | S | T2 |
|---|---|---|
| Round 0 (as merged) | 45 | 43 |
| Round 1 | 44 | 45 |

Round 1 is kept although S went from 45 to 44: a difference of one run in 48 is within chance, and it fixes a guess between entries and a wasted retry on a list id given as a source.

What round 1 changed, as general rules:

- S: "sources" holds ids of catalog entries only, never ids of the list; when more than one entry could be the one meant and only one can be right, ask.
- T2: when the request does not say what should change or what result is wanted, ask.

No further round: in the repeat of round 1 the single misses of its first run did not come back, and only one case, whose right answer is arguable, was missed every time. More tuning on 24 cases would only fit chance.
