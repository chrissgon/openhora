## 2026-12-26: an error nobody expected keeps no words of the content, wherever it is recorded (RUN-OUT-2; #1416)

**The decision.** `docs/decisions/2026-12-23-run-out-1-no-content-in-a-runs-output-file.md` left the lab's three wraps, the router's run and the answer from sources. They now say an unexpected error by its type and place (`ops_core.place`), and so do the router's two calls, a routine that breaks and the dispatcher's two jobs. This holds for the output, the run's row, the task's note and the reply.

**What keeps its words.** A reason the platform or the lab wrote. A refusal (`OpsError`) that reaches the router's run or a routine's tick is said as `ops_core.for_file` says it: its own words, and one fixed sentence for one of the configuration. The lab knows its reasons by class name (`WORDED` in `runtime/lab.py`): a class added later stays out until it is listed.

**The reply to a question** names the type alone, since it also goes to a phone; the run's row has the place.

**The cost.** Someone who types `ask` or `route` no longer sees the traceback, and the error that caused another one is not named.

**The import.** `lab.py` reads `ops_core.place` from inside a function, one more edge forced by a cycle, listed in `runtime/tests/test_import_breakers.py` with both budgets one higher. Moving `place` to a leaf module takes it away: a follow-up, since another package holds `ops_core.py`.

**Not done.** The variable that says the dispatcher started a run stays: a flag closes no leak, and it touches files other packages hold. The local service and the MCP server still print tracebacks on standard error: a follow-up. Three places of `runtime/ops_runs.py` still say `Type: message` of an unexpected error, since another package holds the file: the routines' tick as a whole and the lapsed questions, in what the dispatcher prints, and a failed push of a run's documents, in what a run a person typed prints. A follow-up.

**Rejected.** Cleaning the message with `scripts/redact.py`: it finds credentials, not a person's words. Passing every `RuntimeError` through as worded: any library can raise one.
