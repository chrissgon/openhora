## 2026-12-29: a model of our list takes a lower limit for one task (S9)

**Decision.** `other-model --limit-usd <n>` takes, for a model of the workbench's own list, an amount from 0.01 to that model's own ceiling (`task_ceiling_usd`), beside the 0 it already takes. It is the ceiling of every run of the model in that project. More than the ceiling stays refused, with a sentence; in a file written by hand it is read as the ceiling. A flow's own amount still replaces it. A lower limit asks nobody again. On `auto` the plan's card says, beside the model of now, the most that model may cost (`Now: <model>, at most $<usd> a run for tasks <n>.`), and keeps the greatest in the limits of a task, since the choice may change before the run.

**Why.** On a subscription a person could take the limit of a listed model away but could not make it lower.

**Rejected.** To let `max_cost_usd_per_run` hold on a subscription: it is for paid keys, and with no word it would cut the tasks of a project that wrote it for them, or wrote nothing (its default is 0.50).

**Not decided here.** Raising a limit past the ceiling: there is the 0, or an amount in a flow's task, and each has its own yes.
