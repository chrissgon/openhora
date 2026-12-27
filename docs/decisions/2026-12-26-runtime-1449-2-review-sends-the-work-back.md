## 2026-12-26: a review that asks for changes sends the work back once (runtime-1449-2; issue #1449, step 2)

**Decision.** The work goes back once to be repaired and the same review task runs again. The maintainer decided on 2026-12-26 that the first round may start by itself, after one real run of the repair passed, and approved the five sentences for people. It starts by itself only where the agent's mode would have released the review had it approved, the approved plan said the round, no run of the review changed code, the card does not wait for the person anyway (an open question, work of an earlier try left out, a mandatory milestone) and a blocking or high finding names a line of the change; otherwise the person may send it back. A send-back releases, approves, sends and publishes nothing, and the pull request keeps the approval of its exact content. `contracts/runtime.md` states the rules.

**Money and time.** No new limit and none raised: the repair takes the limits of the step it repairs, the second review keeps its own, and both count in the agent's day caps.

**Accepted.** `plan_sha256` covers the tasks and not `repair_rounds`: the key only allows what the plan's sentence says, and the round releases nothing. A true finding with no line, or in a file the request did not touch, waits for the person; a false finding that names a line still starts a round.

**Rejected.** By itself without proof or consent (a reviewer nobody measured would change good code); always the person (it stops the work for the answer the person nearly always gives); a round count in a column or a flow key (a migration and new plan hashes; the repair's key already counts); new tasks for the second review (every task that waits on the first would be rewired); opening the same decision again after a failed repair (a phone that already had that card would not show it again).

**Left for a second change.** The phone and the page show no button to send back; `release --send-back` does it.
