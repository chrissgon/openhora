## 2026-12-29: the proof holds on both builds of the published image (S4; carries out D20)

**Decision.** In the runtime's image check, a manifest digest of the published eval image stands for its twin, the other build of the same entry of `evals/image-lock.json` (`runtime/lab.py`, `same_image`). Evidence made on `linux/arm64` holds on a `linux/amd64` machine and the other way round. A local build still holds on the machine that built it only, and a lock that cannot be read gives no twin. No test is run again. The hash of a routine keeps this machine's own digest, and each evidence line keeps the platform it was made on.

**Why.** D20 accepts both platforms and sums them ("split only if results diverge"), and the scores already mix them; only the runtime's check asked which of the two. Found in a real run of the weekly flow: on an `amd64` machine the skills tested on `arm64` alone counted as not proven. Counted on this day, over all skills: 221 reliable pairs of skill and model, 221 holding on `arm64` and 122 on `amd64` before, 221 on both after.

**What is accepted.** Nobody has compared the two platforms run by run. The rule of D20 stays: if results diverge, they are split.

**The light router.** The records of its test were made on `amd64`, so its pairs now hold on `arm64` too.

**Rejected.** Testing on `amd64` the skills that have no test there: it costs money, and the hole comes back the other way the day a skill is tested on `amd64` alone. Dropping the check: a local build must still hold on its own machine alone.
