## 2026-12-23: the router pilot may import the runtime (R1; a row of the layer test)

The router pilot (`evals/pilots/router/`) drives the runtime in its own process, so four of its files (`simple`, `drive`, `decide` and `report`) may import `runtime/`. `scripts/tests/test_layer_map.py` allows exactly those four names, and a test keeps a fifth name, and any file under a folder of the pilot, refused. Every other file of `evals/` keeps the old rule. Nothing of `runtime/` imports the pilot, so no cycle is made, and the pilot is outside the measurement fingerprint.

Rejected: a glob over the pilot's folder (it would also match fixtures), and loading the runtime modules by path so that the test does not see the imports (it would hide the edge from the guard).

The row is for the test's integration branch. Whether it ever goes to `main` is decided after the test.
