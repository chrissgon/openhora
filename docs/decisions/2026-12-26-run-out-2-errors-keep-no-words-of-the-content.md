## 2026-12-26: an error nobody expected keeps no words of the content, wherever it is recorded (RUN-OUT-2; #1416)

**The decision.** `docs/decisions/2026-12-23-run-out-1-no-content-in-a-runs-output-file.md` left the lab's three wraps, the router's run and the answer from sources. An unexpected error there, in the router's two calls, in a routine that breaks and in the dispatcher's two jobs is now its type and place (`ops_core.place`): in the output, the run's row, the task's note and the reply. The reply to a question names the type alone, since it also goes to a phone; the run's row has the place.

**What keeps its words**, by place:

- The lab's three wraps: a `LabError` and the classes named in `WORDED` (`runtime/lab.py`). A class added later stays out until it is listed.
- The router's run: a `LabError`, and an `OpsError` whole, as a question says it. A list that cannot be built: `ListError`, `FlowError`, `PlanError`.
- No plan from a route or for a routine (`plan.why`): `PlanError`, `FlowError`, `SkillError`, `plan.PlanRefusal`, `flow_files.ClockError`, and for a routine `LabError` and `OpsError` too. A plain `ValueError`, which `int()` or a date raise with the value in it, is its type and place.
- A routine that cannot be planned: its question and fire row keep a refusal whole (the person needs "no key was found"). The reason its tick returns, which the dispatcher prints into a kept file, is `ops_core.for_file`'s: one fixed sentence for a refusal of the configuration. So is a refusal that breaks the tick.
- The dispatcher's two jobs: an `OpsError`, with its exit code.

**The limits.** Some worded reasons still quote what is not the platform's: the last line a task script of the backlog printed (`plan._read_task`, which stays a plain `ValueError`), the path of the backlog, the agent a person named for an imported skill, the last line of the pack resolver, a value given to a flow's parameter or a key of a project's flow (in a routine's refusal), and what `WORDED` errors quote (a file name, what git or docker said, the end of an install's output).

**A job the scheduler already has** keeps its old copy of `dispatcher.py`, which prints the traceback, until it is scheduled again: `python3 runtime/cli.py pin --project <dir>`, `dispatcher.py command-file --job poll|work --project <dir> --pin <pin>` for each job, and the two jobs scheduled again with the new command files.

**The cost.** Someone who types `ask` or `route` no longer sees the traceback, and the error that caused another one is not named.

**The import.** `lab.py` reads `ops_core.place` from inside a function, one more edge forced by a cycle, listed in `runtime/tests/test_import_breakers.py` with both budgets one higher. Moving `place` to a leaf module takes it away: a follow-up, since another package holds `ops_core.py`.

**Not done.** Each of these but the first is a follow-up.

- The variable that says the dispatcher started a run stays: a flag closes no leak, and it touches files other packages hold.
- The local service and the MCP server still print tracebacks on standard error.
- `runtime/ops_runs.py`, held by another package, still says `Type: message` of an unexpected error: for the routines' tick as a whole and the lapsed questions, in what the dispatcher prints, and for a failed push of a run's documents, in what a run a person typed prints.
- `runtime/ops_round.py`, held by another package, in the second route of a delivery after its brief: it still says the message of any `ValueError` (line 192) and a refusal of the router whole (the call of line 163), and a release by a mode carries both into what the dispatcher prints.
- An error raised after a run's own `try` (the check of the reply to a question, or the recording of a failure breaking) still leaves with its message, on the terminal and in the service's log. It goes with the follow-up of that log.

**Rejected.** Cleaning the message with `scripts/redact.py`: it finds credentials, not a person's words. Passing every `RuntimeError` through as worded: any library can raise one.
