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

### Choices the task did not fix (accepted or changed by its author on 2026-12-23)

- Arm B accepts every dependent the compile offers, one by one in sorted order when all do not compile together.
- The second ask for a plan says why the first was refused (`parts.PLAN_AGAIN`).
- `copied_share` is `null` when the result added no line of 40 characters or more.
- A hidden check that exits non-zero fails every check.
- After the fourth answer a review that still asks is released; an open question stays open.
- A request to publish, send, merge, push or deploy is refused in every answer, the fourth included.
- An attempt that did not finish (interrupted, crashed or failed by the machine) lowers no later limit: each attempt gets the
  full one, and its money stays apart in its `failed-<n>/spent.json`. A charge would turn a stop into a false loss.
- A part's work is recorded before it is graded: a grading that fails three times gives an `infrastructure` line with cause
  `grading`, and `--resume` repeats only the grading.
- A work is checked when any of its turns ended successfully; a piece is successful when its last turn did not fail.
- One out folder holds stages 1 and 2; the trial has its own.
- A step of B has `wrote: null`: the runtime does not say which files a step changed.
- `--tasks-dir` (only with `--stub`) lets the pipeline run before the practice tasks exist.

### Not proven

No model ran. A real run needs round 3's `compile.py` (R3-A); until then only `--stub` runs, with round 2's compile.
