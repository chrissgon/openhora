## 2026-12-23: web cases run in the cloud (CLOUD-WEB)

Decision of the maintainer, 2026-12-23, translated from Portuguese: "Adjust it so that we can run any kind of test in the cloud, not only on my Mac", and, on this rule by name: "You can remove that rule that internet tests run only on my Mac". It replaces "Web cases stay on the Mac" of the README and "a web run is refused" of `2026-12-06-cb1-cloud-extra-ca.md`.

- **What.** `eval_run.py` no longer refuses a web case behind the extra CA, nor a quick test of a skill that has one. The executor's part (`2026-12-23-r2-extra-ca-web-runs.md`, `2026-12-23-r2-extra-ca-pick-measurement-infrastructure.md`) comes to `main` in the same pull request, byte for byte as on the pilot's branch, so that the two branches meet without a conflict in it.
- **Unchanged.** An event behind the extra CA is a trial until the gate file says `"extra_ca_evidence": true`. The refusal of a web case on a local model stays: it is about isolation, not about the host.
- **Known limit.** Chromium reads none of the variables and still refuses the gateway; a managed policy fixes it, in a later change of the executor.
- **Cost.** The platform sees a web run's traffic in transit. The new fingerprint ends `--resume` for events that are open when this merges.
