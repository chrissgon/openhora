## 2026-12-07: measurement change, infrastructure

docstring of measure.result_positions reworded for the assertion classes; no code, constant or figure changes

- Kind: infrastructure: locks, resumption, retries, pacing or reports changed in a file the fingerprint covers. No version is raised; the new fingerprint is committed with the reason.
- Fingerprint: `cc4bc67a8aa8df3056e27e1f475b66997505b26a25a72cedcf59882cb29e4668`.
- Written by `python3 evals/eval_status.py measurement --kind infrastructure`.

Package AC1 of the assertion classes spec, revision 3 (section 7: no figure changes). The only change to `evals/measure.py` is the docstring of `result_positions`: it no longer says a guard is worded on what a run without the skill gets wrong, since the rule that picks assertions by the baseline's failure is removed. The fingerprint hashes file bytes, so a docstring moves it; the kind is infrastructure because it changes nothing but the fingerprint.
