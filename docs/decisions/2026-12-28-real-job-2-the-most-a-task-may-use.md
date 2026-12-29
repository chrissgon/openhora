## 2026-12-28: the plan card says the most each run of a task may use (REAL-JOB-2)

The person approved a job with a limit of 5 dollars and the card gave only its time, twice: 3600 s for the task and 1800 s "each run". A line also cited "section 4" of a document nobody has.

- Each task that runs a skill has one line of limits: the dollars and the seconds its run will be given (`plan.task_limits`, `payload.most`). Equal limits are said together. The sentence "each run at most" stays only when no task has a number of its own.
- The amount is the run's own rule, `ops_runs.task_limits`: the task's number, else the ceiling of its model, and never above the limit of a run on a paid key. A task on `auto` names no model yet, so the card gives the greatest limit among the models with a key. What is left of an agent's day can make it less, never more.
- A model the person added has the limit the person wrote (`limit_usd`). A 0 there (NO-LIMIT-1) takes the limit away from a task the plan marks; the card then says the task's own amount or the limit of a paid key. When nothing limits the run, or nobody knows the price, no amount is said.
- The limit is for each run: after an answer, a send back or a retry the task gets it whole again. The sentence says "each run of a task".
- A conversation says the greatest amount in one line, in the person's language (`PLAN_MOST`). The page says each task's.
- The hash of the plan does not cover `most`: it is read from settings, and the run reads them again.

**Lost.** The amount is for one run of one task, not for the whole request: the number of runs is not known before.
