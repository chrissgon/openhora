## 2026-12-28: the sentence of a task that reached the most it may use (runtime-1590, package 4; issues #1590 and #1572)

A task stopped at a limit it had not named itself told the person "adapter exit 1 (the key proxy stopped the run at its token budget)", in English in every language.

**Decision.** One sentence in English and Portuguese, in the maintainer's words of 2026-12-28, for the ceiling in dollars, for the limit of any run on a paid key and for the count of tokens. In dollars it says the amount in brackets; in tokens it says none. It says how many unfinished files the last start had written, when there are some. It takes the place of the sentence `TASK_TOKENS_STOPPED` proposed in #1572. A task's own limit keeps `TASK_COST_STOPPED`.

**The files stay where they were**, in the run's folder until its retention. They are counted, not listed, and the next start does not get them: half-written work would look finished.

**When it is said.** Only when something says the run was stopped there: the key proxy's own count, or the tool itself (`cost_stop_marker` of its adapter's manifest, `error_max_budget_usd` for claude 2.1.309, seen offline). What was spent does not say it: a crash at 96% of the ceiling is a crash. Such a stop ends the run at once, on any start. It is asked before the time limit, since a run that met its dollars and then its time would meet the dollars again. An answer that could not be counted does not hide it.

**Not said for what is left of a day.** When an agent's cap for the day leaves less than the limit of any run on a paid key, "the most that one task may use" would be untrue. No approved sentence says that case, so the run keeps its plain reason; a sentence for it waits for the maintainer.
