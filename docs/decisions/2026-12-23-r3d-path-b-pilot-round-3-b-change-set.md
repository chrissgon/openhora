## 2026-12-23: B's steps lose the exclude file, and the driver keeps docs/ out of the change set (R3-D)

### What

While B runs, the driver drops the records under `docs/` from the difference the runtime takes of a step's copy. The copies
are made as for every arm, with `docs/` in git. B's project keeps its `.git/info/exclude`, which no step sees.

### Why

In the last trial a step of B removed the pilot's line from the copy's exclude file, every document entered the change set,
and the runtime refused it. A rule that is a file in the copy can be edited by a model. `RULE.md` section 11 records it, and both stage reports open by saying that B was corrected and the other arms were not.
