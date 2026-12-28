## 2026-12-28: `poll` ends a task whose process died (REAL-JOB-5)

A step was killed from outside. `status` said "running", and `poll` changed nothing. Only `run-next` ended it. With the service on, a round does it within 30 seconds; a person who works in the terminal has no round.

- `poll` starts with the recovery that every round, `run-next` and `run-task` already do, and returns `recovered`. It takes the lock of the task, so a live run is never ended.
- `status` stays a read: it writes nothing.

**Not changed: the money of a killed run.** Its count stays in a temporary folder of the machine, and the run's row has no cost. On a paid key the day's limit already counts such a run at the most a run may use (`autonomy.spend_split`), so no limit is passed. On an account with no bill only the figure is missing.
