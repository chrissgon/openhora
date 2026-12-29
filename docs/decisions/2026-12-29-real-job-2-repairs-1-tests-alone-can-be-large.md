## 2026-12-29: a large job of tests alone gets its size, its pull request and the choice of a review (REAL-JOB-2-REPAIRS-1)

A person asked for end-to-end tests of a page, run in CI with the others. The router chose the skill `eng-integration-tests`, as its list tells it to ("not tests alone" stands on the line of `flow-code-change`). The plan was one task with "Not planned: Run them in CI", no size, no review and no pull request, and `plan-level` refused because a plan of one skill has no size.

**Decision.** The model that reads the request decides, and code only follows its closed words. When the router names one of four skills that change code or tests alone, the two calls that already read the size of a change read it here too. A large size, or a standard one while the router says that a part is left, makes it the route of the flow that does that work to its pull request. The four and their flows are data, `runtime/large_flows.json`: `eng-implement`, `eng-unit-tests` and `eng-integration-tests` go to `code-change`, `eng-refactor` to `improve-code`.

**Small stays simple.** A small size, one that nobody could read, and a standard one that leaves nothing keep the plan of today, with the same hash. In the recorded test of 2026-12-25 the requests that got one of these skills (two for tests alone, one clean-up, two for a colour) left no part in any of the 25 pairs that agreed on one.

**The part that is left stays on the card.** "Not planned: ..." is said, and the part is in `unrouted`, also when the flow will do it (the run in CI above). A flow cannot do every part, an announcement for example, and code cannot tell one from the other: a line too many is better than a part lost in silence.

**Cost.** Two calls more for these routes, inside the four a run may make; none for any other.

**Rejected.** Another line of the router's list or another sentence of its prompt: it ends the record of the test, so every model would be supervised until a new paid test. Words such as "test" looked for by code in the request: a request is read by the model. A new flow for tests: the router would list it as one that waits for a test.

**Not done.** Documents alone (`eng-docs`) still plan one task at any size: the text of the one large job starts from tests that fail, which does not fit them, and nothing was tried there. The CI pipeline alone (`ops-ci-pipeline`) plans nothing, large or small: that skill has no runtime manifest, so the answer is that it cannot be done yet, as before.

**Known limit.** The size is a model's reading, made without the project's files, and its first row leaves tests out of the count: a large job of tests may be read as small, and then stays one task. No model was called for this change.
