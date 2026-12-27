## 2026-12-27: the run loop keeps no words of the content of an error nobody expected (RUN-OUT-3, part 2b; #1496)

**The decision.** `docs/decisions/2026-12-27-run-out-3-what-a-program-says-of-another-that-broke.md` left the places of the run loop. They now use the two readers that exist, `ops_core.for_file` and `without_message` of `providers/resolve.py`, and `plan.why` where a plan is built.

**Where.** `runtime/ops_runs.py`: a failed push of a run's documents, the routines' tick as a whole and the lapsed questions say `for_file`'s sentence (a refusal stays whole, one of the configuration is the fixed sentence, any other error is its type and place), and the standard error of a recorder that exits with an error is read by `without_message`, for the start of a use and for a verdict. `runtime/ops_round.py`: the second route of a delivery, after its brief, and the backlog's sub-tasks say a `ValueError` the platform did not word by its type and place (`plan.why`). `runtime/ops_requests.py`: a router that cannot start says a `LabError` whole and any other error by its type and place. `runtime/plan.py`: the last line of the pack resolver and of the reader of a backlog's task is read after `without_message`.

**A failed push also keeps the words of `DocumentsError` and of the store's `StoreError`**, which are no `OpsError`. It is done in `ops_runs._push_after_run`, not in `for_file`: both can repeat a value (a provider's reason, a manifest's or the configuration's value, a name or a path the store was given), and `for_file` also writes files that are kept. The answer of a push reaches the person who typed the run; a dispatcher's child keeps a count.

**The refusal of the router, after a brief, stays whole.** Its reason is worded by the platform, or is already a type and place (RUN-OUT-2). No refusal of the configuration was found that reaches it.

**An error after a run's own `try` needed no change.** A run the dispatcher starts already passes it through `for_file` (`ops_runs.run_task`), and a run a person types prints it whole in their terminal, which #1496 leaves as it is. No other channel runs a task in its own process.

**The cost.** The message of a script, of the recorder or of an error in these places is lost, for a person at the terminal too. The type, the file and the line stay.

**The reader of a backlog's task words its own refusal** (`plan._read_task`, a `PlanRefusal`): the task and the last line of the reader, or its exit code, stay in the answer of a release. Only `_backlog_subtasks` calls it.

**Limits.** A line the reader printed itself is quoted. A reader that breaks exits 1, which `plan._read_task` reads as "no such task"; only a traceback with another exit code was ever quoted.
