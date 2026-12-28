## 2026-12-28: the code step covers the whole specification, not only the listed tests (runtime-1589-1; issue #1589)

In a measured run of `build-feature`, the tests step wrote part of the tests and the code step then wrote part of the feature. Its text asked for "the smallest change that makes the tests pass", so it was right to stop there.

**Decision.** In `flows/build-feature.json` the step `implement` (its text, and its text at `standard`) also meets every acceptance criterion of the specification, writes a failing test first for one that has none, and names each criterion it leaves. In `flows/fix-bug.json` the same step corrects every case the plan's cause gives as wrong, and names each one it leaves. The texts at `small` do not change: they have no specification and no plan. `flows/improve-code.json` does not change: its code step is not measured by a list of tests that an earlier step wrote.

**Rejected.** Changing `eng-implement`: its "smallest change that passes the check" is right for a task with one check, and a change there asks for new lab tests of the skill.

**Cost.** The step may do more work in one run. The hash of the two flows changes, so an active routine on one of them stops until the person approves it again; a plan already open keeps its stored text.
