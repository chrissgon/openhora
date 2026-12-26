## 2026-12-26: a test in the cloud writes evidence (CLOUD-EVIDENCE)

Decision of the maintainer, 2026-12-26, translated from Portuguese: "I authorise the change", to the question whether `evals/eval-gate.json` may change so that skill tests made in the cloud count as official, even without the comparison with the maintainer's Mac. It replaces "Not the same evidence yet" of `2026-12-06-cb1-cloud-extra-ca.md` and the line "An event behind the extra CA is a trial" of `2026-12-23-cloud-web-cases.md`.

- **What.** `"extra_ca_evidence": true` in the gate file. No code changes, and the measurement and its fingerprint stay as they are.
- **What the maintainer was told.** The key was meant to wait for a pilot that compares the cloud with the Mac. No such pilot was made. The cloud machine is another platform (amd64, 4 vCPU) under the same timeout, so some results may differ a little.
- **How the lines stay apart.** Every event line of a test behind the extra CA carries `"upstream_tls": "extra-ca"`. If a later comparison shows a difference, these lines can be found and left out.
- **Unchanged.** An event that began as a trial stays one. The models, the grader, the number of runs, the timeout, the retries and the limits are the same for every host. A run on an emulated platform is still a trial.
