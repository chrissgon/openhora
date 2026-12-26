## 2026-12-26: A release from the task board is followed by its next steps (#1480)

**What was wrong.** `done` on a review's item resolved the review inside the board's pull, so what follows a release never ran: a brief was not routed again and a backlog made no sub-tasks. The request read `done` with the work never planned.

**Decided.**

- The pull only notes the task and the review it read. `sync` releases that review after it let the write lock go, through the same function as the platform, because the release may run the router.
- Until then the item goes back to `waiting`, so a stop in between leaves an honest board.
- A refused release is kept as a phrase key in a cursor of the store, and the item's note says it while that review is open.
- The new sentence `BOARD_NOT_RELEASED` sends the person to the platform: the board takes no answer.

**Cost.** The board is written twice for one release. The poller's mirror may now run the router, when the person released a brief on the board.

**Rejected.** Running the steps inside the pull: the router would hold the write lock.
