## 2026-12-28: the nightly's python39 list runs in six shards (NIGHTLY-1593, #1593; no model call, no lab run, fingerprint unchanged)

**Context.** `nightly-python39` ran the whole python39 list in one job. Its limit went from 35 to 60 minutes on 2026-12-20, and on 2026-12-28 it was cancelled at 60 with 94 % of the tests done and no failure. The list grew about 10 % in the four days before, and the same test takes up to twice as long on one hosted runner as on another, so a job near its limit fails by the luck of the machine.

**Decision.** The job is a matrix of six shards through `scripts/shard_tests.py`, as `python39` in `checks.yml` is: the same list, versions, flags, reruns and report, each test in exactly one shard. The limit of a shard is 40 minutes, as there.

**Rejected.** A higher limit: it was raised eight days before, and the list grows. Three shards, as `nightly-shard`: on a slow runner a shard could pass the goal of 30 minutes, with no room to grow. Dividing by stored durations or by file: a new mechanism, rejected before (SLOW-2).

**Saving and loss.** A night ends sooner and has room to grow; five jobs more start, each with its own setup and collection. No coverage is given up.

**Kept by** `scripts/tests/test_checks_wiring.py`: the function that checks the six shards of `checks.yml` checks these too, with planted workflows that disagree.
