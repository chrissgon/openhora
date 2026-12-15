## 2026-12-15: the draft's determinism at 2 cpus, the evidence first (VQ-P11-fix)

**The failure seen.** F16 (the draft is one sha256 at 4, 2 and 8 cpus) failed twice in a row in "live / renderer 3 of 3" on PR #1196 (jobs 152254443081 and 152269157120), after passing in 5 CI runs. Both times the 2-cpu draft differed from the 4-cpu drafts, which agreed with each other, and the two 2-cpu drafts differed from each other (`788386c8860a`, `e5c51623759a` against `34e474e3183e`). So it is a race at 2 cpus, not a fixed dependence on the CPU count. On the Mac every run of F16 gives one hash.

**H1, "the registry pages are not repainted", is refuted for F16.** F16 draws the short case with the presets' default blocks: `hf:caption-highlight`, `hf:spring-pop`, `hf:count-up` and `hf:testimonial-card` are tier-B ports, whose pages have `#oh-inst`, so the repaint already runs before every screenshot, and `oh:list` is a first-contract page. No tier-A registry page is drawn, so repainting `#oh-host` would change no byte of F16; it would change the bytes of every tier-A block without expiring their admission records (the repaint script is not in `runtime_sha256`). It is not built.

**The hypotheses (H1 to H6), one line each.**
- H1: the registry (tier-A) pages are not repainted before a screenshot, so a draft's raster races.
- H2: the first-contract hold: a held frame of an `oh:` page is sought but not screenshotted, and what Chrome commits in between depends on timing.
- H3: a port's raster at device scale 0.5, which admission never proved (it ran at scale 1).
- H4: the compose at 2 cpus (filter threads, or an end-of-stream race).
- H5: the sound (the mix, the audio stream, the loudness measurement).
- H6: the mux.

**What the evidence records.** Every render and draft answer now carries `stage_sha256` (the overlay frames per track and per window of at most 64, the mix, the video and audio packets in presentation order) and `cpus_seen`, and `seconds.evidence` holds the cost. The host checks the shape and refuses a missing or malformed one (`container_result_invalid`, `stage_sha256`). What each pattern means:
- only `frames.beat` differs, in windows over first-contract (`oh:`) beats: the first-contract hold (H2);
- `frames.beat` or `frames.caption` differ in windows over `hf:` beats or captions: a port's raster at device scale 0.5 (H3);
- `frames` and `mix` equal, `video` differs: the compose (H4), at the tail or mid-stream by the decoded-frame report;
- `mix`, `audio` or `loudness_measured` differ: the sound (H5);
- every stage equal, only the sha256 differs: the mux (H6).

**No output byte changes; the image tag changes.** `_render.py`, `_frames.py` and `_media.py` are in the image manifest, so the tag changes and the Mac needs a rebuild (the supervisor's step). The offline goldens and the byte-identity test of the draft pair pass unchanged.

**F16 makes three drafts at 2 cpus** (`F16_TWO_CPU_RUNS`), and asserts that each run's CPU affinity is the one it names. Until the fix, F16 therefore fails more often (about 64% of runs at the estimated rate). That is accepted: the live jobs are not required checks, and every failing run adds evidence. F3 prints the stage report beside its decoded-frame report.

**No artifact is kept.** The rule that `scripts/tests/test_checks_wiring.py` holds (no `upload-artifact` in a live job; the nightly's "no artifact" rule kept on 2026-10-28) stands. F16's failure message is printed into the job log and carries every hash, window, CPU fact, the loudness measurement and the decoded-frame report. Relaxing the rule is the maintainer's call and is not asked.

**The fix is next.** The second pull request builds the fix the evidence names, one of: (a) repaint the registry pages too (refuted above); (b) capture every page at scale 1 and shrink it in the compose with a bit-exact scaler; (c) no hold for first-contract pages in a draft; (d) the draft's compose with one decoder or filter thread. Fixing it by capturing at full scale and shrinking in the compose changes the measured profile of `docs/decisions/2026-12-12-vq-p11-draft.md` and is the maintainer's choice; the others are the supervisor's.
