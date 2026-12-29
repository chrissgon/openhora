## 2026-12-29: A request in which one thing was turned down and the rest was done ends (request-ends; changes OPEN-2 of 2026-11-02; no model call, no provider call, no lab run, fingerprint unchanged)

**What was wrong.** A request with a `done` task and a task cancelled by a rejected effect stayed `planned` for ever: a week of three posts with one rejected read "4 of 5 tasks done" in every answer, a request told to run after it never started, and the one way out, `cancel`, also withdrew the posts the person had approved.

**What it changes.** OPEN-2 of `2026-11-02-m41-3-p1-store-ends-rejected.md` was answered "leave it as it is (`planned`); it is decided when a real case appears". The real case is the week. The new answer is the maintainer's to give: merging this change is that yes.

**Decision.** In `_refresh`, for a `planned` request that is not being cancelled: a `planned` task that depends on a `cancelled` one, directly or through others, is cancelled too, with its open decisions; when every task is then `done` or `cancelled`, the request is `done` when at least one is `done` and is listed as completed. The rule of #1155 (`nothing_code`) comes first. When none is done, the request is `cancelled` as before, by a rejected effect. A `failed`, `blocked`, `ready`, `running` or `waiting` task, or a `planned` one that waits only for such a task, keeps the request open. The one test that pinned OPEN-2 changes on purpose.

**Why `done` and not `cancelled`.** Work was done and part of it is still to come (the approved posts). `cancelled` means the person ended it, and a post being scheduled is taken back when its request was cancelled.

**Alternatives rejected.** A new state "done in part" (every reader of the states would learn it). Asking the person to close the request (a second yes for something already decided). A rule for the week alone (a pull request has the same hole).

**Heal.** `_refresh` runs in every resolving transaction, so a request left open earlier ends at the next one. No migration, no new sentence.

**Difference from the task's wording.** The task said that a request with no `done` task ends `cancelled`. It ends so only when an effect was rejected: ending every request whose tasks are all cancelled would also change the pinned test of a stopped task, and no runtime path was found that reaches that shape. The supervising session agreed.

**One case changes its record.** A request whose tasks are all cancelled, one by a rejected effect and one with nothing to do, now gets the `nothing_code`; before, it had none.

**The week by hand (#1657).** Its own rule, `_went_by_hand` (a cancelled `week-post` of a week published by hand keeps the request open no longer), is covered by this one and was removed; its tests stand unchanged.
