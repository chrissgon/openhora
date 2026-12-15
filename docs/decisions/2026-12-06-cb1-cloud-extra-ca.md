## 2026-12-06: measurement change, infrastructure

opt-in extra CA for the proxy builds and the key proxy's upstream TLS (WB_EVAL_EXTRA_CA); unset, nothing a run does changes

- Kind: infrastructure: locks, resumption, retries, pacing or reports changed in a file the fingerprint covers. No version is raised; the new fingerprint is committed with the reason.
- Fingerprint: `76203ab35076b2f20a9ce33e789c3190bdab263687977aa4a1886cea333b1ce7`.
- Written by `python3 evals/eval_status.py measurement --kind infrastructure`.

Package CB1 (the executor), of the cloud battery spec, revision 5; base: branch `evals/result-gap`.

- **What.** `evals/executor.py` gains an opt-in setting, `WB_EVAL_EXTRA_CA=<a PEM file holding one CA certificate>`, for a host whose egress gateway re-terminates every TLS connection a container makes. With it, `ensure()` builds the two proxy images on a base of its own (the proxies' pinned Alpine with the CA appended to its bundle, `--build-context`), probes that the provider does not verify against the system store and does verify against the CA alone, and `hold()` gives each key proxy the CA copy as its `--cafile`. Names carry `-xca<12 hex>`, the egress proxy and the networks carry the label `wb.eval.extra_ca`, `clean` removes everything that carries it, a web run is refused, and macOS refuses the setting. `ensure()` returns `upstream_tls` and `upstream_ca_sha256` only with the setting. Nothing under `evals/container/` changes, so the definition hash and the published run image do not move.
- **Why infrastructure.** With the setting off, everything a run does is unchanged: the only addition is one read-only label look at each of the two proxy images in `ensure()`, and `clean` also looks for what carries the label (a golden test records the docker calls of `hold`, `command` and `ensure` as they were). With it on, the run container runs the same way: the same image definition, adapter, prompt, staging, environment and network for the run container, the same key proxy code, model names, pin and budget, the same provider host and model id. Only the TLS path from the key proxy to the provider differs: one more re-termination, by the platform.
- **Not the same evidence yet.** Cloud lines would be the first amd64 lab lines and run on 4 vCPU under the Mac's timeout. A run in CA mode is a trial (no evidence written) until the maintainer's pull request sets `extra_ca_evidence` in the gate file after the pilot passes (package CB2).
- **Cost.** An event that is open when this merges loses `--resume`, because the fingerprint changes: finish or close open events first.
- **Review fixes.** The CA copy's folder must be a real directory owned by the caller and not writable by the group or others, the copy is created exclusively and re-hashed before the probe and before `hold()` mounts it, and a timed-out probe container is removed by name. The fingerprint above is the one after these fixes.
