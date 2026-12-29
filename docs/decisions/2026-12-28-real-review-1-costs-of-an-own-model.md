## 2026-12-28: `costs` shows the dollars of a model the person added (REAL-REVIEW-1)

`costs` read the price table alone. A run of a model the table does not have showed its tokens and no dollars, though its key proxy had counted them.

**Decision.** For a model the person added, the dollars are the ones the key proxy counted, all the starts of a run together, also when the table has a price for it. The proxy counts each model of a run at its own price, the small one the tool calls by itself too; the table would price all the tokens as the big one's. They are at the prices in force when it ran, so a price typed again, or one added to the table later, does not move them. A model taken out that the table does not price keeps them too. The row says whose price it is: `price_from` is `you`, or `unknown` when the person said that nobody knows it; then only the tokens are shown.

A start that never began spent nothing. A run that was stopped before its count was whole takes the dollars of its group away, as a run of unknown usage always did, and `unknown_runs` counts it.

**A listed model is as before:** its cost is recomputed from the token counts, so that every run is at the same price.
