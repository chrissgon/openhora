## 2026-12-15: a draft rasters each page as one tile (VQ-P11-fix, PR2)

**The cause.** F16 (the draft is one sha256 at 4, 2 and 8 cpus) failed because two drafts of one edit list differed. At device scale 0.5 Chrome's default raster tiles (256 texels) meet at device column 509, and the anti-aliased right edge of the third chip of `oh:list` lies on that seam. The seam's pixels depend on how far the compositor's work on the previous frame had got when the page was changed: frames 214, 216 and 218 differed by 9 to 20 pixels, by up to 38 levels. With one tile covering the whole page there were 0 differences, and F16 passed 6 times in a row (36 drafts) on the Mac. At scale 1 no flag is passed, and scale-1 frames are byte-identical.

**The change.** `_frames.tile_flags(w, h, scale)` returns no flag at scale 1 and, below it, `--default-tile-width=N` and `--default-tile-height=N` with N at least `TILE_MIN` (2048) and at least the page's larger side in device pixels plus 2, rounded up to a multiple of 64. `_cdp.Chrome` appends them through `extra_flags`. The change is in `providers/renderer/_frames.py` and its test in `providers/renderer/tests/test_draft.py`.

**What it costs.**
- The renderer image tag changes, from `openhora-renderer:507f090a41b0` to `openhora-renderer:6d6a8035c330`, because `_frames.py` is in the image manifest. Every machine rebuilds it (`ffmpeg.py build --confirmed`), and until it does, a render or draft is refused as `image_stale`.
- Every draft's bytes change once. On F16's edit list: 186 pixels by at most 8 levels in the chip region. Other drafts' byte changes were not measured.
- Render bytes are unchanged, by construction (no flag at scale 1, the same argv) and measured: the scale-1 frames of F16's case had the same digest (23bda28ee4) in 4 runs on the new image as on the old one.
- Time: in the in-image loops below, about 19.6 s with the flag and 19.7 s without, at `--jobs 2`. That is F16's short case only.

**What was refuted.** Fix (c), dropping the first-contract hold so that every `oh:` page is screenshotted (commit 0b349b49, never pushed): F16 failed 7 of 7 with it. H2, the first-contract hold as the cause, is refuted with it.

**The base rate.** On the same machine (Mac, arm64), before the fix, at PR1's code (image 507f090a41b0, F16 with 3 drafts at 2 cpus): 1 of 5 F16 runs failed.

**In-image loops** of `draw_frames` on F16's short case, all beats, at 2 cpus, 6 runs each:
- without the tile flag: 4 different digests in 6 runs, with frames 214, 216 and 218 differing, each with 2 variants;
- with the flag: 1 digest across 24 runs (the hold path and the no-hold path, at `--jobs 2` and at `--jobs 3`).

**What is not verified.**
- The exact Chromium mechanism that makes the seam depend on the compositor's progress.
- Why scale 1 is immune.
- Linux x86, until CI's renderer leg runs.
- The real-size draft (4556 frames) with the fix.
- Memory: one tile per page is 16 MiB per composited layer at 2048 x 2048 under software raster, and up to 8 pages run at once, so busier edit lists might exceed the compositor's tile budget.
- One tile covers a layer no larger than the page; a composited layer larger than the page is still tiled and may still have seams.
- The browser's maximum tile size, and tiles larger than 2048 for pages over 2046 device pixels at scale 0.5.

**The proof.** F16 passed 6 times in a row (36 drafts) on image `openhora-renderer:6d6a8035c330`, built from the prototype (commit a7e529a4); the prototype has the same image definition as this commit.
