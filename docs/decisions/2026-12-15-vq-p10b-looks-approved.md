## 2026-12-15: The eleven looks approved, and the looks at the caption review (VQ-P10b; corrects 2026-12-14-vq-p10a-lut-grades.md)

**Status.** Built by VQ-P10b.

**Decision.**
- D1. The maintainer approved the eleven looks as built on 2026-12-15, from a side-by-side sheet of the renderer's own `still --look` on a face frame and on colour bars. D5 of `2026-12-14-vq-p10a-lut-grades.md` ("provisional until the sheet") no longer holds. The constants are final; a later change is a new decision.
- The marks removed: the presets' note, the renderer's README and the row of `short-video.md`.
- The image tag changes, because `renderer-presets.json` is in the image manifest; the Mac rebuild is the supervisor's.
- D2. STOP-1, B (the supervisor): the look stills are drawn on demand by the job `video-look-stills`, cached under `look-stills.json`, and handed to the page by the page-only `video-look-still-file`.
- D3. STOP-2, A (the supervisor): a new renderer verb `grade-picture` grades one approved picture with a look, reusing the grading code of P10a; its diff has an Opus review.
- D4. STOP-3 (the maintainer): the director's descriptions of the looks are generated from the numbers by `gen_vocabulary.py`; the eleven names in English and pt-BR are approved as listed in the phrases.
- D5. STOP-4 (the supervisor): Stop rule 4 of `mkt-video-animations` stays unchanged, so the raise is Y; the look rule lives in the generated vocabulary and a Gotcha, and the checker accepts a look id as a gap's `nearest`.
- D6. STOP-5 (the supervisor): the lab test after the trial is a full test.
- D7. The review gains the ops `grade` (the video's look, or a span of words with its own look) and `slot_grade` (a cutaway follows the look); the step writes `beats.lut_grades`, `slots[].lut_follow` and the edit list's `lut_grade`. A video with no look and no follow keeps its files byte for byte.
- D8. The page gets a section "Look" and a follow switch on each cutaway.

**Alternatives rejected.**
- STOP-1: a side step after `still` (every recording pays for eleven stills, reviewed or not); one renderer verb that draws every look in one run (a renderer change of its own).
- STOP-2: no graded still at the review, with the predicted look's name beside the switch (drops the spec's "with its still graded").
- STOP-3: hand-written descriptions in a data file of the skill (text to keep in step with the numbers, which the generator cannot prove).
- STOP-4: rewriting Stop rule 4 to name looks (a class X change, a full test on the lab models).
