## 2026-12-29: What a mode released is shown when the request ends, however it ends (P1)

The acceptance of the deliveries a mode released was opened only when the mode's own release completed the request. A request
ended by a step (done, or nothing to do) or by the person's release of the last text asked nothing, and a text had gone ahead
that nobody saw.

- **Decision:** ask the store, not the event. Each round and each `poll` opens, for every request that ended by itself (`done`,
  or `cancelled` with a `nothing_code`), one acceptance of the released deliveries that no acceptance of that request lists. A
  request the person cancelled asks nothing. A request with nothing to do takes an acceptance of kind `deliveries`, and only
  that kind. The store looks again and inserts in one transaction, so two processes open one.
- **Rejected:** opening it in each place that can end a request, since the next new place would be silent again; opening it
  inside the store's refresh, since the store would write texts for people.
- **Not done:** the question's text stays in English; the sentence that would stand on top of it has no approval yet.
- **Never early:** a request whose planner is at work, or whose card of sub-tasks is open, is not asked about: it is `done`
  and goes on. **Known:** between the release of a brief and the planner's run row there is a short moment in which a `poll`
  of another process can still ask early; the rest then comes in a second acceptance, and nothing is lost.
- **Never about the past:** the first round keeps its moment in the cursor `acceptance:since`; only a request that ends from
  then on is asked about. No migration and nothing filled in. So a text a mode released in a request that had already
  ended at the first round after the update is never listed; one released before it in a request that still goes on is listed
  when that request ends. **Known:** a request on the task board that was released
  before that moment and ended by a step after it is not asked about.
- A request whose acceptance the store refuses is listed as held, and the round goes on.
