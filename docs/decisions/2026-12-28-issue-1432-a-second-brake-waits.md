## 2026-12-28: a second brake waits for the first (issue-1432; #1432)

**Decision.** A cancel or a stop takes a lock of its own, `brake-<request>.lock`, before the request's effect lock, and holds both for its whole call. A second brake of the same request waits for the first, up to `run_stop.STOP_GRACE` + 15 s, then does its own work. When the first has still not ended, the second is refused saying so, with nothing written. The refusal for an executing effect keeps its text and its wait: with the brake lock held, whoever holds the effect lock is not another brake.

**Why.** A brake that was ending a run held the effect lock, so a second one was refused as if an effect were executing. A cancel sent just after a stop was lost behind that false reason.

**Rejected.**

- Refuse at once with the true reason: the person must still send the cancel again.
- Wait longer on the effect lock: a brake that meets a real effect would wait too, and the reason would still be a guess.
- Read `stop_requested_at` to know that a brake holds the lock: the mark stays after a brake ends in `stopping`, so a later real effect would be called a brake.
- Write who holds the lock inside the lock file: a dead holder leaves stale text; a lock cannot be stale.
- Let the cancel write its stop request without the lock: it breaks the order limit L41 promises.
