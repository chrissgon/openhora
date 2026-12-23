## 2026-12-23: a project setting can hand a request to the simple router (SR-3; nothing is switched on)

**Decision.** `runtime.json` has the key `router`, `skill` (the default) or `simple`. With `simple`, `simple_router.chosen` decides, and on a yes `runtime/ops_simple_route.py` answers in place of the router skill: one call with no tools, a second when the answer is refused, the same route lines afterwards. With the shipped record (`"tested": null`) the answer is always no, so every project keeps today's router.

**What a run of it is.** `supervised`, never `proven`, no band, no use recorded. The row keeps the skill `core-orchestrator`, with version `simple-1` and the router's hash. A second refusal ends as an unrecognised route: there is no silent second run on today's router, which would spend twice and hide the miss.

**Accepted loss.** In a flow, every task's copy receives the sources the simple router chose, also those that do not need them.

**Rejected.** Changing `runtime/simple_router.py` or its pair file: the test on record is of their exact bytes.
