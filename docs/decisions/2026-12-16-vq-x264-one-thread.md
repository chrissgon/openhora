## 2026-12-16: x264 on one thread in every encode (VQ-X264)

No measurement change, no skill changed, no lab run. The maintainer chose to fix both the draft and the final render now, instead of the draft only with the render measured first.

**What.** `_media.X264_THREADS` is 1 and `_media.X264_PARAMS` is `threads=1:lookahead_threads=1:sliced-threads=0`, the same setting the preview already used (`PREVIEW_X264_PARAMS`, `ENCODE_THREADS`). The draft, the render and the asset sheet's clips now encode on one x264 thread (the asset sheet already did). The decoder's threads (`THREADS`) and the filter graph's thread counts are not touched: decoders and graphs are exact, only the encoder differs.
- The renderer image tag changes, because `providers/renderer/_media.py` is in `image-manifest.json`. Every machine rebuilds it (`ffmpeg.py build --confirmed`); until it does, a render or draft is refused as `image_stale`.
- Draft and render bytes change once. The two paths share the encode options, so every draft's and every render's sha256 differs from before. There is no byte-preserving alternative: one thread with four slices (`--threads 1 --slices 4`) gave yet another stream than sliced threads.
- The asset sheet's clips already encoded on one thread; they are unchanged.
- The golden argvs `providers/renderer/tests/golden/compose-*.json` carry the new threads value; the tests that pin the options say one thread.

**The finding** (investigation of 2026-12-16, Mac arm64, 14 cores, host ffmpeg 9.0.2 with x264 core 165, and the renderer image `openhora-renderer:6d6a8035c330`, ffmpeg 5.1.9, x264 core 164; source commit of the work `1f209f3c`).
- Drafts under CPU load: 7 of 144 differed (3 to 4 distinct digests per batch of 24 to 72); idle, 12 of 12 were identical; with `threads=1:sliced-threads=0`, 0 of 144.
- The encoder's input was identical in all 172 hashed runs (framemd5 of `[vout]`); the overlay frames, the mix and the decoded audio were byte-identical in every run. Only the video packets differ: one P frame encodes differently, and the difference spreads to the next keyframe.
- Bare encodes of one fixed input: host ffmpeg with sliced threads 4 of 496 differed, one thread 0 of 200; the x264 command line with sliced threads 7 of 300, with `--no-deblock` 0 of 300; the image's ffmpeg with sliced threads 6 of 320, one thread 0 of 320.
- The full-scale render (1080x1920) showed 0 differences in 800 bare encodes. It runs the same code path, and larger slices probably narrow the window, so it was not called safe; the maintainer chose to fix it too.

**Correction.** `docs/decisions/2026-11-09-v3c-3-x264-one-thread-compose.md` moved from one thread to sliced threads for speed, and claimed that sliced threads "have no such state, so it is repeatable at any core count". That claim is refuted by the figures above. That file is not edited. One thread is the only setting measured repeatable. The engine whose time bound made one thread too slow then no longer exists (ffmpeg is the single engine).

**What it costs.** Encode time, on the Mac (arm64, 14 cores in Docker). The bare encode of a 412-frame draft at 540x960, `veryfast`, idle, took 0.54 s sliced against 0.81 s on one thread; that is the encode alone, and it is lost in the draft's other stages (see the first row). Sliced = image `33551428e639` at `dde9ab0e` (renderer files equal to `1f209f3c`); one thread = image `eeb7c51a84c6` at `a10cdf4a`.

| Case | sliced (`6d6a8035c330` / `33551428e639`) | one thread |
|---|---|---|
| draft, kit short case (host, idle, `--jobs 2`, 6 runs each, alternating) | 8.0 to 8.2 s | 8.0 to 8.1 s (no measurable difference) |
| render, kit short case (M1, 412 frames, container, 4 / 8 cores) | 84.7 / 76.3 s, 14,536,804 bytes | 88.8 / 84.7 s, 14,445,378 bytes |
| render, real size (M2, 4,556 frames, container, 4 / 8 cores) | 673.5 / 585.8 s, 157,649,712 bytes | 734.1 / 654.9 s (+9% / +12%), 156,212,546 bytes (-0.9%) |

The real-size case's time limit is min(1800, 120 + 25 x 151.9 s) = 1800 s, so 734 s is within it. Peak sampled memory is unchanged: 1333 / 1398 MiB sliced against 1331 / 1428 MiB one thread. The time limits themselves do not change: the render's is `min(render_seconds_max, render_seconds_base + render_seconds_per_output_second x seconds)` from `renderer-presets.json`, the draft's `time_limit_seconds` in its preset. The M-leg report of the one-thread image is `providers/renderer/reports/engine-contract-2026-12-16-arm64.json`.

**Proof after the change.**
- The F legs of `test_engine_contract_live.py` ran on `eeb7c51a84c6`: 16 passed in 40 minutes, F16 included.
- M1 and M2 gave one sha256 at 4 and at 8 cores (short `b285063e09...`, real `f5f325ae9f...`).
- 144 host drafts under load (6 at once plus 14 CPU burners, `--jobs` cycling 1, 2, 3) gave one digest, `d379794fd7`. Before the change, 7 of 144 differed.

**Not verified.**
- The exact line of the race inside x264 (the mechanism is an inference: `--no-deblock` removes it in the command line encoder, which points at the deblock or half-pel step at slice boundaries).
- Linux x86 beyond CI (only Linux arm64 under Docker Desktop and macOS arm64 were tested).
- That the outlier streams are wrong rather than only different: both decode cleanly.
- The render at real content and size under real load.
