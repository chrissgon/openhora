## 2026-12-23: a contained call with no tools (SR-1; the maintainer's preparation of a simpler router)

`lab.run_skill(None, prompt, [], dest, no_tools=True)` makes one call with no skill, no project files and no tools, in the same container and by the same loop of attempts as a run of a skill (`run()` of `evals/run_attempts.py`): the adapter gets `--no-tools` and an empty working folder, with no base commit. Nothing uses it yet, and a run that does not ask for it gets the same calls and arguments as before. `lab.set_aside_refused(dest)` keeps the output of a call whose answer the caller refused as `failed-<n>/`, so that what it spent stays in the run's count.

- **Rejected:** a second entry point or a loop of attempts in the runtime (the runtime keeps no loop of its own); passing `no_tools=False` to the adapter call of an ordinary run (stand-ins of other tests would have to change for nothing).
- **Measurement:** no file of the fingerprint changed.
