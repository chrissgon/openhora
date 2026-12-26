## 2026-12-26: A release from the task board is followed by its next steps (#1480)

**What was wrong.** `done` on a review's item resolved the review inside the board's pull, so what follows a release never ran: a brief was not routed again and a backlog made no sub-tasks. The request read `done` with the work never planned.

**Decided.**

- The pull only notes the task and the review it read. `sync` releases that review after it let the write lock go, through the same function as the platform.
- A release that runs the router (a brief) is kept for `dispatch`: the poller is stopped after 5 minutes, and a release stopped between the review and the router loses the next steps for good.
- `done` counts only for the review the item showed. Another state given to the item takes a kept release back.
- A release that runs the router is refused, review open, while the router's key is missing.
- Until then the item goes back to `waiting`, so a stop in between leaves an honest board.
- A kept or refused release is a phrase key in a cursor of the store, and the item's note says it while that review is open.
- The new sentences `BOARD_RELEASE_WAITS`, `BOARD_NOT_RELEASED` and `BOARD_CHANGED_SINCE` wait for the maintainer.

**Cost.** The board is written twice for one release. A brief released on the board waits for a `dispatch` or a `run-next`, and waits for ever where nothing runs one.

**Rejected.** Running the steps inside the pull: the router would hold the write lock.
