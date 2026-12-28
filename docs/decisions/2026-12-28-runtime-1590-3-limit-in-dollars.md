## 2026-12-28: a task's run is stopped at an amount in dollars (runtime-1590, package 3; issue #1590)

A run was stopped at 5 million tokens, and the count adds the whole context again at every answer. In a large job on two small models 96 to 99% of it was read from the cache: twelve starts were stopped at 0.06 to 1.53 dollars, and a step that needed 11.5 million tokens (0.86 dollars) could not end.

**Decision.** For a skill task the key proxy stops each start at what is left of the run's limit in dollars (package 1), at list prices, with a second stop in tokens for a price that is wrong: what the amount buys at the cheapest price, never under 100 million, so that it never comes before a larger limit approved on a card. The run ends there once, as at the token budget (#1572). A name without a price: the run keeps the 5 million tokens. The spend of an earlier start is now the proxy's own figure, which the run cannot change; the tool of the OpenRouter models reported about twice the list price of DeepSeek.

**Not changed.** The lab's tests, and every run that is not a skill task (the router, an answer, a paid button): 5 million tokens, as before.

**A plan approved before this change.** A task of such a plan that names no limit gets the ceiling at its next run, although its card did not say so. Accepted: it had no limit in money before, and what the ceiling can do is stop it.

**The tool's own figure is not read any more** for a start whose dollars the proxy counted. It is a figure the run could change, and the proxy counts what it counted: the tokens of every answer, side calls included, and the web searches.

**Known limit.** No recorded run reaches its new amount, so nothing shows yet that it catches a run that is lost; it bounds what one costs.
