## 2026-12-29: `costs` shows the dollars the key proxy counted, for a listed model too (REAL-JOB-2-REPAIRS-7)

For one job `costs` said 3.62 dollars and the key proxy 4.28. The whole difference is the cache: the tool writes it for one hour, at 4 dollars per million, and `costs` took the price of five minutes, 2.50. The count of tokens in a run's folder does not say which it was, nor which prompts were long enough for a higher price.

**Decision.** A run whose key proxy counted dollars shows those. A run with none (a limit in tokens alone, an older run) is recomputed from the table as before. No price changes and no file of the measurement fingerprint is touched.

**It corrects REAL-REVIEW-1**, which left a listed model as it was so that every run is at one price. The proxy's dollars are at the prices in force when the run ran, which is what was spent.

**A row may mix two prices.** Its runs with counted dollars are at the price of the day they ran, the others at the price of the table today. The text under the page's table, the help of the command and the text of the operation say so.

**Known limit.** The runs that are recomputed still take the price of five minutes: the router's calls, for example, a fraction of a cent.
