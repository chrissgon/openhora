## 2026-12-23: the renderer's long legs run on any machine with 4 CPUs (P3 RENDER-LEGS)

**Decision.** The long legs of `providers/renderer/tests/test_engine_contract_live.py` are no longer the maintainer's Mac's alone.

- The switch is `WB_ENGINE_LONG_LEGS=1` (it replaces `WB_ENGINE_MAC_LEGS`; one renamed, none added), and the tests are `test_long_*`. The switch stays: CI's last renderer leg selects by exclusion and would otherwise run them.
- The two core counts compared follow the Docker daemon: 4 and 8 with 8 CPUs or more, 2 and 4 from 4 to 7, a skip under 4.
- M2 (the real size) never runs at 2 CPUs, where it could break a time limit. From 4 to 7 CPUs it runs once, at 4.
- The names that said "at four and at eight cores" now say "at two core counts": on a 4-CPU machine the old names would have been false.

**Given up.** On 4 CPUs, 4 against 8 cores is not compared, and M2 proves the limits and the frames but not that the real size gives the same bytes on two core counts. "Same bytes whatever the cores" is still tested, on 2 against 4, by M1 and F3, and the report's runs name the counts that ran.

**Rejected.** Keeping the legs at 8 CPUs only (they would run on one machine, so a change to the engine could wait for it), and a second switch for the 4-CPU pairs (the daemon already says how many CPUs it has).

**Measured** (2026-12-23, one amd64 cloud container, 4 CPUs, 16 GB): the 5 long legs passed in 28 minutes. M2 alone took 949 s (render 859 s at 4 CPUs, cap 1800), 1962 frames checked with none wrong, sampled memory 1378 MiB. M1 gave one sha256 at 2 and 4 CPUs.
