## 2026-12-23: A line the router names as an ask is answered inside the router's lock (ASK-AFTER-ROUTER; issue 1370)

**What was wrong.** The router's run ended and let its lock go, the request was cancelled by code, and `ask` took the lock again. Another shell could take it in between. The person was then told to send the line again: a second router run for one line, and a line of the page's queue left the queue unanswered.

**What changes.** The caller of the router's run owns the lock. When the router named `ask`, the lock stays held through the cancel and the answer; for every other outcome it is let go right after the run, as before. This covers a line (`_say_route`), a queued line, and a request that waited in the queue (`_drain_route`).

**How the held lock reaches the `ask`.** As an argument, `held=True`, from `_run_named` to `ops_natural._ask`, which then calls `ops_ask.ask_held`. That function is not exposed by the layer. The public `ask` has no such argument and always takes the lock, so no caller can claim a lock it does not hold. Rejected: taking the lock again with a longer wait, because another run can last minutes; and a lock lent to the thread, for the reasons of issue 1364.

**A queued `/ask`.** When it met the router taken it was answered with the refusal and left the queue. It now keeps its place, for the drain only: each drain tries it once and ends, and the lines behind it wait their turn.

**What it costs.** Another shell waits, or is refused, for the time of the answer as well. It would have waited for the `ask` anyway.

**When a process dies.** The system lets the lock go. The records it leaves are the ones it left before: the request that waits for its route, or a cancelled request and a question that the next run ends.

**Known limits.**

- `file-ask`, `mail-ask` and `research` take the lock again in the same way when the router names them from the terminal or the page. They are left for an issue of their own.
- On a messaging app the question "Shall I go ahead?" comes first, and the lock is free while it waits. A yes that meets the router taken is answered with "send it again".
