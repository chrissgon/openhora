## 2026-12-28: a task's run has a ceiling in money (runtime-1590, package 1; issue #1590)

A run on an account had no limit in money unless its task named one, and each retry and each pause of the account began again with a whole token budget. The maintainer chose money at list price (2026-12-28): 5.00 on Sonnet, 2.00 on Haiku, 0.50 on DeepSeek and Luna. A limit approved on a task's card replaces the ceiling. The lab's tests keep their 5 million tokens.

**Decision.** `task_ceiling_usd` of each model's entry in `evals/eval-gate.json`. A task that names no `max_cost_usd` gets the smaller of the ceiling and the run's budget, and the limit is for all the starts of the run together, whoever set it. This widens RUNTIME-1458, which kept a task without a limit of its own as it was.

**What it costs.** A run whose spend is not known is not started again, and a run that met the account's limit after spending more than half of its ceiling is not started again by itself.

**Not here.** The hard stop inside one start: the adapter of the OpenRouter models enforces no amount until the key proxy does (package 2). No fingerprinted file changes, and no test of a skill reads the key.
