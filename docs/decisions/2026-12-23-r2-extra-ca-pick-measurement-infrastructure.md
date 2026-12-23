## 2026-12-23: measurement change, infrastructure

A process that only sends one prompt never passed `ensure()`, so with the extra CA set every such call was refused before any model call (the first start of round 2 of the path B pilot: the picks of arm B). The executor now runs `ensure()`, with all its checks and probes, the first time the CA is needed in a process that has not passed it. Alternative rejected: calling `ensure()` in the pilot's `arms.py`, which is frozen and would leave every other one-prompt caller with the same fault. With `WB_EVAL_EXTRA_CA` unset nothing changes. The same change adds the second opt-in of web runs (`2026-12-23-r2-extra-ca-web-runs.md`).

- Kind: infrastructure: the transport to the provider, the opt-in extra CA, in a file the fingerprint covers. No version is raised; the new fingerprint is committed with the reason.
- Fingerprint: `18eccb70b2d20d8fbfd756ef41fa35a10e4f02525b159c0393ac59b817b14516`.
- Written by `python3 evals/eval_status.py measurement --kind infrastructure`.
