## 2026-12-23: a second opt-in lets a web run through behind the extra CA (R2)

Decision of the maintainer: the real run of round 2 of the path B pilot is made in the cloud, and some of its nodes use the web. `WB_EVAL_EXTRA_CA_WEB=1`, valid only together with `WB_EVAL_EXTRA_CA`, lets `command(network="open")` through: that run container, and no other, gets the CA copy `ensure()` took, read-only, and the variables that make its clients verify against it. Without it everything is as `2026-12-06-cb1-cloud-extra-ca.md` decided: web runs are refused and the run container trusts nothing new. `eval_run.py` still refuses a web case in CA mode, so lab evidence with the web stays on the Mac.

- **Cost.** With the setting, a web run's container trusts the gateway's root for every host it reaches, and the platform sees its web traffic in transit. The gateway re-terminates every connection there, so nothing else would connect.
- **Exception stated.** The README says the runtime is never given these settings; a pilot that drives the lab's facade, run in the cloud on the maintainer's decision, is the one exception.
- **Rejected.** Running the web nodes without the web (another condition than the one measured); mounting the CA in every run container (more than is needed).
