## 2026-12-23: measurement change, infrastructure

A process that only sends one prompt never passed `ensure()`, so with the extra CA set every such call was refused before any model call (the first start of round 2 of the path B pilot: the picks of arm B). The executor now runs `ensure()`, with all its checks and probes, the first time the CA is needed in a process that has not passed it. Alternative rejected: calling `ensure()` in the pilot's `arms.py`, which is frozen and would leave every other one-prompt caller with the same fault. With `WB_EVAL_EXTRA_CA` unset nothing changes.

- Kind: infrastructure: the transport to the provider, the opt-in extra CA, in a file the fingerprint covers. No version is raised; the new fingerprint is committed with the reason.
- Fingerprint: `49826eb397f7efcd11b09310124373b68e19a095497aa05045da3c7ab616ac51`.
- Written by `python3 evals/eval_status.py measurement --kind infrastructure`.
