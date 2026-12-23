## 2026-12-23: A line takes the router before its request is recorded (ONE-LINE-ONE-REQUEST; issue 1364)

**What was wrong.** `say` looked whether the router was free, recorded the request of the line, and only then took the router's lock. A run of another shell that began in between refused the line (`RunBusy`) with the request already there. The messaging bridge says such a line again by itself, and the person of a terminal or of an MCP client is told to: two requests for one line. An answer to the router's question was spent the same way, so the same words said again became a new request. The page was safe (`route` queues the request it is given), except when its queue was full: it said that nothing was stored, and the request was.

**What changes.** `ops_say._route_line` takes the router's lock first and holds it until the router's run ends. Refused, it leaves no request, no answer, and the question open and bound to the same sender. The page still records its request once and queues it, and now looks for room in the queue before the record. A queued line that meets the router taken keeps its place; it became a request at the end of the queue before.

**How the held lock reaches the run.** As an argument: `_route_request(ctx, request_id, held=True)`, which only `_route_line` passes. Rejected: a lock lent to the thread, because a job started in another thread or an early return could keep the loan, and who holds it could not be read in the call. Rejected: a `held` on the public `route`, which every shell can call. The cost is that a line no longer goes through `ops.route`; the three stand-ins for it in the tests became two for `_route_request` and one real held lock. Rejected too: giving the request back after a refusal, since a spent answer cannot be given back and a process can die before it does.

**What it costs.** The record is made under the lock: about 7 ms in place of 1 ms before the router's run starts, in a conversation of 500 messages. The memory of the conversation (about 0.15 s there) is read before the lock, as it was.

**When a process dies.** The system lets the lock go. Before the record nothing is left; after it, one request that waits for its route, as before.

**Known limits.**

- `say` stores the line in the conversation before the router is asked for, so a line that is refused and said again is there twice, and the router's memory shows it twice. The page's line that meets a full queue in the same moment is in the conversation too. The change belongs to `say`.
- Another process can take the last place of the page's queue between the look and the queueing. The request, or the answer, is then recorded and does not wait in the queue, and the sentence "nothing was stored" is false.
- A line the router names as an `ask` (an operation of the table) lets the router go when the router's run ends, and the `ask` takes it again. When another shell takes it in between, the first request is cancelled by code and the person is told to send the line again: a second router run. A messaging app asks "Shall I go ahead?" first. The change belongs to the `ask` and to `run_routed` (`runtime/ops_natural.py`).
- A queued `/ask` that meets the router taken is answered with the refusal and leaves the queue, as before.
- A router run that fails for another reason (no key, the day's budget) leaves its request, as before.
