## 2026-12-05: three baseline runs per case, reused per model, and the result gap in the status row (MF)

Not a measurement change: `evals/eval-gate.json` and `evals/eval_run.py` are outside the fingerprint, so no measurement version, floor or fingerprint moves and `eval_status.py measurement` was not run. The gate (at the threshold, and not below the baseline by more than the tolerance) does not change either.

**Why.** A skill test measures first whether the skill makes the model deliver a better final result. A baseline of one run per case is noise, and the per-model result gap was not shown for any model but the first.

**What changed.**
- `baseline_runs` is 3 in the gate file (it was 1): a full test runs the baseline of a case 3 times on each model it runs it on.
- `--baseline-on <model>` reuses a baseline in force on that model in a full test, by the rules of the first model's (the case's hash, the floor, no epoch after, at least `baseline_runs` lines on that model's id), instead of running it in every event. `--baseline` still forces a run; a partial test and `--quick` behave as before. The event line has a new optional key, `baseline_models`: `{model id: {case id: "run"|"reused"|"none"}}` for each such model; `baseline` stays the first model's, and no committed evidence file is edited.
- A model's row of `eval_status.py status` carries its own `difference_not_format` (null without both a current set and baselines), and the gate of a row carries `baseline_runs`. Information only: no band, score or gate reads them.

**Cost.** Every existing one-line baseline is rerun at the skill's next full test: 3 runs per case on each model that runs a baseline, against 1 today.

**Rejected.** A one-sided note on the baseline, and a measurement-version change: neither alters what a run measures.
