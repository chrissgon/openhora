## 2026-12-23: the reading of misread checks of round 3 of the path B pilot (R3-D)

### What

`evals/pilots/path-b/round-3/adjudicate.py`: `pack` writes the cases a reader judges (with the controls of RULE.md section 5),
`apply` accepts a `right` only with a quote that stands in the named file and writes a copy of the lines, `near` writes the
"nearly completed" reading. `adjudicate.py` joins the files the rule freezes. `decide.py` and `report.py` change in one
thing: they say when stage 1 chose by cost. In stage 2, before `--final`, `apply` prints counts per batch only.

### Why

A check that reads free text can fail a right answer in other words. Code keeps the reader honest: controls with a known
answer, a quote that must exist, and decisions that are only added to.

### Choices the rule does not state

- Wrong controls: all `hard_wrong` checks of the batch's tasks, then drawn ones from other tasks of the stage up to 12. The
  stage's tasks are those with a line of the stage.
- A retry takes the checks of the void batch and draws its controls again, with another seed.
- A batch counts once: applying a void pack again changes nothing.
- A run with no graded round is not read.
- Stub lines are read, as `report.py --pairs` does; `decide.py` still refuses them without `--stub`.

### Not checked by code

- That the file a `hard_wrong` check reads exists in `review/thin/` and says something wrong: the task reviewer's.
- That each case is read by a fresh reader.
