## 2026-12-22: the round-2 compile of the path B pilot (R2-C)

**Decision.** Round 1 of the path B pilot is closed, and its files (`compile.py`, `preset_fixes.json`, `RULE.md`, the tasks and the results) stay as they are. Round 2 adds a separate compile, `evals/pilots/path-b/round-2/compile.py`, with a byte copy of `preset_fixes.json` beside it. It is the frozen compile with nine changes:

- **C1.** `facts()` marks a skill `runnable` when `skills/<name>/evals/runtime-manifest.json` exists.
- **C2.** No skill that is not runnable is offered or planned: not in a preset, not as the owner of a doc, section or new target, not as the owner of a required group (`unmet-row`), and not as a dependent.
- **C3.** Only the presets that compile alone on the project are listed; `hidden_presets(view)` and `--hidden` give the others with their refusal code, and a hidden preset is refused as `not-a-member`.
- **C4.** Each preset's note says what it writes (the documents of its tasks' declared outputs) and whether it changes code or ends at a pull request.
- **C5.** After the required rows are ordered, the tasks are also ordered by every declared input, softly: a writer goes before a reader unless the reader feeds the writer or the constraint would close a circle.
- **C6.** The pick prompt has four general rules in place of the round-1 tail, with no worked example.
- **C7.** `repair_prompt` builds the pick prompt followed by the refused reply and the refusal.
- **C8.** The report has `bound_new`, the new picks bound into a preset node.
- **C9.** The pick prompt shows the documents of `docs/` whose file name is made of words of the request, the first 60 lines of each, within a total limit (`named_documents`).

**Why (PILOT-R2-SPEC section 2).** Round 1 offered skills that cannot start (a required document that no runnable skill writes); offered presets that always fail alone; ordered tasks only by their required rows, so a document was written after the task that reads it; described a preset only by its title, so a request for one document chose a whole process; asked "the fewest targets", which is false for a request that needs several; and showed the model nothing of the documents a request names.

**Left for after the pilot.** `preset:website` and `preset:brand` are hidden where they cannot run. Their real fixes (the change-set fix of REVIEW-2 N2, a samples wait-input) wait until the pilot is over.

**Layer map.** `scripts/tests/test_layer_map.py` names `evals/pilots/path-b/round-2/compile.py` as one more pilot file, on the same terms as the five of GB2.

**Saving and loss (principle 13).** The saving is a round 2 that cannot offer what cannot run, with round 1's result still reproducible from its own files. The loss is a second copy of a 900-line module, which drifts from round 1 on purpose; the regression test pins the five round-1 closures.
