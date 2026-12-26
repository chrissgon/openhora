## 2026-12-26: A refused file costs that file, not the job (#1456)

**What was wrong.** One refused path blocked the change set, and the next run started without any of the earlier work.

**Decided.**

- A run starts from exactly one stored set, whole, or from none.
- The good part of a run with refused files is the next start of the same task only when it lost nothing its own start had. Otherwise the next run starts where this one did.
- A kept set stays blocked, is checked against its own commit, and is dropped when the person or another task moved on.
- What an earlier try had and the new copy does not is named to the run and to the person, and no mode releases such a set.

**Rejected.** The first form, which put the start together from pieces of several earlier sets: two reviews found that each repair opened a new fault (a person's committed edit replaced, a request stuck, released files gone).

**Accepted limits.**

- Code moved out of a kept file into a new file whose name is refused is in neither the copy nor HEAD. The refused name on the card is the only sign.
- "What can go is kept" is true when it is shown, and can stop being true when another task of the request stores a set, or the person commits over a kept path, before the answer. The next prompt and card then name what is missing. No shipped flow runs two code tasks this way.

**Not built.** Leaving a path out with no new run, so the second "Done when" of the issue is not met.
