## 2026-12-23: the round-3 compile of the path B pilot (R3-A)

**Decision.** Round 3 of the path B pilot has its own compile, `evals/pilots/path-b/round-3/compile.py`, with its own `preset_fixes.json`. It is round 2's compile with three changes. The files of rounds 1 and 2 stay as they are.

- **Web off.** Every task the compile writes has `"web": false`, set after the preset's own fields, so that a preset cannot turn it on. This override is a second guard: `runtime/flow_files.py` already refuses `"web": true` in a flow file.
- **One fix step.** `preset_fixes.json` may now `add` tasks to a flow. `build-feature`, `fix-bug` and `improve-code` get one `eng-implement` step, `fix`, after the review: it applies the findings marked blocking or high and changes nothing when there are none. The pull request depends on the review and on `fix`. An added key that the flow already has raises.
- **30 tasks.** `MAX_NODES` goes from 12 to 30.

**Why (PILOT-R3-SPEC, "Repairs of B").** A step with web access sees only its declared files; a review that asked for changes was ignored; and large work was refused as too large.

**What this does not repair.** A step outside the code areas that comes after a code step still sees the code as it was before that step. Mending that means changing `runtime/`, which the pilot does not do. The fix step sends the work back once and does not review it again.

**Alternative rejected.** Editing round 2's files: its results would no longer be reproducible from them.

**Layer map.** `scripts/tests/test_layer_map.py` names `evals/pilots/path-b/round-3/compile.py` as one more pilot file.

**Saving and loss (principle 13).** The saving is rounds 1 and 2 left reproducible while round 3 changes the compile. The loss is a third copy of a module of about 900 lines, which drifts from the others on purpose; a test compares its flows with round 2's for picks that hold none of the three code presets.
