## 2026-12-14: Graded looks in the renderer (VQ-P10a)

**Status.** Merge on green after the Opus review (STOP-3, the supervisor), with the constants marked provisional. The side-by-side sheet, the Mac rebuild, live leg F17 and the look on a real face are the supervisor's.

**Context.** The references grade the speaker's shot with named looks. The engine had per-range colour effects (punch, flash, dip, mono, tint) and nothing like a look. The registry (heygen-com/hyperframes at `ca7744fd14c3d2ac246f9ddfa6e3e2c6af0df9ef`, Apache-2.0, `providers/renderer/hf-runtime/NOTICE.md`) bakes a look into a `.cube`; this package ports that bake to Python and draws the cube with ffmpeg's `lut3d`.

**Decision.**
- D1. Eleven looks (`renderer-presets.json` `lut_grades.looks`) bake into 33-point cubes (`_lut_grade.py`); the vignette is an RGB mask PNG multiplied after the cube on the speaker's shot only. Cutaways and pips get the cube alone. Grain is left out.
- D2. The look is drawn inside `_media.base_graph`, per kept range, before the colour effects, on segments and never with `enable` (STOP-1, B, decided by the maintainer). A range no row touches keeps its filter lines byte for byte.
- D3. Followed cutaways (`slots[].lut_follow`) take the cube: clips inside `clip_filters`, pictures in a pass before anything draws them (`_render.grade_pictures`) (STOP-2, decided by the maintainer). A cutaway takes the majority look of its frames, the earlier one on a tie.
- D4. STOP-4 (decided by the supervisor): the EXIF orientation is baked by a standard-library reader and the pass's own filters; a colour profile adds the advice row `lut_picture_profile` and is never a refusal.
- D5. The constants are provisional until the sheet (STOP-3, A, decided by the supervisor). Ranges are refused, never clamped (`bad_lut_grade_config`).
- D6. `still --look <name>` draws one frame with a look. The answer of `render` names each graded span (`lut_grades_drawn`; a picture's row holds `sha256` of the graded file and `source_sha256`); C5 stands on it.

**Readings chosen.**
- The effects goldens are frozen before any change: compose-effects has no audio and compose-effects-audio has, because the plain plan already has audio.
- Look span ids are `g1`, `g2`, ...; the runtime accepts `g` among the effect id letters, and `lut_grade_overlap` is a new left-out reason.
- `-noautorotate` does not stop ffmpeg 9 from turning a JPEG by its EXIF orientation; the copy handed to ffmpeg therefore has its orientation set to 1 (`_assets.jpeg_upright_copy`), and the filters turn it once.
- The mask for a draft is computed at 540x960 pixel centres, not resampled.

**What it saves and what it loses (principle 13).** Saves: a graded look with no new engine, constants only and an offline container. What the pass's checks hold: our code, not ffmpeg, checks each output (it exists, is not empty, is within `picture.bytes_max`, is a non-animated PNG of exactly the upright size, else `lut_picture_failed` or `lut_picture_too_large`); a pass starts only with time left in the render's deadline; the cube and the mask are written by our code, never over an existing file, mode 0600. Not held: a colour profile is not converted (advice `lut_picture_profile`), and an orientation outside the first APP1 Exif segment is ignored. The look changes the face and nothing limits or counts it, as with the blur.

**Verified and not verified.**
- Verified offline on the host's ffmpeg: the sha256 of every cube and mask against the registry's cross-check table; the bounds; the rows; the compose graph frame by frame; the byte identity of every earlier golden; the picture pass (corners, alpha bytes, orientation, determinism, its checks).
- Not verified here: that the image's ffmpeg draws the same as the host's (F17, the Docker legs), the 8-core timing, the look on a real face, the sheet. The image tag changes with this package (`_lut_grade.py` is in the manifest); the Mac rebuild is the supervisor's.

- Known and not fixed here: the peak memory of four concurrent 40-megapixel passes is not measured; a rich plan with 99 masked spans is refused `graph_too_long`.
