## 2026-12-23: the parts, the arms and the driver of round 3 of the path B pilot (R3-B)

### What

`evals/pilots/path-b/round-3/`: `parts.py` (fixed texts, arms, scripted person), `drive.py` (jobs, limits, grading, result lines,
resume, stub), `fixture_check.py` (a task folder). It loads a private copy of round 2's `drive.py` and changes that copy's globals
only; rounds 1 and 2, `runtime/`, `skills/` and `evals/*.py` are unchanged.

### Why

- An arm is a chain of parts, and arms share the runs of their first parts, so a new idea costs one line and only its own runs.
- Every part is graded by code on what it left, so an arm that stops early is measured, not lost.
- The token budget of a contained run is raised to 40,000,000 by wrapping `executor.hold` in the child process: the gate
  file's budget would cut the long turns of the free arms and favour arm B.

### Choices the task did not fix (to be confirmed by its author)

- No dependent of the compile is accepted in arm B (the round's keys name none).
- The second ask for a plan says why the first was refused (`parts.PLAN_AGAIN`).
- `repair` is `check-failed` when the check itself failed by its own work, `ran` when any repair ran, `null` in an arm with no check.
- `copied_share` is 0.0 when the result added no line of 40 characters or more.
- A hidden check that exits non-zero fails every check.
- After the fourth answer a review that still asks is released; an open question stays open.
- A request to publish, send, merge, push or deploy is refused in every answer, the fourth included.
- A call that failed on infrastructure is charged what it left a count of, not its whole cap, so that the repeat has money.
- A step of B has `wrote: null`: the runtime does not say which files a step changed.
- `--tasks-dir` (only with `--stub`) lets the pipeline run before the practice tasks exist.

### Not proven

No model ran. A real run needs round 3's `compile.py` (R3-A); until then only `--stub` runs, with round 2's compile.
