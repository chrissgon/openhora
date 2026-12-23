## 2026-12-23: the cards say that the platform acts when you approve, and a check code instead of a hash (SENTENCES-6)

**Decision.** The maintainer approved the texts, word for word, on 2026-12-23. A card says "The platform sends this e-mail ... when you approve", never "Code ... after your approval"; it says "check code", never "hash" or "sha256"; in Portuguese the card is called an approval request (`contracts/runtime.md`, "How a sentence for a person is written").

**What changes.**

- The texts of 50 phrase keys, in both languages. No key is added and no field is dropped. `deliver_document.py`, `send_document.py` and `ops_attachments.py` repeat some of them in English and follow.
- **The page no longer shows the command of a card** (note 3 of the task). The last line of a card is the command to type in a terminal; the page, a line typed on it and the page over the local network have the Approve button and do not show it (`ops_grants.private_view`). The terminal keeps the line. The stored card, its check code and the approval do not change. A card with no lines, or whose stored text is not its lines in today's words, is shown as it is.
- **A card that waits at the update** keeps its stored text (note 4 of the task). Who may read all of it sees that English text; who may not sees no line of it and no approval (`2026-12-23-card-text-mismatch-hides.md`). Approving it works as before.

**Still open.** Cards with no phrase key, in English only: `output_document.py`, `write_document.py`, `publish_document.py`, `effect_pull_request.py`, the topics document, and the opening and attachment lines of the outbox e-mail of `send_document.py`.

**Golden rows.** Rows of `runtime/tests/entry_golden.jsonl` (16) and of the `aceite-37`, `card-false-refusal` and `lp-1` files of `runtime/tests/entry_ext/` were recorded again for this decision. Only the words of the cards differ; no operation, kind, card or count changed.
