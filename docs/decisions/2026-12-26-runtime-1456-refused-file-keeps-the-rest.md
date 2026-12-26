## 2026-12-26: A refused file costs that file, not the job (#1456)

**What was wrong.** One refused path blocked the change set, and the next run started without any of the earlier work.

**Decided.**

- Only the same task, run again, starts from its blocked set: the good files, for a refused path the last version that was not refused, and every released file the blocked set no longer had.
- A set with something left out is held in every mode, and the pull request names what is left out.
- A task whose blocked work another task did not take has it named as left out.
- The set stays blocked: nothing can release or send it, and the refused bytes go nowhere.
- Every path left out is named, to the run in its prompt and to the person on the next review, until it is made again.

**Rejected.** Another task starting from a blocked set, and a task with a confirmation gate doing so: their work was never told what is missing.

**Cost.** The files kept may need the one that was left out; the card says to check. Leaving a path out with no new run is not built, so the second "Done when" of the issue is not met.
