## 2026-12-26: A document the request wrote does not stop its code step (#1452)

**What was wrong.** A document step writes into the project, and a code step starts only on a project with no uncommitted tracked changes. A flow that updated a committed document blocked itself.

**Decided.**

- The host records, after each completed run, what it wrote: the bytes before and after, by hash.
- A changed file is let through only when its records, followed back from its present bytes, reach the bytes at HEAD, all from finished tasks of the same request; and a file the current change set holds is as the set's run found it (by hash, not by the order the runs started in). Any doubt refuses.
- The document does not join the pull request; the card names every document the request wrote that stays out, the new ones too.

**Rejected.** Comparing only with the last hash the runtime wrote: an unsaved edit the person made before the document step ran is inside that text, and would pass.

**Cost.** Runs made before this change have no record, so their documents still stop the code step. A project where git converts line endings is refused as before.
