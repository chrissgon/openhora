## 2026-12-29: measurement change, infrastructure (small-next-2)

the hash of the image's definition leaves out what Python, pytest or a desktop leaves in evals/container; no image holds such a file and the hash of a clean checkout is the one of before

- Kind: infrastructure: locks, resumption, retries, pacing or reports changed in a file the fingerprint covers. No version is raised; the new fingerprint is committed with the reason.
- Fingerprint: `f6936da1b47b155be65fc0ef29add29244eb99ab0b4a90dac317499bdb60deed`.
- Written by `python3 evals/eval_status.py measurement --kind infrastructure`.

A Python that loads `evals/container/keyproxy/keyproxy.py` as a module leaves a `__pycache__` folder beside it. `executor.definition_hash()` counted it, so that machine had a definition of its own, and `evals/image-lock.json` names no published image for it.

**Decision.** The hash leaves out the names that the measurement fingerprint leaves out already: `__pycache__`, `.pytest_cache`, `.DS_Store` and `*.pyc`. On a clean checkout it is still `01b26c6ba41f`, a key of the lock, so no image, no lock and no proof changes, and `eval_status.py status` is byte-equal.

**No `.dockerignore`.** One inside the folder would be a file of the definition and change its hash, and with it the image every proof names. It is not needed: each Dockerfile there copies its files by name, so none of those files can enter an image. A test keeps it so: no folder is copied whole, and each pattern names its ending.

**The providers' own hashes** need nothing: each reads a fixed list of files. The renderer also reads the folder of its fonts, which holds no Python.
