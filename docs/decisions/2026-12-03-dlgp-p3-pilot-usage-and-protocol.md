## 2026-12-03: The pilot's usage script, scorer, result lines and protocol (DLG-P P3)

Package P3 of the delegation pilot (issue #1090) adds, with no model call and no change to the core:

- `adapters/claude-code/pilot_usage.py` reads a session transcript and its subagents' transcripts and prints usage per model, a cost recomputed from `runtime/prices.json` (never the harness's own total), `cost_unknown`, the price file's hash, the duration, the subagent starts per type and the refused briefs. A message written on several lines counts once, with the largest value of each field. It lives in the adapter because the transcript is a harness's file; it reads the core's price file `runtime/prices.json` on its own (the layer map does not let an adapter import `runtime/prices.py`; a test checks the two agree).
- `evals/pilots/dlg/score.py` grades a round: the hidden tests on a copy of the final repository, and the changed files outside `expected.json`'s scope.
- `evals/pilots/dlg/rounds.py` validates, appends and summarises the result lines, with closed values only.
- `evals/pilots/dlg/PROTOCOL.md` is the procedure for the maintainer's machine, with the cloud probe's findings marked as found once.

Decisions taken inside the spec's recommendations: both cache-write kinds are costed at the table's one price and the output says so (OPEN-2); a refused brief is a tool result that is a JSON object with `"ok": false` (OPEN-3, to be extended by P5); a model with no price is listed in `cost_unknown` and its cost is not guessed (OPEN-1).

Rejected: a second cache-write price in the table (a change of the price table, its own pull request); reading the harness's `total_cost_usd` (it prices what the table does not know, and it is not the workbench's number).
