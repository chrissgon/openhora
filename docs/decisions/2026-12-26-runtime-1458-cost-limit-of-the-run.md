## 2026-12-26: a task's cost limit holds for the whole run (RUNTIME-1458; issue #1458)

A task with `max_cost_usd` gave each start the whole amount: a new start after a pause of the account, or after a failed attempt, could spend it again, and pauses have no bound. Now each new start gets only what is left. It makes no new start when what is left is smaller than the most one attempt spent (or than the smaller of 0.05 and a tenth of the limit), or when an attempt's spend is not known. A paused run that cannot start again fails at once, and the person is told then. A restart by the person, or an answer to a card, is a new run with a new limit, and the sentences say so.

Rejected: one start and no retry (a weak model that ends early, or a provider that fails for a minute, would stop the task with most of the money unspent); a card that shows the limit times the starts (three times the price, and pauses have no bound). The hard stop in dollars inside one start belongs in the key proxy, which is fingerprinted: not this change.

An answer that the provider cuts in the middle leaves the spend unknown, so the task ends: accepted, and followed in an issue of its own. An attempt that failed before anything could call the model counts as nothing spent and is tried again. With no figure of the adapter, the key proxy's count is priced at the highest price of the price table, the higher tier only when the attempt's prompt tokens together pass its threshold. A figure over 10,000 dollars is not a cost: it is unknown.

The limit is added up in `runtime/lab.py`, by the hook the attempts already call before each start and before the wait of a pause, so that `evals/run_attempts.py` and the test battery do not change.
