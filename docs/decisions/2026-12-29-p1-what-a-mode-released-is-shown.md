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
- **Known:** the first round after this change may ask about requests that ended before it.
