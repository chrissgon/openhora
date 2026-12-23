## 2026-12-23: sentences about files and videos name no program (SENTENCES-3)

**Decision.** The maintainer approved the texts, theme by theme, on 2026-12-23. No sentence of these themes speaks of "this computer", "this machine", "the bridge", "the service", Docker or a checkout: it says what happened and who can fix it, "the platform" or "whoever looks after the platform" (`contracts/runtime.md`, "How a sentence for a person is written").

**What changes.**

- The texts of 41 phrase keys, in both languages. No key is added and no field is dropped.
- The English that `deliver_document.py`, `step_media.py` and `ops_attachments.py` repeat equals its key again. The draft question of a video loses a line that repeated the one before it.
- Eight keys send the person to a part of the platform's page that does not show the data yet: `VID_TOO_BIG`, `VID_CLOUD_NO_LENGTH`, `CARD_VIDEO_CREDITS_COUNT`, `BODY_VIDEO_DRAFT`, `VID_DRAFT_ON_PAGE`, `VID_EDITED_DRAFT_PAGE`, `CARD_VIDEO_AUDIO_LICENCES`, `CARD_VIDEO_AUDIO_CREDITS`. The package that brings the data to the page updates the sentence if it needs to.

**Left out.** `RM_WHY_LATE` and `WEEK_SUMMARY_EARLIER_MISSED` keep their text: the new ones said the platform was off, which is not the only way a reminder or a hand-over is missed. Their new texts ship in package 7, after the maintainer approves them.

**Still open.** `RM_WHY_LATE` still names the bridge until package 7. The terminal's help in `runtime/cli.py` and `runtime/operations.py` still says "read by the computer"; those files are outside this package.

**At the update.** A question already open with the old English body (for example a video draft) is shown in English to a person whose language is Portuguese, because the translation is found by the exact English sentence. It affects only what is open when the new version starts.

**Golden rows.** The two rows `cb-9.fa_line_not_built.01` and `cb-9.fa_line_not_proven.01` of `runtime/tests/entry_ext/cb-9.golden.jsonl` were recorded again for this decision. Only the words sent differ; no operation, kind, card or count changed.
