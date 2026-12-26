## 2026-12-26: earlier answers reach the next run of a request (runtime-1451; #1451, runtime half)

**Decision.** The prompt of a task run holds what the person already answered in the request's other tasks and on the request itself. The person's words are given as they are, cut before the platform's comments. A step's text is given with every line beginning with `> `, whatever character breaks the line, or replaced by its task's title when the run has the web or the task was fed by the weekly numbers. The prompt of a pull-request step also says that the step commits nothing and which files of the change are under `docs/`.

**Why.** The person was asked again for what they had answered: an answer to a draft stayed in its step, and the pull-request step could not tell whether `docs/` is versioned, which the change set already settles.

**What it does not do.** No answer approves an effect: that is still the hash, checked by code. A decision nobody made is still asked. The offline tests prove what the prompt says, not that a model obeys it.

**Rejected.** Writing each answer of a draft into the state file: the weekly numbers and other private answers would reach a versioned place, and a web run reads it. Marking a step's text by a heading alone: a step can write the same heading.

**Limits.** The paragraph of a task's own earlier answers is unchanged: it gives the run's earlier replies without the `> ` mark, as before. The skill's own change (a recorded decision, what git tracks) is a later package.
