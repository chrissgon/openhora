## 2026-12-23: the rule of round 3 of the path B pilot, and the time of a grading (R3-D)

### What

- `evals/pilots/path-b/round-3/RULE.md`: the author's text with the reviewer's changes, word for word. It holds no hashes: stage 2 refuses until the freeze.
- `drive.py`: a grading has 3,600 seconds. One that reaches them is tried once more with no other grading beside it (a file
  lock in the out folder); when it reaches them again its checks fail and the driver names the arms, the task and the repetition.
- `drive.py`: stages 1 and 2 refuse to start or resume when a line of the stage has another commit than the checkout, unless
  section 11 of `RULE.md` names it. Every such line counts, an infrastructure one too, and so does every commit the stage
  has started from (`drive.json`), since a part that ended before a stop has no line yet.
- `fixture_check.py`: calls times limit at most 3,300; `reads` on each critical check, `project_calls`, `call_limit_s` and `hard_wrong` in `key.json`.

### Why

A grading that runs a slow project can lose to the machine's load and not to the work, and a check that reads free text can
fail a right answer in other words. The marks are set and frozen before stage 1, so the reading of package R3-D's second pull
request can follow the runs.

### Not checked by code

- Stage 2 is meant to start only with room for 4 repetitions before the weekly reset: whoever starts it looks.
- `call_limit_s` states what a task's hidden checks use; `fixture_check.py` checks the numbers only.
- `key.json` does not say which file a check reads, so a `hard_wrong` check whose file is missing in `review/thin/` is left to
  the task reviewer.
