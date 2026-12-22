## 2026-12-22: the path B pilot and its layer exception (GB2)

**Decision.** The path B pilot lives in `evals/pilots/path-b/`, outside the measurement fingerprint, and the frozen compile (`compile.py`, `preset_fixes.json`) is its first package.

- **Layer exception (D7).** `scripts/tests/test_layer_map.py` gets one row, `evals/pilots/path-b/*.py`, that may reach `runtime/`, placed before the `evals/**` row, and the rule test skips those files. The pilot is a measurement harness of the runtime and drives it in its own process (the compile reads `runtime/flow_files.py` and `runtime/skill_meta.py`; the driver runs the operations). Nothing imports the pilot, so no cycle is made. Fixtures and hidden checks stay under `evals/**`. The maintainer keeps or deletes the folder after the pilot.
- **D1.** The pick reply is a `Targets:` line followed by `- <id>` lines, because a heading id may contain a comma.
- **D8.** The required rows of a skill are read the pilot's way: a row offering "or the user's words" is a request stand-in and is dropped, and paths joined by "and" are separate rows. No skill changes.
- **D9.** Every preset node binds `<feature>`, `<task>` and `<change>` to one process slug: the single `new:` slug bound into a preset node, else the flow name.
- **Rulings of 2026-12-22.** Every side-effect node counts in the predicted interruptions, dependents included. `document-before-code-writes-tracked` refuses a non-code node that writes a tracked path and is not a transitive dependant of every code node; the compile adds no edge. `view_of` has a `flows` key, and a `new:` pick that binds into a preset node also binds its placeholder.
- **Freeze rule.** After the merge of GB2 no commit changes `compile.py` or `preset_fixes.json`; the merge commit is the freeze commit named by `RULE.md`.

**Saving and loss (principle 13).** The saving is one pilot, run with the runtime's real operations and a stub mode that shares their code. The loss is one exception to the rule that `evals/` never reaches `runtime/`, limited to one glob of the pilot's own `.py` files and kept visible in the layer test; the alternative was a separate copy of the runtime's operations, which would drift from what it measures.
