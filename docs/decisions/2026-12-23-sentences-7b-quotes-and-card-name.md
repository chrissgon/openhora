## 2026-12-23: words to type stand in quotes, and the card is a request for approval in Portuguese (SENTENCES-7B)

**Decision.** The maintainer approved the texts, word for word, on 2026-12-23. Words a person has to type stand in straight double quotes. In Portuguese a card is called an approval request, and the bare word for request is what the person asked for. No sentence says "beat", "still", "LUFS", "master" or "render" (`contracts/runtime.md`, "How a sentence for a person is written").

**What changes.**

- The texts of 134 phrase keys, in both languages. No key is added and no field is dropped. English lines in `deliver_document.py`, `step_media.py`, `steps.py` and `ops_attachments.py` that must equal their key follow. The words `continue` and `stop`, which code compares, do not change.
- The recording checklist has two new items, so `CHECKLIST_VERSION` is 2: each person who already got it gets it once more (note 5 of the task).
- Six keys send the person to the page or speak of data it must show: `DOCUMENT_LINE`, `NW_NO_CARDS`, `NW_CARD_NOT_SENT`, `CARD_HIDDEN_NOTE_WHOLE`, `POST_IMAGE_LINE`, `POST_IMAGE_NOT_HERE`.
- Two tests that forbid old words forbid the new ones too.

**At the update.** A question about the captions of a video that waits at the update is shown in English until it is answered; its answer works as before (note 4).

**Golden rows.** Rows of `runtime/tests/entry_golden.jsonl` and of the `aceite-37`, `plan-question-form` and `tt-2` files of `runtime/tests/entry_ext/` were recorded again for this decision. Only the words differ; no operation, kind, card or count changed.
