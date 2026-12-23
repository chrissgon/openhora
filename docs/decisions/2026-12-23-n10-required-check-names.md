## 2026-12-23: N10, two checks with a stable name for the python39 shards and the live jobs (N10, #931; no model call, no lab run, fingerprint unchanged)

**Context.** The ruleset of `main` requires `validate` and `tests`. The Python 3.9 job runs as six shards and the live jobs run only when their paths change, so neither has a name a ruleset can require, and a pull request could merge with one of them red.

**Decision.** Two aggregators in `.github/workflows/checks.yml`, built as `tests` is (`if: always()`, a look at the result of each `needs`, no third-party action): `python39 gate` and `live gate`. Each fails on a failure, a cancel, a job that did not run when it should have, and a draft pull request.

- **The live jobs are compared one by one with what was asked.** A new last job of `live-jobs.yml`, `every live job`, always runs and passes only when each job asked for succeeded and each other was skipped. The result of the call alone does not say which job was skipped. `live gate` also fails when `changes` failed or left one of its answers empty.
- **A label other than `full-suite` gives the two jobs another name** (`... (not run for this label)`). Such a label starts none of these jobs, on the same commit as the last push. A green or skipped check of the same name would hide a red one; a red one would block a pull request for a label. With another name, the check of the last push stands.

**Rejected.** Running the python39 shards and the live jobs again on every label, as `tests` does: it changes the conditions of existing jobs and repeats the slowest jobs for a label that asks for nothing.

**Saving and loss.** Three short jobs more per run (two in `checks.yml`, one in the called file, which the nightly run has too). No job, condition, permission or pinned action changed.

**Kept by** `scripts/tests/test_checks_wiring.py`: every combination of results through the real shell of the steps, the step and the name on each event, and planted workflows; a live job that is not in `needs`, or a job of `checks.yml` with no gate, fails it.

**Open.** Requiring `python39 gate` and `live gate` is the maintainer's action in the ruleset, after both have been green twice. Two things of GitHub's are not seen in a run yet: that the check of the last push still counts after a label run that carries only the other name, and that the call of `live-jobs.yml` ends in `success` when some of its jobs were skipped (this change touches the workflows, so all of them run). If the second were false, `live gate` would be red, never falsely green; so one of the two green runs is of a pull request that touches no live path.

**Known limits, as before for `tests`.** Two runs on one commit (a push and the label `full-suite`) report the same names. A label added while the run of `full-suite` still waits in the queue can replace it.
