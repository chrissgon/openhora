## 2026-12-28: a run whose declared file stayed out waits for the person (runtime-883; #883)

**Decision.** When a finished run's declared file (`outputs` or `updates`, never the state file) is left out because the project's file changed while the run was in progress (limit L12), and the run's text differs from the project's, the decision's payload lists it in `not_placed`, the review is held in every mode, with proof or consent, and is never sent back by itself, and its card says so.

**Why.** Such a run ended `done` with nothing returned, a mode released its review, and the next task read the other text as this task's result.

**Not built: a looser footprint**, which would let two tasks of one area whose paths hold a placeholder run at once (the request of #883). An agent has one slot unless the person raises it, two code tasks of one request never run together for another reason, several skills also write a fixed path, and each collision of names wastes one paid run. The return already refuses to overwrite, so no change of a skill would be needed. Take it up again when several agents of one area take tasks in parallel (#997), or when the person gives an agent two or more slots and `status` shows `artifact in use` between two requests. The rule then: two overlapping paths do not hold a task when both are skill tasks (never a step task), of different requests, each path has a placeholder and neither ends in `/`, and no placeholder of either is a date or a number (`<date>`, `<NNNN>`); and when a declared file is left out, none of that run's loose files come in.

**Rejected.** A value of `<task>` given before the run, or the skills writing under a given value: the model may still write another name, so the certainty stays the return, and a change of skills would cost their lab tests. Refusing every file outside the expected name at the return: good work thrown away for a name.

**Left for later.** A declared file left out for another reason (a link, a credential, a path that cannot be written) is still released as before: holding those changes more flows, so it needs its own look.
