## 2026-12-29: an answer given before the child is reaped does not hold its task (early-answer)

**Decision.** `ops_runs.reap` records a child that ended with its task `ready` as one that never started, except when the task was written after the child was started (`updated_at` later than the time `spawn` keeps on the child). Such a task was claimed, ended, and is `ready` again because the person answered or retried. A refusal (exit 4) is recorded whatever was written.

**Why.** The record holds the task for 120 seconds. The person who answered fast waited two minutes and read "could not start", which was false.

**What the wait still protects.** A child held by a word under the claim lock, or that crashed before its claim, writes nothing on the task: it is held as before, so a waiting round cannot start it in a tight loop. A write that is not an answer (a wait opened and cleared) costs one more start at most, because the next child has a later start.

**Rejected.** A shorter wait: the protection would weaken for every child and the answer would still wait. Removing the record when an answer is saved: every door that puts a task back to `ready` would have to know it, and the record is written after the answer.
