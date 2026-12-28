## 2026-12-28: a person may use a model the lab has not tested (ANY-MODEL-1)

A task ran only on the models of `evals/eval-gate.json`. The maintainer decided on 2026-12-28 that a person must be able to choose the model they want, tested or not, and that letting its work go on unread is the person's choice too.

**Decision.** The key `other_models` of `runtime.json`, written and accepted by one command, `other-model`. It starts with the models of one adapter, by their full id. Such a model is treated as every pair with no evidence: supervised by default, never taken by `auto`, never the default model. The consents that exist (D38 for an agent, D34 for a routine) widen that, for that exact model and mode, recorded as autonomy by consent and never as proven.

**What stays fixed.** The key stays in the key proxy, which serves only that name and the tool's helper models; every run is in the container; every run has a limit; an effect outside needs the yes to its exact content.

**The limit.** Dollars at list price, for one task. A price typed by the person can be wrong, and one ten times too low would make the limit ten times too high: 20 million tokens stop the run beside it. A run may also go on with no known price, when the person says so, on a limit in tokens alone. Every limit is for the task, all its starts together.

**A consent ends with what it was given for.** Taking the model out, adding it again or turning the web on clears the consents that name it.

**Rejected.** Listing each wanted model in the gate file: it would wait for the maintainer each time. A free name on a request: a typing mistake would start a run. A special block on the consents: the maintainer refused it.

**The measurement does not move.** No fingerprinted file changes. `evals/execution.py` and `evals/run_attempts.py` take one optional field that only the task runtime fills; without it the commands given to docker are the same as before.
