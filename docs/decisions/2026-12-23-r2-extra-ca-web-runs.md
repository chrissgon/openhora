## 2026-12-23: web runs work behind the extra CA (R2)

The maintainer decided on 2026-12-23 that any kind of test must be able to run in the cloud, not only on the Mac. This replaces the part of `2026-12-06-cb1-cloud-extra-ca.md` that refuses a web run and keeps the run container from trusting anything new. With `WB_EVAL_EXTRA_CA` set, the run container of a web run (network `open`), and no other, gets the CA copy `ensure()` took, read-only, and the variables that make its clients verify against it. `proxy` and `none` runs do not change, and with the setting unset nothing changes. The runner's own refusal of web cases (`eval_run.py`) is removed by a separate pull request into `main`.

- **Cost.** A web run's container trusts the gateway's root for every host it reaches, and the platform sees its web traffic in transit. The gateway re-terminates every connection there, so nothing else would connect.
- **Exception stated.** The README says the runtime is never given the setting; a pilot that drives the lab's facade, run in the cloud on the maintainer's decision, is the one exception.
- **Rejected.** Running the web nodes without the web (another condition than the one measured); a second setting for web runs (the maintainer wants cloud runs to work with the one); mounting the CA in every run container (more than is needed).
